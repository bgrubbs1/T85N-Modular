"""Read-only integrity audit of the synthetic StorageBench record format."""

import binascii
import hashlib
import os
import stat
from pathlib import Path

RECORD_BYTES = 16
MAX_PAYLOAD_BYTES = 12
MAX_FILE_BYTES = 256 * 1024 * 1024
CHUNK_BYTES = 1024 * 1024


def _valid_record(record):
    return (record[0] == 0xA5 and record[1] <= MAX_PAYLOAD_BYTES
            and binascii.crc_hqx(record[:14], 0xFFFF)
            == int.from_bytes(record[14:16], "little"))


def audit_storage(path):
    """Count record integrity failures and the readable, contiguous valid prefix.

    Validate fixed record boundaries exactly as StorageBench::valid does. Do not
    expose record contents or infer actual storage hardware behavior.
    """
    path = Path(path)
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("Expected a regular StorageBench file")

    digest = hashlib.sha256()
    valid_records = 0
    corrupt_records = 0
    first_corruption_offset = None
    bytes_read = 0
    with path.open("rb") as stream:
        initial = os.fstat(stream.fileno())
        size = initial.st_size
        if not stat.S_ISREG(initial.st_mode):
            raise ValueError("Expected a regular StorageBench file")
        if size > MAX_FILE_BYTES:
            raise ValueError("StorageBench file exceeds the 256 MiB audit limit")

        while bytes_read < size:
            count = min(CHUNK_BYTES, size - bytes_read)
            chunk = stream.read(count)
            if len(chunk) != count:
                raise ValueError("StorageBench file changed during audit")
            digest.update(chunk)
            complete_bytes = len(chunk) - len(chunk) % RECORD_BYTES
            for offset in range(0, complete_bytes, RECORD_BYTES):
                record = chunk[offset:offset + RECORD_BYTES]
                if _valid_record(record):
                    valid_records += 1
                else:
                    corrupt_records += 1
                    if first_corruption_offset is None:
                        first_corruption_offset = bytes_read + offset
            bytes_read += count

        final = os.fstat(stream.fileno())
        if final.st_size != size or final.st_mtime_ns != initial.st_mtime_ns:
            raise ValueError("StorageBench file changed during audit")

    complete_records, torn_tail_bytes = divmod(size, RECORD_BYTES)
    valid_prefix_bytes = (complete_records * RECORD_BYTES
                          if first_corruption_offset is None else first_corruption_offset)
    if corrupt_records:
        status = "invalid"
    elif torn_tail_bytes:
        status = "incomplete"
    elif size:
        status = "complete"
    else:
        status = "empty"

    return {
        "status": status,
        "size_bytes": size,
        "record_bytes": RECORD_BYTES,
        "complete_records": complete_records,
        "valid_records": valid_records,
        "corrupt_records": corrupt_records,
        "valid_prefix_records": valid_prefix_bytes // RECORD_BYTES,
        "valid_prefix_bytes": valid_prefix_bytes,
        "first_corruption_offset": first_corruption_offset,
        "torn_tail_bytes": torn_tail_bytes,
        "torn_tail_offset": complete_records * RECORD_BYTES if torn_tail_bytes else None,
        "sha256": digest.hexdigest(),
        "hardware_validated": False,
    }
