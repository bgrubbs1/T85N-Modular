"""Audit existing local capture or SD bench files; optionally import aggregate capture metrics."""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

import t85n_store as store
from t85n_capture_quality import audit_capture
from t85n_storage_quality import audit_storage

_OBSERVED_COUNTS = ("observed_frames", "timestamp_wraps", "timestamp_anomalies")
_REPORTED_COUNTS = ("reported_received", "reported_logged", "queue_drops", "overflow_events")
_STATUSES = {"complete", "incomplete", "loss", "invalid"}


def import_capture_report(db, session_id, report):
    """Store only known numerical aggregates, using the file digest as provenance."""
    if not isinstance(report, dict):
        raise ValueError("Invalid offline audit report")
    digest = report.get("file_sha256")
    status = report.get("status")
    if (report.get("format") != "T85L-RX/1" or report.get("hardware_validated") is not False
            or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest)
            or not isinstance(status, str) or status not in _STATUSES):
        raise ValueError("Invalid offline audit report")
    timestamp = store._integer(report.get("started_ms"), "recording start time")
    definition = store.CAPTURE_AUDIT_PREFIX + digest
    rows = []

    def add(metric, value, unit, channel):
        if type(value) is not int or not 0 <= value <= 10**15:
            raise ValueError("Invalid audit measurement")
        rows.append({"timestamp_ms": timestamp, "signal": "capture." + metric,
                     "unit": unit, "value": value, "channel": channel,
                     "definition": definition, "sequence": 0})

    present = report.get("summary_present")
    consistent = report.get("summary_consistent")
    loss = report.get("observed_loss")
    if (type(present) is not bool or consistent is not None and type(consistent) is not bool
            or loss is not None and type(loss) is not bool
            or not present and (consistent is not None or loss is not None)
            or consistent is not True and loss is not None
            or status == "complete" and (not present or consistent is not True or loss is not False)):
        raise ValueError("Invalid audit summary state")
    add("summary_present", int(present), "flag", "capture")
    if consistent is not None:
        add("summary_consistent", int(consistent), "flag", "capture")
    if loss is not None:
        add("observed_loss", int(loss), "flag", "capture")
    for state in ("complete", "invalid", "incomplete"):
        add(state, int(status == state), "flag", "capture")

    ports = report.get("ports")
    if not isinstance(ports, list) or not 1 <= len(ports) <= 3:
        raise ValueError("Invalid audit channels")
    channels = set()
    for port in ports:
        if not isinstance(port, dict):
            raise ValueError("Invalid audit channel")
        channel = port.get("channel")
        if type(channel) is not int or channel not in (1, 2, 3) or channel in channels:
            raise ValueError("Invalid audit channel")
        channels.add(channel)
        for field in _OBSERVED_COUNTS:
            add(field, port.get(field), "count", f"fd{channel}")
        if consistent is True:
            for field in _REPORTED_COUNTS:
                value = port.get(field)
                if value is not None:
                    add(field, value, "count", f"fd{channel}")
    return store.append_samples(db, session_id, rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("capture", help="Audit a stored T85L-RX/1 capture")
    capture.add_argument("input", type=Path)
    capture.add_argument("--db", type=Path)
    capture.add_argument("--session")
    storage = commands.add_parser("storage", help="Audit synthetic SD bench records")
    storage.add_argument("input", type=Path)
    args = parser.parse_args(argv)
    if args.command == "capture" and (args.db is None) != (args.session is None):
        parser.error("--db and --session must be supplied together")
    try:
        if args.command == "storage":
            result = audit_storage(args.input)
        else:
            result = audit_capture(args.input)
            if args.db is not None:
                result["metrics_added"] = import_capture_report(args.db, args.session, result)
        print(json.dumps(result, allow_nan=False, ensure_ascii=True))
        return 0 if result["status"] == "complete" else 1
    except (OSError, ValueError, sqlite3.Error, RuntimeError):
        # File contents and private paths are deliberately omitted from errors.
        print(json.dumps({"error": "audit_failed", "message": "Invalid or unreadable audit input or session"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
