"""Synthetic tests for optional offline MDF4 numerical-observation export."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

try:
    from asammdf import MDF
except ImportError:
    MDF = None

import t85n_mf4 as export
import t85n_import
import t85n_store as store


class MF4Tests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.db = self.root / "fixture.db"
        store.create_store(self.db)
        store.create_session(self.db, "trip-a", "simulated", "fixture <A> & B", 1000)
        store.create_session(self.db, "trip-empty", "bench", "empty fixture", 5000)
        self.path = self.root / "fixture.mf4"

    def sample(self, timestamp, value, *, signal="fixture.speed", unit="rpm",
               definition="operator", channel="bench-a", sequence=0):
        return {"timestamp_ms": timestamp, "signal": signal, "unit": unit, "value": value,
                "definition": definition, "channel": channel, "sequence": sequence}

    def header_metadata(self, mdf):
        root = ElementTree.fromstring(mdf.header.comment)
        return json.loads(root.findtext(".//{*}TX"))

    def test_optional_dependency_error(self):
        with patch.dict(sys.modules, {"asammdf": None}):
            with self.assertRaisesRegex(RuntimeError, "optional offline MF4"):
                export.export_mf4(self.db, "trip-a", self.path)
        self.assertFalse(self.path.exists())

    def test_destination_validation_and_existing_file(self):
        with self.assertRaisesRegex(ValueError, ".mf4"):
            export.export_mf4(self.db, "trip-a", self.root / "fixture.txt")
        self.path.write_bytes(b"existing destination")
        with self.assertRaises(FileExistsError):
            export.export_mf4(self.db, "trip-a", self.path)
        self.assertEqual(self.path.read_bytes(), b"existing destination")

    @unittest.skipIf(MDF is None, "Optional asammdf is not installed")
    def test_groups_duplicates_sequences_and_provenance(self):
        rows = [
            self.sample(1005, 12.25, sequence=2),
            self.sample(1005, 13.5, sequence=0),
            self.sample(1012, 19.75, sequence=1),
            self.sample(1020, 2, unit="m/s"),
            self.sample(1021, 3, definition="reference & test"),
            self.sample(1025, -8, channel="bench-b"),
            self.sample(1000, 1, signal="very.long.signal." * 5 + "µ"),
        ]
        store.append_samples(self.db, "trip-a", rows)
        db_before = self.db.read_bytes()
        receipt = export.export_mf4(self.db, "trip-a", self.path)
        self.assertEqual(receipt, {"rows": 7, "groups": 5, "source": "simulated",
                                   "hardware_validated": False, "time_synchronized": False})
        self.assertEqual(self.db.read_bytes(), db_before)

        expected = {}
        for row in rows:
            key = tuple(row[field] for field in ("signal", "unit", "definition", "channel"))
            expected.setdefault(key, []).append(row)
        with MDF(self.path) as mdf:
            self.assertEqual(mdf.version, "4.10")
            self.assertEqual(len(mdf.groups), len(expected))
            header = self.header_metadata(mdf)
            self.assertEqual(header["source"], "simulated")
            self.assertEqual(header["session_id"], "trip-a")
            self.assertEqual(header["label"], "fixture <A> & B")
            self.assertEqual(header["started_ms"], 1000)
            self.assertFalse(header["hardware_validated"])
            self.assertFalse(header["time_synchronized"])
            self.assertFalse(header["interpolated"])
            self.assertEqual(mdf.header.start_time.year, 1970)
            seen_names = set()
            seen_groups = set()
            for index, group in enumerate(mdf.groups):
                names = [channel.name for channel in group.channels]
                self.assertEqual(len(names), 4)
                self.assertTrue(all(len(name) <= 32 for name in names))
                self.assertTrue(seen_names.isdisjoint(names))
                seen_names.update(names)
                value = mdf.get(group=index, index=1)
                sequence = mdf.get(group=index, index=2)
                elapsed = mdf.get(group=index, index=3)
                metadata = json.loads(value.comment)
                key = tuple(metadata[field] for field in ("signal", "unit", "definition", "channel"))
                self.assertEqual(json.loads(group.channel_group.comment), metadata)
                self.assertEqual(metadata["source"], "simulated")
                self.assertEqual(metadata["session_id"], "trip-a")
                self.assertFalse(metadata["hardware_validated"])
                self.assertNotIn(key, seen_groups)
                seen_groups.add(key)
                records = expected[key]
                offsets = [row["timestamp_ms"] - 1000 for row in records]
                self.assertEqual(value.unit, key[1])
                self.assertEqual(value.samples.tolist(), [row["value"] for row in records])
                self.assertEqual(value.timestamps.tolist(), [ms / 1000 for ms in offsets])
                self.assertEqual(sequence.samples.tolist(), [row["sequence"] for row in records])
                self.assertEqual(elapsed.samples.tolist(), offsets)
            self.assertEqual(seen_groups, set(expected))
        self.assertEqual(list(self.root.glob(".t85n-*.mf4")), [])

    @unittest.skipIf(MDF is None, "Optional asammdf is not installed")
    def test_exact_large_integers_are_retained(self):
        timestamp = store.MAX_INTEGER
        sequence = store.MAX_INTEGER
        store.append_samples(self.db, "trip-a", [self.sample(timestamp, 7, sequence=sequence)])
        export.export_mf4(self.db, "trip-a", self.path)
        with MDF(self.path) as mdf:
            self.assertEqual(mdf.get(group=0, index=2).samples.tolist(), [sequence])
            self.assertEqual(mdf.get(group=0, index=3).samples.tolist(), [timestamp - 1000])

    @unittest.skipIf(MDF is None, "Optional asammdf is not installed")
    def test_operator_import_cli_exports_mf4(self):
        store.append_samples(self.db, "trip-a", [self.sample(1005, 12.25)])
        output = io.StringIO()
        with patch.object(sys, "argv", ["t85n_import.py", "--db", str(self.db),
                                       "export-mf4", "trip-a", str(self.path)]):
            with contextlib.redirect_stdout(output):
                t85n_import.main()
        self.assertEqual(json.loads(output.getvalue())["rows"], 1)
        with MDF(self.path) as mdf:
            self.assertEqual(mdf.get(group=0, index=1).samples.tolist(), [12.25])

    @unittest.skipIf(MDF is None, "Optional asammdf is not installed")
    def test_empty_session_retains_provenance(self):
        receipt = export.export_mf4(self.db, "trip-empty", self.path)
        self.assertEqual(receipt["rows"], 0)
        self.assertEqual(receipt["groups"], 0)
        with MDF(self.path) as mdf:
            self.assertEqual(len(mdf.groups), 0)
            self.assertEqual(self.header_metadata(mdf)["source"], "bench")

    @unittest.skipIf(MDF is None, "Optional asammdf is not installed")
    def test_atomic_creation_preserves_a_racing_destination(self):
        store.append_samples(self.db, "trip-a", [self.sample(1010, 10)])
        real_link = os.link

        def create_first(source, destination):
            Path(destination).write_bytes(b"concurrent destination")
            real_link(source, destination)

        with patch.object(export.os, "link", side_effect=create_first):
            with self.assertRaises(FileExistsError):
                export.export_mf4(self.db, "trip-a", self.path)
        self.assertEqual(self.path.read_bytes(), b"concurrent destination")
        self.assertEqual(list(self.root.glob(".t85n-*.mf4")), [])

    @unittest.skipIf(MDF is None, "Optional asammdf is not installed")
    def test_non_numeric_observations_are_rejected(self):
        session = store.session_metadata(self.db, "trip-a")
        invalid = self.sample(1010, "not a number")
        with patch.object(store, "export_rows", return_value=(session, [invalid])):
            with self.assertRaisesRegex(ValueError, "finite numerical"):
                export.export_mf4(self.db, "trip-a", self.path)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
