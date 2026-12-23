"""Synthetic checks for offline StorageBench integrity auditing."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import t85n_storage_quality as quality


def record(payload=b"", *, marker=0xA5, declared_length=None):
    length = len(payload) if declared_length is None else declared_length
    header = bytes((marker, length)) + payload.ljust(12, b"\x00")
    crc = 0xFFFF
    for value in header:
        crc ^= value << 8
        for _ in range(8):
            crc = ((crc << 1) ^ (0x1021 if crc & 0x8000 else 0)) & 0xFFFF
    return header + crc.to_bytes(2, "little")


class StorageQualityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "synthetic.bin"

    def audit(self, data):
        self.path.write_bytes(data)
        before = self.path.stat()
        result = quality.audit_storage(self.path)
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(self.path.stat().st_mtime_ns, before.st_mtime_ns)
        self.assertEqual(result["size_bytes"], len(data))
        self.assertEqual(result["sha256"], hashlib.sha256(data).hexdigest())
        self.assertFalse(result["hardware_validated"])
        return result

    def test_clean_records_including_length_bounds(self):
        data = record() + record(b"a" * 12) + record(b"test")
        with patch.object(quality, "CHUNK_BYTES", 16):
            result = self.audit(data)
        self.assertEqual(result, {
            "status": "complete",
            "size_bytes": 48,
            "record_bytes": 16,
            "complete_records": 3,
            "valid_records": 3,
            "corrupt_records": 0,
            "valid_prefix_records": 3,
            "valid_prefix_bytes": 48,
            "first_corruption_offset": None,
            "torn_tail_bytes": 0,
            "torn_tail_offset": None,
            "sha256": hashlib.sha256(data).hexdigest(),
            "hardware_validated": False,
        })

    def test_crc_corruption_and_later_valid_record(self):
        invalid = bytearray(record(b"test"))
        invalid[15] ^= 1
        result = self.audit(record() + invalid + record(b"again"))
        self.assertEqual(result["status"], "invalid")
        self.assertEqual(result["complete_records"], 3)
        self.assertEqual(result["valid_records"], 2)
        self.assertEqual(result["corrupt_records"], 1)
        self.assertEqual(result["first_corruption_offset"], 16)
        self.assertEqual(result["valid_prefix_records"], 1)
        self.assertEqual(result["valid_prefix_bytes"], 16)

    def test_invalid_marker_and_length_with_valid_checksums(self):
        result = self.audit(record(marker=0xA4) + record(declared_length=13) + record())
        self.assertEqual(result["status"], "invalid")
        self.assertEqual(result["valid_prefix_records"], 0)
        self.assertEqual(result["valid_records"], 1)
        self.assertEqual(result["corrupt_records"], 2)
        self.assertEqual(result["first_corruption_offset"], 0)

    def test_torn_tail(self):
        for prefix in (b"", record(b"test")):
            for tail_size in (1, 7, 15):
                with self.subTest(prefix_size=len(prefix), tail_size=tail_size):
                    result = self.audit(prefix + record()[:tail_size])
                    self.assertEqual(result["status"], "incomplete")
                    self.assertEqual(result["valid_prefix_bytes"], len(prefix))
                    self.assertEqual(result["valid_prefix_records"], len(prefix) // 16)
                    self.assertEqual(result["corrupt_records"], 0)
                    self.assertIsNone(result["first_corruption_offset"])
                    self.assertEqual(result["torn_tail_bytes"], tail_size)
                    self.assertEqual(result["torn_tail_offset"], len(prefix))

    def test_corruption_takes_priority_over_torn_tail(self):
        result = self.audit(record(declared_length=13) + record()[:4])
        self.assertEqual(result["status"], "invalid")
        self.assertEqual(result["first_corruption_offset"], 0)
        self.assertEqual(result["valid_prefix_bytes"], 0)
        self.assertEqual(result["torn_tail_bytes"], 4)
        self.assertEqual(result["torn_tail_offset"], 16)

    def test_empty_file(self):
        result = self.audit(b"")
        self.assertEqual(result["status"], "empty")
        self.assertEqual(result["complete_records"], 0)
        self.assertEqual(result["valid_prefix_bytes"], 0)
        self.assertIsNone(result["first_corruption_offset"])
        self.assertIsNone(result["torn_tail_offset"])

    def test_size_limit_and_nonfile(self):
        with patch.object(quality, "MAX_FILE_BYTES", 16):
            self.assertEqual(self.audit(record())["status"], "complete")
            self.path.write_bytes(record() + b"x")
            with self.assertRaisesRegex(ValueError, "audit limit"):
                quality.audit_storage(self.path)
            self.assertEqual(self.path.read_bytes(), record() + b"x")
        with self.assertRaisesRegex(ValueError, "regular"):
            quality.audit_storage(self.path.parent)


if __name__ == "__main__":
    unittest.main()
