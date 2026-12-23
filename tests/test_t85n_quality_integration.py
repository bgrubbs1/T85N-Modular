"""Synthetic offline capture report import and read-only query regression checks."""
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import t85n_store as store
from t85n_mcp import OfflineTools
from t85n_quality import import_capture_report, main


class QualityIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.db = self.folder / "fixture.db"
        store.create_store(self.db)
        store.create_session(self.db, "fixture", "simulated", "quality test", 0)
        store.create_session(self.db, "other", "recorded", "recorded test", 0)

    def fixture(self, *, trailer=True):
        path = self.folder / "capture.jsonl"
        records = [
            {"type": "T85L-RX/1", "mask": 1, "nominal_kbps": 500,
             "data_kbps": 2000, "started_unix_ns": 1_000_000},
            [1, 0xFFFFFFFE, 17, False, False, False, "cafe"],
            [1, 1, 17, False, False, False, "cafe"],
        ]
        if trailer:
            records.append({"type": "summary", "mode": "record", "stop_code": 1,
                            "elapsed_ms": 10, "ports": [{"channel": 1, "received": 2,
                            "logged": 2, "overflow_events": 0, "queue_drops": 0,
                            "peak_depth": 1, "received_fps": 200.0}],
                            "observed_loss": False, "all_selected_active": True})
        path.write_text("".join(json.dumps(row) + "\n" for row in records), encoding="utf-8")
        return path

    def invoke(self, path, session="fixture"):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["capture", str(path), "--db", str(self.db), "--session", session])
        return code, json.loads(output.getvalue()), output.getvalue()

    def test_complete_audit_import_is_idempotent_and_aggregate_only(self):
        path = self.fixture()
        original = path.read_bytes()
        code, report, printed = self.invoke(path)
        self.assertEqual(code, 0)
        self.assertGreater(report["metrics_added"], 0)
        self.assertEqual(report["file_sha256"], hashlib.sha256(original).hexdigest())
        self.assertNotIn("cafe", printed)
        rows = OfflineTools(self.db).capture_quality("fixture")["metrics"]
        values = {(row["channel"], row["signal"]): row["value"] for row in rows}
        self.assertEqual(values[("fd1", "capture.observed_frames")], 2)
        self.assertEqual(values[("fd1", "capture.timestamp_wraps")], 1)
        self.assertEqual(values[("capture", "capture.complete")], 1)
        self.assertEqual({row["definition"] for row in rows},
                         {store.CAPTURE_AUDIT_PREFIX + report["file_sha256"]})
        self.assertEqual(store.capture_status(self.db, "fixture")["channels"], [])
        self.assertEqual(self.invoke(path)[1]["metrics_added"], 0)
        self.assertEqual(path.read_bytes(), original)

    def test_incomplete_report_has_unknown_loss_and_no_reported_counters(self):
        path = self.fixture(trailer=False)
        code, report, _ = self.invoke(path)
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "incomplete")
        metrics = store.capture_quality(self.db, "fixture")["metrics"]
        signals = {item["signal"] for item in metrics}
        self.assertNotIn("capture.queue_drops", signals)
        self.assertNotIn("capture.observed_loss", signals)
        self.assertIn("capture.summary_present", signals)
        self.assertIn("capture.incomplete", signals)

    def test_synthetic_policy_and_query_bounds(self):
        path = self.fixture()
        self.assertEqual(self.invoke(path, "other")[0], 0)
        passive = OfflineTools(self.db)
        self.assertTrue(passive.capture_quality("other")["observations_present"])
        self.assertTrue(passive.capture_quality("other", limit=1)["truncated"])
        self.assertEqual(OfflineTools(self.db, "synthetic-review")
                         .capture_quality("other")["error"], "profile_denied")
        self.assertFalse(passive.capture_quality("fixture")["observations_present"])

    def test_malformed_input_never_modifies_store(self):
        path = self.fixture()
        path.write_bytes(b"{bad recording")
        before = self.db.read_bytes()
        code, result, printed = self.invoke(path)
        self.assertEqual(code, 2)
        self.assertIn("error", result)
        self.assertNotIn("bad recording", printed)
        self.assertEqual(self.db.read_bytes(), before)

    def test_invalid_aggregate_does_not_write_partial_metrics(self):
        _, report, _ = self.invoke(self.fixture())
        report["ports"][0]["observed_frames"] = -1
        count_before = store.session_summary(self.db, "fixture")["sample_count"]
        with self.assertRaises(ValueError):
            import_capture_report(self.db, "fixture", report)
        self.assertEqual(store.session_summary(self.db, "fixture")["sample_count"], count_before)

    def test_quality_view_admits_only_canonical_aggregate_rows(self):
        samples = [
            {"signal": "fixture.voltage", "definition": "operator", "channel": "fixture", "value": 12.0},
            {"signal": "capture.observed_frames", "definition": store.CAPTURE_AUDIT_PREFIX + "invalid",
             "channel": "fd1", "value": 99},
            {"signal": "unrelated.signal", "definition": store.CAPTURE_AUDIT_PREFIX + "a" * 64,
             "channel": "fd1", "value": 42},
            {"signal": "capture.observed_frames", "definition": store.CAPTURE_AUDIT_PREFIX + "a" * 64,
             "channel": "unrelated", "value": 43},
        ]
        store.append_samples(self.db, "fixture",
                             [{**row, "timestamp_ms": 1, "unit": "count"} for row in samples])
        self.assertFalse(store.capture_quality(self.db, "fixture")["observations_present"])
        coverage = store.capture_status(self.db, "fixture")["channels"]
        self.assertEqual([row["channel"] for row in coverage], ["fixture"])


if __name__ == "__main__":
    unittest.main()
