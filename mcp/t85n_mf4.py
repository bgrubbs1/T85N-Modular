"""Optional offline MDF4 export of stored numerical observations."""

import json
import math
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

import t85n_store as store


def export_mf4(db, session_id, destination):
    """Write a bounded read snapshot as MDF 4.10 without replacing other files."""
    dest = Path(destination)
    if dest.suffix.lower() != ".mf4":
        raise ValueError("Expected a .mf4 output path")
    if os.path.lexists(dest):
        raise FileExistsError("MF4 output already exists")
    try:
        import numpy as np
        from asammdf import MDF, Signal
    except ImportError as exc:
        raise RuntimeError("Install the optional offline MF4 dependency (mcp/requirements-mf4.txt)") from exc

    session, rows = store.export_rows(db, session_id)
    groups = {}
    for row in rows:
        value = row["value"]
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError("MF4 export requires finite numerical observations")
        key = (row["signal"], row["unit"], row["definition"], row["channel"])
        groups.setdefault(key, []).append(row)

    metadata = {
        "t85n_schema": store.SCHEMA_VERSION,
        "session_id": session["id"],
        "source": session["source"],
        "label": session["label"],
        "started_ms": session["started_ms"],
        "hardware_validated": False,
        "time_basis": "seconds relative to session started_ms",
        "time_synchronized": False,
        "header_start_time": "1970-01-01 UTC placeholder",
        "interpolated": False,
    }

    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".t85n-", suffix=".mf4", dir=dest.parent)
    os.close(fd)
    try:
        with MDF(version="4.10") as mdf:
            mdf.header.start_time = datetime(1970, 1, 1, tzinfo=timezone.utc)
            mdf.header.comment = "<HDcomment><TX>" + escape(json.dumps(metadata)) + "</TX></HDcomment>"
            for index, (key, samples) in enumerate(sorted(groups.items()), start=1):
                signal, unit, definition, channel = key
                prefix = f"obs_{index:06d}"
                short_signal = re.sub(r"[^A-Za-z0-9_]", "_", signal)[:16]
                group_metadata = json.dumps({
                    "session_id": session["id"],
                    "source": session["source"],
                    "signal": signal,
                    "unit": unit,
                    "definition": definition,
                    "channel": channel,
                    "hardware_validated": False,
                })
                elapsed_ms = np.asarray(
                    [row["timestamp_ms"] - session["started_ms"] for row in samples],
                    dtype=np.int64,
                )
                if (elapsed_ms < 0).any():
                    raise ValueError("Observation predates the session")
                timestamps = elapsed_ms.astype(np.float64) / 1000.0
                values = np.asarray([row["value"] for row in samples], dtype=np.float64)
                sequences = np.asarray([row["sequence"] for row in samples], dtype=np.int64)
                channels = [
                    Signal(samples=values, timestamps=timestamps, name=f"{prefix}_v_{short_signal}",
                           unit=unit, comment=group_metadata, master_metadata=(f"{prefix}_time", 1)),
                    Signal(samples=sequences, timestamps=timestamps, name=f"{prefix}_sequence",
                           comment="Original sequence of the stored observation"),
                    Signal(samples=elapsed_ms, timestamps=timestamps, name=f"{prefix}_elapsed_ms",
                           unit="ms", comment="Exact integer milliseconds relative to session started_ms"),
                ]
                # Only companion channels for one group share timestamps. This
                # keeps duplicate samples without resampling or interpolation.
                mdf.append(channels, acq_name=prefix, comment=group_metadata, common_timebase=True)
            mdf.save(temp, overwrite=True)
        # Same-directory atomic creation without replacement, as in Parquet export.
        os.link(temp, dest)
    finally:
        Path(temp).unlink(missing_ok=True)

    return {"rows": len(rows), "groups": len(groups), "source": session["source"],
            "hardware_validated": False, "time_synchronized": False}
