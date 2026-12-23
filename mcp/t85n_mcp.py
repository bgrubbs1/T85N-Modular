"""Local read-only MCP over recorded T85N sessions.

Usage: python mcp/t85n_mcp.py --db private/trips.db
"""
from __future__ import annotations

import argparse
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import t85n_store as store

MAX_LIMIT = 128
TOOL_NAMES = ("list_sessions", "session_summary", "query_signals", "session_snapshot",
              "compare_sessions", "read_dtcs", "capture_status", "capture_quality", "storage_health",
              "get_access_policy")


@dataclass(frozen=True)
class OfflineTools:
    db: Path
    profile: str = "passive"

    def __post_init__(self):
        if self.profile not in ("passive", "synthetic-review"):
            raise ValueError("Unknown offline review profile")
        path = Path(self.db).expanduser().resolve(strict=True)
        if not path.is_file():
            raise ValueError("Expected an existing session database")
        object.__setattr__(self, "db", path)

    @property
    def source_filter(self):
        return "simulated" if self.profile == "synthetic-review" else None

    def _call(self, fn, *args, **kwargs):
        try:
            return fn(self.db, *args, **kwargs)
        except ValueError:
            return {"error": "invalid_request", "message": "Invalid request or missing session"}
        except (OSError, sqlite3.Error, RuntimeError):
            return {"error": "store_error", "message": "Recorded data query failed"}

    def _allowed(self, session_id):
        if self.source_filter is None:
            return True
        meta = self._call(store.session_metadata, session_id)
        return meta.get("source") == self.source_filter

    def _session_call(self, fn, session_id, *args, **kwargs):
        if not self._allowed(session_id):
            return {"error": "profile_denied", "message": "Synthetic review requires a simulated session"}
        return self._call(fn, session_id, *args, **kwargs)

    def list_sessions(self, limit: int = 50) -> dict:
        """List bounded session metadata in the startup-locked database."""
        return self._call(store.list_sessions, limit=min(max(1,limit),MAX_LIMIT),
                          source=self.source_filter)

    def session_summary(self, session_id: str) -> dict:
        """Summarize one recorded session, including its declared provenance."""
        return self._session_call(store.session_summary, session_id)

    def query_signals(self, session_id: str, signal: str | None = None,
                      start_ms: int | None = None, end_ms: int | None = None,
                      limit: int = MAX_LIMIT) -> dict:
        """Read documented numerical measurements within a bounded time window."""
        return self._session_call(store.query_signals,session_id,signal=signal,start_ms=start_ms,
                                  end_ms=end_ms,limit=min(max(1,limit),MAX_LIMIT))

    def session_snapshot(self, session_id: str, limit: int = MAX_LIMIT) -> dict:
        """Return the latest recorded sample for each documented signal and unit."""
        return self._session_call(store.session_snapshot,session_id,limit=min(max(1,limit),MAX_LIMIT))

    def compare_sessions(self, left_session: str, right_session: str, signal: str,
                         unit: str | None = None) -> dict:
        """Compare the same documented signal and units in two permitted sessions."""
        if not self._allowed(left_session) or not self._allowed(right_session):
            return {"error":"profile_denied","message":"Synthetic review requires simulated sessions"}
        return self._call(store.compare_sessions,left_session,right_session,signal,unit=unit)

    def read_dtcs(self, session_id: str, limit: int = MAX_LIMIT) -> dict:
        """Read recorded trouble-code observations; missing records mean unknown."""
        return self._session_call(store.read_dtcs,session_id,limit=min(max(1,limit),MAX_LIMIT))

    def capture_status(self, session_id: str, limit: int = MAX_LIMIT) -> dict:
        """Summarize observed channels and recording coverage; no live bus polling."""
        return self._session_call(store.capture_status,session_id,limit=min(max(1,limit),MAX_LIMIT))

    def capture_quality(self, session_id: str, limit: int = MAX_LIMIT) -> dict:
        """Read imported aggregate recording integrity, loss, and time-quality observations."""
        return self._session_call(store.capture_quality, session_id, limit=min(max(1,limit),MAX_LIMIT))

    def storage_health(self) -> dict:
        """Report read-only storage metadata for the admitted source."""
        return self._call(store.storage_health,source=self.source_filter)

    def get_access_policy(self) -> dict:
        """Report the immutable startup policy and evidence limits."""
        return {"profile": self.profile, "default": "passive",
                "synthetic_review_opt_in": self.profile == "synthetic-review",
                "database": "startup-locked; read-only store", "live_vehicle_actions": "denied",
                "hardware_validated": False, "writes_via_mcp": False,
                "source_filter": self.source_filter}


def create_server(db, profile="passive"):
    from mcp.server import MCPServer
    view = OfflineTools(Path(db), profile)
    server = MCPServer("t85n-recorded-data")
    for name in TOOL_NAMES:
        server.tool()(getattr(view, name))
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True, help="existing local recorded-data database")
    parser.add_argument("--profile", choices=("passive", "synthetic-review"), default="passive")
    args = parser.parse_args()
    create_server(args.db,args.profile).run(transport="stdio")


if __name__ == "__main__":
    main()
