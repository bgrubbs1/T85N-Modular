# T85N Modular — UNO Q diagnostic expansion

This is the add-on architecture around the already-designed **single 85 × 80 mm T85L PCB**. The existing shield mates to the UNO Q. An optional compact passive OBD dock sits at the vehicle boundary and a GNSS communications card fits in a taller lid, connected to the existing keyed side J5. An independently powered, region-compatible LTE module may be added after power and antenna qualification.

## Layout

- [OBD boundary dock and connection states](obd-pancake/README.md)
- [J5 GNSS add-on and exact 26-contact map](j5-comms/README.md)
- [Taller parametric case and printable fit-study files](enclosure/README.md)
- [Local SQLite, documented DBC, Parquet and MCP](mcp/README.md)
- [Offline capture quality, SD integrity and optional MDF4 export](docs/CAPTURE-QUALITY.md)
- [Storage-only UNO Q bench sketch](firmware/storage_bench/README.md)
- [Reusable diagnostic skills package](plugins/t85n-recorded-review/README.md)
- [Frozen interface reference](docs/REFERENCE.md)
- [Reading-derived hardware and capture improvements](docs/READING-HARDWARE-IMPROVEMENTS.md)
- [Fresh hardware and dock readiness checks](docs/DOCK-READINESS.md)
- [Baseline software/model evidence](docs/VALIDATION.md)
- [Original diagnostic-tool catalog](docs/TOOLS.md)
- [OBD tool comparison and hardware determination](docs/OBD-CAPABILITY-REVIEW.md)
- [Legacy vehicle-bus reference review](docs/LEGACY-BUS-REFERENCE-REVIEW.md)

The platform provides the original three CAN FD paths (third on J901), single-wire Classical CAN, LIN/K-Line, J1850, analog observations, protected outputs and host logging architecture. The original release is pending physical validation. The base PCB, submitted manufacturing files and existing quotes remain separate.

T85N targets nominal 12 V passenger vehicles. Heavy-duty/24 V/J1939, TPMS RF, LF and key programming are excluded. Manufacturer ECU service remains a separate qualified tool and manufacturer-authorized service process. The diagnostic software defaults to passive, recorded-data analysis. The optional synthetic-review profile restricts queries to simulations. The native microSD storage-only sketch compiles for UNO Q with SdFat; the continuous recorder integration and physical card testing remain pending. The frozen J1850 receive simulation is available in the baseline evidence. Hardware access, shipping pricing, field safety, and sustained throughput require separate evidence.

## Local validation

Run the complete offline Python suite in an isolated Python 3.12 environment. The workflow runs these tests and the storage mock on each GitHub push or pull request.

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r mcp\requirements.txt
$env:PYTHONPATH = "mcp"
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

The frozen baseline has also been replayed locally: all 88 Python tests passed, all original C++ host simulations passed, and all three old profiles compiled without device access. The isolated validation copy is ignored and is not part of the public project tree. See [validation](docs/VALIDATION.md).
