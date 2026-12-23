# Offline capture and storage quality

The capture audit checks previously recorded T85L-RX/1 JSON Lines files. It reads the file locally with bounded memory and returns channel counts, trailer reconciliation, timestamp-wrap and ambiguity counts, and SHA-256 file identity. Individual frame identifiers and payloads remain in the operator's recording. The electrical and physical capture behavior of T85L still requires independent bench qualification.

## Operator commands

Use an isolated Python 3.12 environment from this repository root.

```powershell
python mcp\t85n_quality.py capture private\recording.capture.jsonl
python mcp\t85n_quality.py capture private\recording.capture.jsonl --db private\session.db --session demo
python mcp\t85n_quality.py storage private\T85BENCH.DAT
```

The optional import requires an existing session whose declared source and start time match the operator's recording. It stores only numerical aggregate metrics in one atomic batch. The report's file hash is part of the measurement definition, making identical repeated imports idempotent. A malformed input fails before a database write. The `capture_quality` read-only MCP tool exposes the aggregate audit metrics in bounded responses; its synthetic-review profile admits only simulated sessions.

### Capture evidence

| Report status | Meaning |
|---|---|
| complete | Header, records and trailer reconcile, selected channels reported activity, stop succeeded, and the recorder reported no drops or overflow indications or ambiguous tick ordering. |
| loss | The consistent trailer reports drops or overflow indications. |
| incomplete | The trailer is absent or a consistent report has an inactive channel, unmet expected count, unsuccessful stop or zero elapsed observation interval. |
| invalid | Recording data or trailer evidence is inconsistent, or per-channel timestamp ordering is ambiguous. |

An intact trailer is necessary for a complete result. Its observed record counts must agree with its logged counts. Trusted received counts reconcile with logged plus queue drops. Contradictory trailer counters are withheld. Time validation uses recorded 32-bit MCU dequeue milliseconds per channel, detects wrap and ambiguous jumps, and makes no claim about physical frame arrival or cross-channel ordering. A complete audit establishes recorded-file consistency.

### SD-record integrity

The storage audit checks the fixed 16-byte synthetic StorageBench record format, validates its CRC, and reports the contiguous valid prefix, total intact or damaged blocks, first corrupt-block offset and torn trailing bytes. It preserves the input and reports a boundary for a separate recovery decision. It never guesses a record after corruption or exposes sample payloads. The native storage-only sketch uses a bounded synthetic batch to measure card write and sync behavior on later isolated hardware.

Both commands limit input to 256 MiB. The capture parser limits each line to 4,096 bytes. Exit code 0 means the audit completed with consistent evidence; code 1 marks loss, incomplete, invalid or empty evidence; code 2 marks a malformed input or failed local import. An exit code alone establishes no physical vehicle or card behavior.

## Optional MDF4 exchange

```powershell
python -m pip install -r mcp\requirements-mf4.txt
python mcp\t85n_import.py --db private\session.db export-mf4 demo private\demo.mf4
```

The optional export creates MDF 4.10 using [asammdf](https://asammdf.readthedocs.io/en/stable/api.html) from existing documented numerical observations. It groups signals by their complete name, unit, definition and channel identity, keeps time offsets and sequence values exactly in companion channels, and preserves source and session provenance. The 1970 header time is an explicitly disclosed placeholder. Time axes are relative to the stored session start, without claiming synchronized physical timestamps. Creation refuses to replace an existing file. Keep resulting MDF4 files with local private recording data.

Existing documented DBC and Parquet functionality remains available. A recorded-LIN LDF importer and controller hardware timestamp integration remain follow-up work. The capture audit makes incomplete or lossy recordings visible; it does not remove controller or shared-bus contention. Use the [dock readiness review](DOCK-READINESS.md) for the pending isolated bench and three-channel performance checks.
