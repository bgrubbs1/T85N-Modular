"""Operator-only import and export for stored diagnostic observations."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import tempfile
from pathlib import Path

import t85n_store as store

MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_DBC_BYTES = 4 * 1024 * 1024


def read_jsonl(path):
    """Load bounded explicit input; validate every record before modifying a DB."""
    path = Path(path)
    if path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("Input exceeds the import size limit")
    rows = []
    with path.open(encoding="utf-8") as source:
        for number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            if len(rows) == store.MAX_BATCH:
                raise ValueError("Input exceeds the record limit")
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                raise ValueError(f"Malformed JSON on record {number}") from None
            if not isinstance(item, dict):
                raise ValueError(f"Record {number} must be an object")
            rows.append(item)
    return rows


class DbcDecoder:
    """Decode only the caller's documented DBC and supplied stored frame records."""

    def __init__(self, dbc_path):
        try:
            import cantools
        except ImportError as exc:
            raise RuntimeError("Install the optional offline DBC dependency") from exc
        path = Path(dbc_path)
        if path.suffix.lower() != ".dbc" or path.stat().st_size > MAX_DBC_BYTES:
            raise ValueError("Expected a bounded local DBC file")
        encoded = path.read_bytes()
        self.definition = "dbc:" + hashlib.sha256(encoded).hexdigest()
        db = cantools.database.load_string(encoded.decode("cp1252"), database_format="dbc", strict=True)
        self._messages = {}
        for message in db.messages:
            key = (message.frame_id, message.is_extended_frame)
            if key in self._messages:
                raise ValueError("Ambiguous frame definition in the supplied DBC")
            self._messages[key] = message

    def decode(self, frame):
        arbitration_id = frame.get("arbitration_id")
        extended = frame.get("extended", False)
        if type(arbitration_id) is not int or type(extended) is not bool:
            raise ValueError("Invalid recorded frame identifier")
        if not 0 <= arbitration_id <= (0x1FFFFFFF if extended else 0x7FF):
            raise ValueError("Recorded identifier out of range")
        payload = frame.get("data_hex")
        if not isinstance(payload, str) or not re.fullmatch(r"(?:[0-9a-fA-F]{2}){0,64}", payload):
            raise ValueError("Invalid recorded payload")
        message = self._messages.get((arbitration_id, extended))
        if message is None:
            return []  # Undefined frame; never infer an unknown signal.
        data = bytes.fromhex(payload)
        if len(data) != message.length or (len(data) > 8 and not message.is_fd):
            raise ValueError("Recorded length disagrees with the documented message")
        timestamp = store._integer(frame.get("timestamp_ms"), "frame timestamp")
        sequence = store._integer(frame.get("sequence", 0), "frame sequence")
        channel = store._text(frame.get("channel"), "channel", 32)
        decoded = message.decode(data, decode_choices=False, scaling=True,
                                 allow_truncated=False, allow_excess=False)
        rows = []
        for definition in message.signals:
            if definition.name not in decoded:
                continue
            value = decoded[definition.name]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("Decoded signal is not a finite numeric value")
            rows.append({"timestamp_ms": timestamp, "sequence": sequence,
                         "signal": f"{message.name}.{definition.name}",
                         "unit": definition.unit or "unknown", "value": value,
                         "channel": channel, "definition": self.definition})
        return rows

    def decode_records(self, frames):
        decoded, unmatched = [], 0
        for frame in frames:
            rows = self.decode(frame)
            if not rows:
                unmatched += 1
            if len(decoded) + len(rows) > store.MAX_BATCH:
                raise ValueError("Decoded batch exceeds the sample limit")
            decoded.extend(rows)
        return decoded, unmatched


def export_parquet(db, session_id, destination):
    """Export a bounded local snapshot. Never overwrite an existing file."""
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise RuntimeError("Install the optional offline Parquet dependency") from exc
    dest = Path(destination)
    if dest.suffix.lower() != ".parquet":
        raise ValueError("Expected a .parquet output path")
    if dest.exists():
        raise FileExistsError("Parquet output already exists")
    session, rows = store.export_rows(db, session_id)
    arrow_schema = pa.schema([
        ("session_id", pa.string()), ("source", pa.string()),
        ("timestamp_ms", pa.int64()), ("signal", pa.string()), ("unit", pa.string()),
        ("definition", pa.string()), ("value", pa.float64()), ("channel", pa.string()), ("sequence", pa.int64()),
    ], metadata={b"t85n_schema": b"1", b"source": session["source"].encode("ascii"),
                 b"hardware_validated": b"false"})
    table = pa.Table.from_pylist([
        {"session_id": session["id"], "source": session["source"], **row} for row in rows
    ], schema=arrow_schema)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".t85n-", suffix=".parquet", dir=dest.parent)
    os.close(fd)
    try:
        pq.write_table(table, temp, compression="zstd")
        # An atomic creation without replacement, supported on NTFS and local POSIX filesystems.
        os.link(temp, dest)
    finally:
        Path(temp).unlink(missing_ok=True)
    return {"rows": len(rows), "source": session["source"], "hardware_validated": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    session = commands.add_parser("new-session")
    session.add_argument("id")
    session.add_argument("--source", choices=sorted(store.SOURCES), required=True)
    session.add_argument("--label", required=True)
    session.add_argument("--started-ms", required=True, type=int)
    for name in ("import-samples", "import-dtcs", "decode-dbc"):
        command = commands.add_parser(name)
        command.add_argument("session_id")
        command.add_argument("records", type=Path)
        if name == "decode-dbc":
            command.add_argument("--dbc", required=True, type=Path)
    for name in ("export-parquet", "export-mf4"):
        export = commands.add_parser(name)
        export.add_argument("session_id")
        export.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "init":
        store.create_store(args.db)
        result = {"status": "initialized"}
    elif args.command == "new-session":
        result = store.create_session(args.db, args.id, args.source, args.label, args.started_ms)
    elif args.command == "import-samples":
        result = {"added": store.append_samples(args.db, args.session_id, read_jsonl(args.records))}
    elif args.command == "import-dtcs":
        result = {"added": store.append_dtcs(args.db, args.session_id, read_jsonl(args.records))}
    elif args.command == "decode-dbc":
        rows, unmatched = DbcDecoder(args.dbc).decode_records(read_jsonl(args.records))
        result = {"added": store.append_samples(args.db, args.session_id, rows),
                  "unmatched_frames": unmatched}
    elif args.command == "export-parquet":
        result = export_parquet(args.db, args.session_id, args.output)
    else:
        from t85n_mf4 import export_mf4
        result = export_mf4(args.db, args.session_id, args.output)
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
