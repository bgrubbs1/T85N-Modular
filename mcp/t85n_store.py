"""Local, operator-owned session storage. MCP callers use the read-only functions."""
from __future__ import annotations

import math
import re
import sqlite3
import unicodedata
from contextlib import closing
from pathlib import Path

SCHEMA_VERSION = 1
MAX_LIMIT = 512
MAX_BATCH = 10000
MAX_EXPORT_ROWS = 250000
MAX_INTEGER = (1 << 63) - 1
SOURCES = {"simulated", "recorded", "bench"}
DTC_STATES = {"stored", "pending", "permanent", "observed", "unknown"}
CAPTURE_AUDIT_PREFIX = "capture-audit:v1:"
CAPTURE_AUDIT_METRICS = (
    "capture.observed_frames", "capture.timestamp_wraps", "capture.timestamp_anomalies",
    "capture.reported_received", "capture.reported_logged", "capture.queue_drops",
    "capture.overflow_events", "capture.summary_present", "capture.summary_consistent",
    "capture.observed_loss", "capture.complete", "capture.invalid", "capture.incomplete",
)
_SCHEMA = (
    """CREATE TABLE sessions (
        id TEXT PRIMARY KEY,
        source TEXT NOT NULL CHECK(source IN ('simulated','recorded','bench')),
        label TEXT NOT NULL,
        started_ms INTEGER NOT NULL CHECK(started_ms >= 0)
    )""",
    """CREATE TABLE measurements (
        id INTEGER PRIMARY KEY,
        session_id TEXT NOT NULL REFERENCES sessions(id),
        timestamp_ms INTEGER NOT NULL CHECK(timestamp_ms >= 0),
        signal TEXT NOT NULL,
        unit TEXT NOT NULL,
        definition TEXT NOT NULL,
        value REAL NOT NULL,
        channel TEXT NOT NULL,
        sequence INTEGER NOT NULL CHECK(sequence >= 0),
        UNIQUE(session_id, timestamp_ms, signal, unit, definition, channel, sequence)
    )""",
    """CREATE INDEX measurements_query
       ON measurements(session_id, signal, timestamp_ms, id)""",
    """CREATE INDEX measurements_time
       ON measurements(session_id, timestamp_ms, id)""",
    """CREATE TABLE dtcs (
        id INTEGER PRIMARY KEY,
        session_id TEXT NOT NULL REFERENCES sessions(id),
        timestamp_ms INTEGER NOT NULL CHECK(timestamp_ms >= 0),
        code TEXT NOT NULL,
        status TEXT NOT NULL,
        channel TEXT NOT NULL,
        UNIQUE(session_id, timestamp_ms, code, status, channel)
    )""",
    """CREATE INDEX dtcs_time ON dtcs(session_id, timestamp_ms, id)""",
)


def _text(value, name, max_length=128):
    if not isinstance(value, str) or not 1 <= len(value) <= max_length:
        raise ValueError(f"Invalid {name}")
    if not value.strip() or any(unicodedata.category(ch).startswith("C") for ch in value):
        raise ValueError(f"Invalid {name}")
    return value


def _session_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
        raise ValueError("Invalid session id")
    return value


def _integer(value, name):
    if type(value) is not int or not 0 <= value <= MAX_INTEGER:
        raise ValueError(f"Invalid {name}")
    return value


def _limit(value):
    if type(value) is not int or not 1 <= value <= MAX_LIMIT:
        raise ValueError(f"Limit must be between 1 and {MAX_LIMIT}")
    return value


def _configure(conn):
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=3000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _check_schema(conn):
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version != SCHEMA_VERSION:
        raise ValueError("Unsupported T85N session database schema")
    required = {"sessions", "measurements", "dtcs"}
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not required.issubset(tables):
        raise ValueError("Missing T85N session tables")


def _connect(path, *, readonly):
    uri = Path(path).resolve().as_uri() + ("?mode=ro" if readonly else "?mode=rw")
    conn = _configure(sqlite3.connect(uri, uri=True, timeout=3))
    try:
        if readonly:
            conn.execute("PRAGMA query_only=ON")
        _check_schema(conn)
        return conn
    except BaseException:
        conn.close()
        raise


def create_store(db):
    """Create an empty versioned store. Existing unrelated databases are rejected."""
    path = Path(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(_configure(sqlite3.connect(str(path), timeout=3))) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version == SCHEMA_VERSION:
            _check_schema(conn)
            return
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        if version != 0 or tables:
            raise ValueError("Existing database is not an empty T85N store")
        for statement in _SCHEMA:
            conn.execute(statement)
        conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")


def _session(conn, session_id):
    row = conn.execute("SELECT id,source,label,started_ms FROM sessions WHERE id=?",
                       (_session_id(session_id),)).fetchone()
    if row is None:
        raise ValueError("Session does not exist")
    return dict(row)


def create_session(db, session_id, source, label, started_ms):
    session_id = _session_id(session_id)
    if not isinstance(source, str) or source not in SOURCES:
        raise ValueError("Source must be simulated, recorded or bench")
    label = _text(label, "label")
    started_ms = _integer(started_ms, "start time")
    values = (session_id, source, label, started_ms)
    with closing(_connect(db, readonly=False)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        current = conn.execute("SELECT id,source,label,started_ms FROM sessions WHERE id=?",
                               (session_id,)).fetchone()
        if current is None:
            conn.execute("INSERT INTO sessions VALUES (?,?,?,?)", values)
        elif tuple(current) != values:
            raise ValueError("Session id is already in use with different metadata")
        return _session(conn, session_id)


def _sample(record):
    timestamp = _integer(record.get("timestamp_ms"), "sample timestamp")
    sequence = _integer(record.get("sequence", 0), "sample sequence")
    signal = _text(record.get("signal"), "signal", 128)
    unit = _text(record.get("unit"), "unit", 64)
    definition = _text(record.get("definition", "operator"), "definition", 96)
    channel = _text(record.get("channel"), "channel", 32)
    value = record.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Sample value must be a finite number")
    try:
        valid = math.isfinite(value) and abs(value) <= 1e15
    except (TypeError, OverflowError):
        valid = False
    if not valid:
        raise ValueError("Sample value is outside the supported numerical range")
    return timestamp, signal, unit, definition, float(value), channel, sequence


def _batch(records):
    if not isinstance(records, (list, tuple)) or len(records) > MAX_BATCH:
        raise ValueError(f"Use a batch of at most {MAX_BATCH} records")
    if any(not isinstance(row, dict) for row in records):
        raise ValueError("Records must be objects")
    return records


def append_samples(db, session_id, records):
    """Atomically append validated samples; identical retries are idempotent."""
    clean = [_sample(row) for row in _batch(records)]
    added = 0
    with closing(_connect(db, readonly=False)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        session = _session(conn, session_id)
        if any(row[0] < session["started_ms"] for row in clean):
            raise ValueError("Sample predates the session")
        for timestamp, signal, unit, definition, value, channel, seq in clean:
            current = conn.execute(
                """SELECT value FROM measurements
                   WHERE session_id=? AND timestamp_ms=? AND signal=?
                     AND unit=? AND definition=? AND channel=? AND sequence=?""",
                (session_id, timestamp, signal, unit, definition, channel, seq)).fetchone()
            if current is not None:
                if current["value"] != value:
                    raise ValueError("Existing sample key has a different value")
                continue
            conn.execute(
                """INSERT INTO measurements(session_id,timestamp_ms,signal,unit,definition,value,channel,sequence)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (session_id, timestamp, signal, unit, definition, value, channel, seq))
            added += 1
    return added


def _dtc(record):
    timestamp = _integer(record.get("timestamp_ms"), "DTC timestamp")
    code = record.get("code")
    if not isinstance(code, str) or not re.fullmatch(r"[PBCU][0-9A-F]{4}", code.upper()):
        raise ValueError("Invalid standardized recorded trouble code")
    status = record.get("status", "unknown")
    if not isinstance(status, str) or status not in DTC_STATES:
        raise ValueError("Invalid trouble-code status")
    return timestamp, code.upper(), status, _text(record.get("channel"), "channel", 32)


def append_dtcs(db, session_id, records):
    clean = [_dtc(row) for row in _batch(records)]
    with closing(_connect(db, readonly=False)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        session = _session(conn, session_id)
        if any(row[0] < session["started_ms"] for row in clean):
            raise ValueError("Trouble code predates the session")
        before = conn.total_changes
        conn.executemany(
            """INSERT INTO dtcs(session_id,timestamp_ms,code,status,channel)
               VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING""",
            [(session_id, *row) for row in clean])
        return conn.total_changes - before


def _result_rows(cursor, limit):
    rows = cursor.fetchall()
    return [dict(row) for row in rows[:limit]], len(rows) > limit


def list_sessions(db, limit=50, *, source=None):
    limit = _limit(limit)
    if source is not None and source not in SOURCES:
        raise ValueError("Invalid source filter")
    sql = "SELECT id,source,label,started_ms FROM sessions"
    args = ()
    if source is not None:
        sql += " WHERE source=?"
        args = (source,)
    with closing(_connect(db, readonly=True)) as conn:
        rows, truncated = _result_rows(conn.execute(
            sql + " ORDER BY started_ms DESC,id LIMIT ?",
            (*args, limit + 1)), limit)
    return {"sessions": rows, "truncated": truncated, "hardware_validated": False}


def session_metadata(db, session_id):
    with closing(_connect(db, readonly=True)) as conn:
        return _session(conn, session_id)


def session_summary(db, session_id):
    with closing(_connect(db, readonly=True)) as conn:
        session = _session(conn, session_id)
        stats = conn.execute(
            """SELECT COUNT(*) AS sample_count, MIN(timestamp_ms) AS first_sample_ms,
               MAX(timestamp_ms) AS last_sample_ms FROM measurements WHERE session_id=?""",
            (session_id,)).fetchone()
        dtcs = conn.execute("SELECT COUNT(*) FROM dtcs WHERE session_id=?", (session_id,)).fetchone()[0]
        groups, truncated = _result_rows(conn.execute(
            """SELECT signal,unit,definition,channel,COUNT(*) AS count FROM measurements WHERE session_id=?
               GROUP BY signal,unit,definition,channel ORDER BY signal,unit,definition,channel LIMIT ?""",
            (session_id, MAX_LIMIT + 1)), MAX_LIMIT)
    return {"session": session, **dict(stats), "dtc_count": dtcs,
            "signals": groups, "truncated": truncated, "hardware_validated": False}


def _range(start_ms, end_ms):
    if start_ms is not None:
        _integer(start_ms, "start time")
    if end_ms is not None:
        _integer(end_ms, "end time")
    if start_ms is not None and end_ms is not None and start_ms > end_ms:
        raise ValueError("Start time must precede end time")


def query_signals(db, session_id, signal=None, start_ms=None, end_ms=None, limit=128):
    _range(start_ms, end_ms)
    limit = _limit(limit)
    clauses, args = ["session_id=?"], [session_id]
    for column, value, op in (("signal", signal, "="), ("timestamp_ms", start_ms, ">="),
                              ("timestamp_ms", end_ms, "<=")):
        if value is not None:
            if column == "signal":
                _text(value, "signal")
            clauses.append(f"{column}{op}?")
            args.append(value)
    sql = ("SELECT timestamp_ms,signal,unit,definition,value,channel,sequence FROM measurements WHERE "
           + " AND ".join(clauses) + " ORDER BY timestamp_ms,id LIMIT ?")
    with closing(_connect(db, readonly=True)) as conn:
        session = _session(conn, session_id)
        rows, truncated = _result_rows(conn.execute(sql, (*args, limit+1)), limit)
    return {"session": session, "samples": rows, "truncated": truncated,
            "hardware_validated": False}


def session_snapshot(db, session_id, limit=128):
    limit = _limit(limit)
    with closing(_connect(db, readonly=True)) as conn:
        session = _session(conn, session_id)
        rows, truncated = _result_rows(conn.execute(
            """WITH ranked AS (
                   SELECT timestamp_ms,signal,unit,definition,value,channel,sequence,
                          ROW_NUMBER() OVER(PARTITION BY signal,unit,definition,channel
                          ORDER BY timestamp_ms DESC,id DESC) AS rank
                   FROM measurements WHERE session_id=?
               ) SELECT timestamp_ms,signal,unit,definition,value,channel,sequence
                 FROM ranked WHERE rank=1 ORDER BY signal,unit,definition,channel LIMIT ?""",
            (session_id, limit+1)), limit)
    return {"session":session, "samples":rows, "truncated":truncated,
            "hardware_validated":False, "temporal_scope":"latest recorded observations"}


def capture_status(db, session_id, limit=128):
    limit = _limit(limit)
    with closing(_connect(db, readonly=True)) as conn:
        session = _session(conn, session_id)
        rows, truncated = _result_rows(conn.execute(
            """SELECT channel,COUNT(*) AS decoded_samples, MIN(timestamp_ms) AS first_ms,
                      MAX(timestamp_ms) AS last_ms FROM measurements WHERE session_id=?
                 AND substr(definition,1,?)<>?
               GROUP BY channel ORDER BY channel LIMIT ?""",
            (session_id, len(CAPTURE_AUDIT_PREFIX), CAPTURE_AUDIT_PREFIX, limit+1)),limit)
    return {"session":session, "channels":rows, "truncated":truncated,
            "hardware_validated":False, "bus_state":"unverified; recorded sample counts only"}


def capture_quality(db, session_id, limit=128):
    """Read only bounded, operator-imported aggregate capture audit measurements."""
    limit = _limit(limit)
    metric_parameters = ",".join("?" for _ in CAPTURE_AUDIT_METRICS)
    prefix_length = len(CAPTURE_AUDIT_PREFIX)
    with closing(_connect(db, readonly=True)) as conn:
        session = _session(conn, session_id)
        rows, truncated = _result_rows(conn.execute(
            f"""SELECT timestamp_ms,signal,unit,definition,value,channel FROM measurements
                 WHERE session_id=? AND substr(definition,1,?)=?
                 AND length(definition)=? AND substr(definition,?) NOT GLOB '*[^0-9a-f]*'
                 AND channel IN ('capture','fd1','fd2','fd3')
                 AND signal IN ({metric_parameters})
                 ORDER BY timestamp_ms DESC,definition,channel,signal LIMIT ?""",
            (session_id, prefix_length, CAPTURE_AUDIT_PREFIX, prefix_length + 64,
             prefix_length + 1, *CAPTURE_AUDIT_METRICS, limit + 1)), limit)
    return {"session":session, "metrics":rows, "truncated":truncated,
            "observations_present":bool(rows), "hardware_validated":False,
            "interpretation":"Operator-imported aggregate recording evidence; absent metrics are unknown. "
                             "MCU dequeue time does not establish cross-channel event order."}


def compare_sessions(db, left_session, right_session, signal, unit=None):
    signal = _text(signal, "signal")
    if unit is not None:
        _text(unit, "unit", 64)
    sql = """SELECT unit,definition,channel,COUNT(*) AS count, MIN(value) AS minimum,
                    MAX(value) AS maximum, AVG(value) AS mean
             FROM measurements WHERE session_id=? AND signal=?"""
    if unit is not None:
        sql += " AND unit=?"
    sql += " GROUP BY unit,definition,channel ORDER BY unit,definition,channel LIMIT ?"
    with closing(_connect(db, readonly=True)) as conn:
        left, right = _session(conn, left_session), _session(conn, right_session)
        groups = {}
        truncated = False
        for side, session in (("left", left), ("right", right)):
            args = [session["id"], signal]
            if unit is not None:
                args.append(unit)
            rows, extra = _result_rows(conn.execute(sql, (*args, MAX_LIMIT+1)), MAX_LIMIT)
            truncated |= extra
            for row in rows:
                key = (row.pop("unit"), row.pop("definition"), row.pop("channel"))
                group = groups.setdefault(key, {"unit":key[0], "definition":key[1], "channel":key[2]})
                group[side] = row
    result = []
    for key in sorted(groups)[:MAX_LIMIT]:
        group = groups[key]
        group.setdefault("left", None)
        group.setdefault("right", None)
        group["delta_mean"] = (group["right"]["mean"] - group["left"]["mean"]
                               if left["source"] == right["source"] and
                               group["left"] is not None and group["right"] is not None else None)
        result.append(group)
    return {"left": left, "right": right, "signal": signal, "groups": result,
            "truncated": truncated or len(groups) > MAX_LIMIT,
            "same_provenance": left["source"] == right["source"], "hardware_validated": False}


def read_dtcs(db, session_id, limit=128):
    limit = _limit(limit)
    with closing(_connect(db, readonly=True)) as conn:
        session = _session(conn, session_id)
        rows, truncated = _result_rows(conn.execute(
            """SELECT timestamp_ms,code,status,channel FROM dtcs
               WHERE session_id=? ORDER BY timestamp_ms,id LIMIT ?""",
            (session_id, limit+1)), limit)
    return {"session": session, "dtcs": rows, "truncated": truncated,
            "observations_present": bool(rows), "hardware_validated": False,
            "interpretation": "Recorded observations only; absence of records is unknown."}


def storage_health(db, *, source=None):
    if source is not None and source not in SOURCES:
        raise ValueError("Invalid source filter")
    with closing(_connect(db, readonly=True)) as conn:
        if source is None:
            counts = {name: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                      for name, table in (("sessions","sessions"),("samples","measurements"),("dtcs","dtcs"))}
        else:
            counts = {"sessions":conn.execute("SELECT COUNT(*) FROM sessions WHERE source=?",
                                             (source,)).fetchone()[0]}
            for name, table in (("samples","measurements"),("dtcs","dtcs")):
                counts[name] = conn.execute(
                    f"SELECT COUNT(*) FROM {table} JOIN sessions ON sessions.id={table}.session_id "
                    "WHERE sessions.source=?", (source,)).fetchone()[0]
    return {"status": "readable", "schema_version": SCHEMA_VERSION, **counts,
            "hardware_validated": False, "source_filter":source,
            "size_bytes": Path(db).stat().st_size if source is None else None}


def export_rows(db, session_id):
    """Operator export helper with a bounded, consistent read snapshot."""
    with closing(_connect(db, readonly=True)) as conn:
        conn.execute("BEGIN")
        session = _session(conn, session_id)
        rows, truncated = _result_rows(conn.execute(
            """SELECT timestamp_ms,signal,unit,definition,value,channel,sequence FROM measurements
               WHERE session_id=? ORDER BY timestamp_ms,id LIMIT ?""",
            (session_id,MAX_EXPORT_ROWS+1)), MAX_EXPORT_ROWS)
    if truncated:
        raise ValueError("Session exceeds the export row limit")
    return session, rows
