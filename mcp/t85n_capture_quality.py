"""Audit stored capture bytes offline and return aggregate quality evidence.

Loss means the recorder reported overflow events or queue drops. Clock checks
compare recorded dequeue ticks within each channel. They establish neither
physical traffic coverage nor physical timestamp accuracy.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import stat
from pathlib import Path

FORMAT = "T85L-RX/1"
MAX_FILE_BYTES = 256 * 1024 * 1024
MAX_LINE_BYTES = 4096
UINT32_MAX = (1 << 32) - 1
UINT64_MAX = (1 << 64) - 1
HALF_TICK_RANGE = 1 << 31

HEADER_FIELDS = {"type", "mask", "nominal_kbps", "data_kbps", "started_unix_ns"}
SUMMARY_FIELDS = {"type", "mode", "stop_code", "elapsed_ms", "ports",
                  "observed_loss", "all_selected_active"}
EXPECTED_FIELDS = {"expected_per_port", "matches_expected"}
PORT_FIELDS = {"channel", "received", "logged", "overflow_events",
               "queue_drops", "peak_depth", "received_fps"}
FD_LENGTHS = {0, 1, 2, 3, 4, 5, 6, 7, 8, 12, 16, 20, 24, 32, 48, 64}
HEX_DATA = re.compile(r"(?:[0-9a-fA-F]{2}){0,64}")


def _uint(value, maximum=UINT64_MAX):
    return type(value) is int and 0 <= value <= maximum


def _positive_uint(value, maximum):
    return _uint(value, maximum) and value > 0


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def _reject_json_constant(_value):
    raise ValueError("Nonfinite JSON constant")


def _parse_line(raw, number):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_json_object,
                          parse_constant=_reject_json_constant)
    except (ValueError, RecursionError):
        raise ValueError(f"Malformed JSON on capture line {number}") from None


def _header_ports(header):
    if (not isinstance(header, dict) or set(header) != HEADER_FIELDS
            or header["type"] != FORMAT
            or not _positive_uint(header["mask"], 7)
            or not _positive_uint(header["nominal_kbps"], UINT32_MAX)
            or not _positive_uint(header["data_kbps"], UINT32_MAX)
            or not _uint(header["started_unix_ns"])):
        raise ValueError("Invalid capture header")
    return {
        channel: {"channel": channel, "observed_frames": 0,
                  "timestamp_wraps": 0, "timestamp_anomalies": 0,
                  "reported_received": None, "reported_logged": None,
                  "queue_drops": None, "overflow_events": None}
        for channel in range(1, 4) if header["mask"] & (1 << (channel - 1))
    }


def _observe_frame(row, number, ports, previous_ticks):
    def invalid():
        return ValueError(f"Invalid frame on capture line {number}")

    if not isinstance(row, list) or len(row) != 7:
        raise invalid()
    channel, tick, identifier, extended, fd, brs, data_hex = row
    if (not _positive_uint(channel, 3) or channel not in ports
            or not _uint(tick, UINT32_MAX)
            or type(extended) is not bool or type(fd) is not bool
            or type(brs) is not bool or (brs and not fd)
            or not _uint(identifier, 0x1FFFFFFF if extended else 0x7FF)
            or not isinstance(data_hex, str) or HEX_DATA.fullmatch(data_hex) is None):
        raise invalid()
    length = len(data_hex) // 2
    if (fd and length not in FD_LENGTHS) or (not fd and length > 8):
        raise invalid()

    port = ports[channel]
    if channel in previous_ticks:
        difference = tick - previous_ticks[channel]
        if difference < -HALF_TICK_RANGE:
            port["timestamp_wraps"] += 1
        elif difference < 0 or difference >= HALF_TICK_RANGE:
            # A difference of exactly half the range is ambiguous.
            port["timestamp_anomalies"] += 1
    previous_ticks[channel] = tick
    port["observed_frames"] += 1


def _valid_fps(value, elapsed_ms):
    if elapsed_ms == 0:
        return value is None
    if type(value) not in (int, float) or value < 0:
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _validate_summary(summary, ports):
    """Trust trailer counters only after every port and flag reconciles."""
    fields = set(summary)
    if (fields not in (SUMMARY_FIELDS, SUMMARY_FIELDS | EXPECTED_FIELDS)
            or summary["mode"] != "record"
            or type(summary["stop_code"]) is not int
            or not -(1 << 31) <= summary["stop_code"] <= (1 << 31) - 1
            or not _uint(summary["elapsed_ms"])
            or type(summary["observed_loss"]) is not bool
            or type(summary["all_selected_active"]) is not bool
            or not isinstance(summary["ports"], list)
            or len(summary["ports"]) != len(ports)):
        return False

    reported = {}
    for port in summary["ports"]:
        if not isinstance(port, dict) or set(port) != PORT_FIELDS:
            return False
        channel = port["channel"]
        if (not _positive_uint(channel, 3) or channel not in ports or channel in reported
                or not all(_uint(port[field]) for field in
                           ("received", "logged", "overflow_events", "queue_drops", "peak_depth"))
                or not _valid_fps(port["received_fps"], summary["elapsed_ms"])
                or port["logged"] != ports[channel]["observed_frames"]
                or port["received"] != port["logged"] + port["queue_drops"]
                or port["peak_depth"] > port["logged"]
                or (port["received"] and not port["peak_depth"])):
            return False
        reported[channel] = port

    if summary["observed_loss"] != any(
            port["overflow_events"] or port["queue_drops"] for port in reported.values()):
        return False
    if summary["all_selected_active"] != all(port["received"] > 0 for port in reported.values()):
        return False
    if EXPECTED_FIELDS <= fields:
        expected = summary["expected_per_port"]
        if (not _positive_uint(expected, UINT32_MAX)
                or type(summary["matches_expected"]) is not bool
                or summary["matches_expected"] != all(
                    port["received"] == expected for port in reported.values())):
            return False

    for channel, record in reported.items():
        ports[channel].update(reported_received=record["received"],
                              reported_logged=record["logged"],
                              queue_drops=record["queue_drops"],
                              overflow_events=record["overflow_events"])
    return True


def audit_capture(path):
    """Read one bounded local file and report aggregate quality and byte identity.

    Invalid JSON, headers, frames, limits or data after a trailer raise ValueError.
    A missing trailer is incomplete. Unreconciled trailers and tick anomalies
    prevent a complete status, with trailer counters omitted if untrusted.
    """
    path = Path(path)
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Capture input must be a regular file")

    digest = hashlib.sha256()
    total_bytes = 0
    header = None
    summary = None
    ports = {}
    previous_ticks = {}
    with path.open("rb") as source:
        initial = os.fstat(source.fileno())
        if not stat.S_ISREG(initial.st_mode):
            raise ValueError("Capture input must be a regular file")
        if initial.st_size > MAX_FILE_BYTES:
            raise ValueError("Capture exceeds the file size limit")
        number = 0
        while raw := source.readline(MAX_LINE_BYTES + 1):
            number += 1
            total_bytes += len(raw)
            if len(raw) > MAX_LINE_BYTES:
                raise ValueError("Capture exceeds the line size limit")
            if total_bytes > MAX_FILE_BYTES:
                raise ValueError("Capture exceeds the file size limit")
            if summary is not None:
                raise ValueError("Unexpected data after capture summary")
            digest.update(raw)
            record = _parse_line(raw, number)
            if header is None:
                ports = _header_ports(record)
                header = record
            elif isinstance(record, dict) and record.get("type") == "summary":
                summary = record
            else:
                _observe_frame(record, number, ports, previous_ticks)

        final = os.fstat(source.fileno())
        if (total_bytes != initial.st_size or final.st_size != initial.st_size
                or final.st_mtime_ns != initial.st_mtime_ns):
            raise ValueError("Capture changed during audit")

    if header is None:
        raise ValueError("Missing capture header")
    summary_present = summary is not None
    summary_consistent = _validate_summary(summary, ports) if summary_present else None
    trusted = summary if summary_consistent else {}
    if not summary_present:
        status = "incomplete"
    elif not summary_consistent or any(port["timestamp_anomalies"] for port in ports.values()):
        status = "invalid"
    elif trusted["observed_loss"]:
        status = "loss"
    elif (not trusted["all_selected_active"] or not trusted["elapsed_ms"] or trusted["stop_code"] <= 0
          or not trusted.get("matches_expected", True)):
        status = "incomplete"
    else:
        status = "complete"

    return {
        "format": FORMAT,
        "status": status,
        "summary_present": summary_present,
        "summary_consistent": summary_consistent,
        "observed_loss": trusted.get("observed_loss"),
        "loss_scope": "reported_overflow_and_queue_drops",
        "started_ms": header["started_unix_ns"] // 1_000_000,
        "file_sha256": digest.hexdigest(),
        "hardware_validated": False,
        "clock": {
            "source": "recorded_dequeue_tick",
            "counter_bits": 32,
            "ordering_scope": "per_channel",
            "cross_channel_order_validated": False,
            "physical_timestamp_validated": False,
            "started_ms_source": "host_start_unix_ns",
        },
        "stop_code": trusted.get("stop_code"),
        "elapsed_ms": trusted.get("elapsed_ms"),
        "all_selected_active": trusted.get("all_selected_active"),
        "expected_per_port": trusted.get("expected_per_port"),
        "matches_expected": trusted.get("matches_expected"),
        "ports": list(ports.values()),
    }
