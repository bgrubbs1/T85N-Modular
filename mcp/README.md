# Local session store and diagnostic review

The T85N server uses a fixed local SQLite session database with named, read-only MCP tools. The operator imports documents, previously recorded measurements or aggregate capture-quality reports, and exports Parquet or optional MDF4 snapshots. The standard passive profile reviews stored data. The opt-in synthetic-review profile restricts its data queries to sessions marked simulated. Both profiles deny live vehicle actions and MCP writes.

## Windows PowerShell

Use an isolated Python 3.12 environment. Run commands from the repository root. The example files contain synthetic test data.

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r mcp\requirements.txt
& .\.venv\Scripts\python.exe mcp\t85n_import.py --db private\trips.db init
& .\.venv\Scripts\python.exe mcp\t85n_import.py --db private\trips.db new-session demo --source simulated --label "Synthetic fixture" --started-ms 0
& .\.venv\Scripts\python.exe mcp\t85n_import.py --db private\trips.db import-samples demo examples\synthetic-samples.jsonl
& .\.venv\Scripts\python.exe mcp\t85n_import.py --db private\trips.db import-dtcs demo examples\synthetic-dtcs.jsonl
& .\.venv\Scripts\python.exe mcp\t85n_import.py --db private\trips.db export-parquet demo private\demo.parquet
```

Configure your local MCP client using [the example](../plugins/t85n-mcp.example.json). Use the absolute path of the isolated Python executable and your private database. The following command opens the local stdio service for an MCP client. Run it through the client configuration for routine use.

```powershell
& .\.venv\Scripts\python.exe mcp\t85n_mcp.py --db private\trips.db --profile passive
```

## Recorded data and DBC

Each measurement has a timestamp in milliseconds, a documented signal name and unit, a finite numeric value, channel, optional sequence and definition identifier. The session includes its operator-declared source (simulated, bench or recorded). Writes are operator CLI actions, atomic by batch. Repeating an identical reading is idempotent; a conflicting reading with the same key is rejected. The MCP interface uses SQLite read-only URI access, fixed startup path and bounded responses.

For an owner-supplied, documented DBC and already stored frame file, use the offline decoder. Frame records must have integer arbitration_id, boolean extended, data_hex, timestamp_ms and channel. No acquisition or sending operation is performed.

```powershell
& .\.venv\Scripts\python.exe mcp\t85n_import.py --db private\trips.db decode-dbc demo private\synthetic-frames.jsonl --dbc private\documented-fixture.dbc
```

The example command requires your own files. [cantools](https://cantools.readthedocs.io/en/latest/) applies only the supplied definitions and scaling. The definition hash is retained with every decoded numerical signal; unknown frame definitions are counted and skipped. Mixed units or different definition versions are separate comparison groups, and a cross-provenance difference is omitted. DTC observations retain their recorded status and time. Absence of records is unknown.

Parquet exports are explicit operator actions and refuse existing output paths. The files preserve source, units, definition, timestamps and the hardware-validation flag. Keep VINs, captures, calibration exports, location information, private databases and DBCs outside version control. The recorded data's origin is operator-declared, not independently authenticated by the store.

## Capture and storage integrity

```powershell
& .\.venv\Scripts\python.exe mcp\t85n_quality.py capture private\recording.capture.jsonl
& .\.venv\Scripts\python.exe mcp\t85n_quality.py capture private\recording.capture.jsonl --db private\trips.db --session demo
& .\.venv\Scripts\python.exe mcp\t85n_quality.py storage private\T85BENCH.DAT
```

Use an existing session matching the operator-declared source and recording start time. The capture audit imports aggregate counts and integrity flags only. The bounded read-only `capture_quality` MCP tool displays those metrics with their file digest and source. An incomplete trailer or reported loss prevents treating the recording as complete.

For optional numerical-observation MDF4 export, install the separate dependency and specify a new output file.

```powershell
& .\.venv\Scripts\python.exe -m pip install -r mcp\requirements-mf4.txt
& .\.venv\Scripts\python.exe mcp\t85n_import.py --db private\trips.db export-mf4 demo private\demo.mf4
```

See [quality and recovery semantics](../docs/CAPTURE-QUALITY.md).

See [tool catalog](../docs/TOOLS.md) and [skills package](../plugins/t85n-recorded-review/README.md).
