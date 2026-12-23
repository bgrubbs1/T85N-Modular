"""Synthetic, offline-only quality tests for stored capture bytes."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import t85n_capture_quality as quality


def header(mask=1):
    return {"type": quality.FORMAT, "mask": mask, "nominal_kbps": 500,
            "data_kbps": 2000, "started_unix_ns": 1700000000123456789}


def frame(channel=1, tick=10):
    return [channel, tick, 0, False, False, False, ""]


def port(channel=1, logged=1, drops=0, overflow=0):
    received = logged + drops
    return {"channel": channel, "received": received, "logged": logged,
            "overflow_events": overflow, "queue_drops": drops,
            "peak_depth": min(received, 1), "received_fps": received / 2}


def trailer(*ports, **changes):
    return {"type": "summary", "mode": "record", "stop_code": 1,
            "elapsed_ms": 2000, "ports": list(ports),
            "observed_loss": any(p["overflow_events"] or p["queue_drops"] for p in ports),
            "all_selected_active": all(p["received"] > 0 for p in ports),
            **changes}


class CaptureQualityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "synthetic.jsonl"

    def write(self, *records):
        data = "".join(json.dumps(record) + "\n" for record in records).encode("utf-8")
        self.path.write_bytes(data)
        return data

    def test_clean_capture_uses_channel_specific_order_and_exact_hash(self):
        data = self.write(header(5), frame(1, 11), frame(3, 4000000000),
                          frame(1, 12), frame(3, 4000000001),
                          trailer(port(3, 2), port(1, 2),
                                  expected_per_port=2, matches_expected=True))
        report = quality.audit_capture(self.path)
        self.assertEqual(report["format"], "T85L-RX/1")
        self.assertEqual(report["status"], "complete")
        self.assertTrue(report["summary_present"])
        self.assertTrue(report["summary_consistent"])
        self.assertFalse(report["observed_loss"])
        self.assertFalse(report["hardware_validated"])
        self.assertEqual(report["started_ms"], 1700000000123)
        self.assertEqual(report["file_sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(report["clock"]["counter_bits"], 32)
        self.assertEqual(report["clock"]["ordering_scope"], "per_channel")
        self.assertFalse(report["clock"]["cross_channel_order_validated"])
        self.assertFalse(report["clock"]["physical_timestamp_validated"])
        self.assertEqual([p["channel"] for p in report["ports"]], [1, 3])
        for item in report["ports"]:
            self.assertEqual(item["observed_frames"], item["reported_logged"])
            self.assertEqual(item["reported_received"], 2)
            self.assertEqual(item["timestamp_anomalies"], 0)
        self.assertTrue(report["matches_expected"])

    def test_unsigned_tick_wrap_is_counted(self):
        self.write(header(), frame(tick=4294967294), frame(tick=2),
                   frame(tick=2), trailer(port(logged=3)))
        report = quality.audit_capture(self.path)
        self.assertEqual(report["status"], "complete")
        self.assertEqual(report["ports"][0]["timestamp_wraps"], 1)
        self.assertEqual(report["ports"][0]["timestamp_anomalies"], 0)

    def test_small_backwards_and_large_forward_ticks_are_anomalies(self):
        self.write(header(), frame(tick=100), frame(tick=99),
                   frame(tick=quality.HALF_TICK_RANGE + 99),
                   frame(tick=99), trailer(port(logged=4)))
        report = quality.audit_capture(self.path)
        self.assertEqual(report["status"], "invalid")
        self.assertTrue(report["summary_consistent"])
        self.assertFalse(report["observed_loss"])
        self.assertEqual(report["ports"][0]["timestamp_anomalies"], 3)
        self.assertEqual(report["ports"][0]["timestamp_wraps"], 0)
        self.assertEqual(report["ports"][0]["reported_logged"], 4)

    def test_missing_trailer_is_incomplete(self):
        self.write(header(3), frame())
        report = quality.audit_capture(self.path)
        self.assertEqual(report["status"], "incomplete")
        self.assertFalse(report["summary_present"])
        self.assertFalse(report["summary_consistent"])
        self.assertIsNone(report["observed_loss"])
        self.assertEqual([p["observed_frames"] for p in report["ports"]], [1, 0])
        for item in report["ports"]:
            self.assertIsNone(item["reported_received"])
            self.assertIsNone(item["reported_logged"])
            self.assertIsNone(item["queue_drops"])
            self.assertIsNone(item["overflow_events"])

    def test_queue_drops_and_overflow_are_reported_loss(self):
        for drops, overflow in ((2, 0), (0, 1), (3, 1)):
            with self.subTest(drops=drops, overflow=overflow):
                self.write(header(), frame(), trailer(port(drops=drops, overflow=overflow),
                           expected_per_port=1 + drops, matches_expected=True))
                report = quality.audit_capture(self.path)
                self.assertEqual(report["status"], "loss")
                self.assertTrue(report["summary_consistent"])
                self.assertTrue(report["observed_loss"])
                self.assertTrue(report["matches_expected"])
                self.assertEqual(report["ports"][0]["queue_drops"], drops)
                self.assertEqual(report["ports"][0]["overflow_events"], overflow)
                self.assertEqual(report["ports"][0]["reported_received"], 1 + drops)

    def test_untrusted_summary_withholds_all_reported_counters(self):
        valid = trailer(port())
        invalid = [
            trailer(port(logged=2)),
            trailer({**port(), "received": 2}),
            trailer({**port(), "logged": True}),
            trailer({**port(), "queue_drops": -1}),
            trailer({**port(), "overflow_events": quality.UINT64_MAX + 1}),
            trailer({**port(), "received_fps": -1.0}),
            trailer({**port(), "peak_depth": False}),
            trailer({**port(), "peak_depth": 2}),
            trailer({**port(), "peak_depth": 0}),
            trailer(port(2)),
            trailer(port(drops=1), observed_loss=False),
            trailer(port(), observed_loss=True),
            trailer(port(), all_selected_active=False),
            trailer(port(), expected_per_port=1, matches_expected=False),
            trailer(port(), matches_expected=True),
            trailer(port(), expected_per_port=0, matches_expected=False),
            {**valid, "elapsed_ms": -1},
            {**valid, "stop_code": True},
            {**valid, "mode": "other"},
            {**valid, "unexpected": 1},
            {"type": "summary"},
        ]
        for index, summary in enumerate(invalid):
            with self.subTest(case=index):
                self.write(header(), frame(), summary)
                report = quality.audit_capture(self.path)
                self.assertEqual(report["status"], "invalid")
                self.assertTrue(report["summary_present"])
                self.assertFalse(report["summary_consistent"])
                self.assertIsNone(report["observed_loss"])
                self.assertEqual(report["ports"][0]["observed_frames"], 1)
                for field in ("reported_received", "reported_logged", "queue_drops", "overflow_events"):
                    self.assertIsNone(report["ports"][0][field])

    def test_duplicate_or_missing_selected_port_is_invalid(self):
        for summary in (trailer(port(1), port(1)), trailer(port(1))):
            self.write(header(3), frame(1), frame(2), summary)
            report = quality.audit_capture(self.path)
            self.assertEqual(report["status"], "invalid")
            self.assertFalse(report["summary_consistent"])
            self.assertTrue(all(p["reported_received"] is None for p in report["ports"]))

    def test_consistent_but_inactive_failed_stop_or_unmet_target_is_incomplete(self):
        for h, frames, summary in (
            (header(3), [frame()], trailer(port(), port(2, 0))),
            (header(), [frame()], trailer(port(), stop_code=-1)),
            (header(), [frame()], trailer(port(), stop_code=0)),
            (header(), [frame()], trailer(port(), expected_per_port=2, matches_expected=False)),
        ):
            self.write(h, *frames, summary)
            report = quality.audit_capture(self.path)
            self.assertTrue(report["summary_consistent"])
            self.assertEqual(report["status"], "incomplete")

    def test_zero_elapsed_trailer_has_unknown_rate_and_is_incomplete(self):
        self.write(header(), frame(),
                   trailer({**port(), "received_fps": None}, elapsed_ms=0))
        report = quality.audit_capture(self.path)
        self.assertTrue(report["summary_consistent"])
        self.assertEqual(report["status"], "incomplete")

    def test_valid_fd_lengths_and_flags(self):
        frames = [[1, index, 0, True, True, True, "ab" * length]
                  for index, length in enumerate(sorted(quality.FD_LENGTHS))]
        self.write(header(), *frames, trailer(port(logged=len(frames))))
        self.assertEqual(quality.audit_capture(self.path)["status"], "complete")

    def test_malformed_headers_and_frames_raise_sanitized_errors(self):
        for h in ({**header(), "mask": True}, header(8),
                  {**header(), "data_kbps": 0}, {**header(), "nominal_kbps": 2.0},
                  {**header(), "started_unix_ns": -1}, {"type": quality.FORMAT}):
            self.write(h)
            with self.assertRaisesRegex(ValueError, "^Invalid capture header$"):
                quality.audit_capture(self.path)

        invalid = [
            frame(channel=2), frame(channel=True), frame(tick=-1),
            frame(tick=quality.UINT32_MAX + 1), frame(tick=1.0),
            [1, 0, 2048, False, False, False, ""],
            [1, 0, 0x20000000, True, True, False, ""],
            [1, 0, 100, 0, False, False, ""],
            [1, 0, 100, False, False, True, ""],
            [1, 0, 100, False, True, False, "a"],
            [1, 0, 100, False, True, False, "ab" * 9],
            [1, 0, 100, False, False, False, "ab" * 12],
            [1, 0, 100, False, True, False, "ab" * 65],
            [1, 0, 100, False, True, False, "payload-secret"],
            {"unexpected": "payload-secret"},
        ]
        for index, row in enumerate(invalid):
            with self.subTest(case=index):
                self.write(header(), row)
                with self.assertRaisesRegex(ValueError, "^Invalid frame on capture line 2$"):
                    quality.audit_capture(self.path)

    def test_strict_json_and_no_data_after_summary(self):
        for raw in (b"\n", b"{broken-payload\n", b"\xff\n", b'{"type":"summary","type":"summary"}\n',
                    b"[NaN]\n"):
            self.write(header())
            with self.path.open("ab") as target:
                target.write(raw)
            with self.assertRaisesRegex(ValueError, "^Malformed JSON on capture line 2$"):
                quality.audit_capture(self.path)
        self.write(header(), frame(), trailer(port()), frame())
        with self.assertRaisesRegex(ValueError, "^Unexpected data after capture summary$"):
            quality.audit_capture(self.path)
        self.path.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "^Missing capture header$"):
            quality.audit_capture(self.path)

    def test_bounds_and_final_line_without_newline(self):
        data = self.write(header(), frame(), trailer(port()))
        self.path.write_bytes(data.rstrip(b"\n"))
        self.assertEqual(quality.audit_capture(self.path)["status"], "complete")
        with patch.object(quality, "MAX_FILE_BYTES", len(data) - 2):
            with self.assertRaisesRegex(ValueError, "file size limit"):
                quality.audit_capture(self.path)
        with patch.object(quality, "MAX_FILE_BYTES", len(data) - 1):
            self.assertEqual(quality.audit_capture(self.path)["status"], "complete")

        line = (json.dumps(header()) + "\n").encode("ascii")
        self.path.write_bytes(b" " * (quality.MAX_LINE_BYTES - len(line)) + line)
        self.assertEqual(quality.audit_capture(self.path)["status"], "incomplete")
        self.path.write_bytes(b" " + self.path.read_bytes())
        with self.assertRaisesRegex(ValueError, "line size limit"):
            quality.audit_capture(self.path)

    def test_file_unchanged_and_frame_details_absent_from_report(self):
        fixture_identifier = 449999999
        fixture_tick = 3456789123
        fixture_payload = "ab11223344556677"
        data = self.write(header(), [1, fixture_tick, fixture_identifier, True, False,
                                     False, fixture_payload], trailer(port()))
        before = self.path.stat()
        report = quality.audit_capture(self.path)
        after = self.path.stat()
        self.assertEqual(report["status"], "complete")
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(before.st_mtime_ns, after.st_mtime_ns)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        encoded = json.dumps(report)
        for private_value in (str(fixture_identifier), str(fixture_tick), fixture_payload):
            self.assertNotIn(private_value, encoded)


if __name__ == "__main__":
    unittest.main()
