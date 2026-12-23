# T85L and T85N dock readiness review

Date: 2026-12-23. This follow-up evaluates the frozen T85L assembly data, the T85N passive boundary dock, the J5 accessory concept and the recently added legacy-network reference notes. The physical prototype remains the next evidence gate.

## Fresh verified checks

| Check | Result |
|---|---|
| Frozen T85L SHA-256 manifest | All 325 entries matched. |
| Native KiCad DRC on an isolated copy, all severities | 0 violations, 0 unconnected items, 0 schematic parity issues. |
| Native KiCad ERC on an isolated copy, all severities | 0 violations. |
| Fitted reference counts in source BOM | 406 total, 397 top SMT and 9 through-hole. |
| J1 and passive dock | The native board has 16 pads. All 12 documented normal passive connections have assigned nets. The other four dock paths default open. |
| Service and fault requirements | All 48 table entries across the two service states and the fault state specify an open T85L branch. This is a specification check on a dock concept. |
| J5 accessory | All 26 CSV contact nets match the native PCB. Only the three documented GNSS loom contacts are admitted. |
| FD3 and storage | Keyed J901 has three contacts and J8 is present. Physical connector retention, termination and storage operation await bench tests. |
| Existing architecture tests | 3/3 pass. |
| Frozen Python baseline on isolated WSL copy | 88/88 pass; stdio exercised all 24 baseline tools with simulated data. |
| Frozen C++ simulations on isolated WSL copy | All check.sh stages pass, including the three modeled SPI rates, packed/receive checks, 58 simulated boots and legacy receiver integrity checks. |

The rerun of the modeled packed recording stress demonstrates a material limitation worth testing: in the simulated 8 MHz case with 2,000 offered frames on each port, a 10 ms reader interval, changing identifiers and changing bytes, the count-only receive model reports all frames received while the recording model reports 2,820 queue drops before draining. These are synthetic results. The full-rate recording claim depends on the independent counts and sustained storage path on actual hardware. See [reading-derived improvements](READING-HARDWARE-IMPROVEMENTS.md) and [validation](VALIDATION.md).

## Dock and enclosure acceptance requirements

- Verify the actual passive dock using a current-limited, isolated bench fixture. Check intended continuity, open unused contacts, electrical silence when unpowered, and a physically separate service interface. The mode table and failure table express requirements only. The T85N package currently includes an engineering concept for the dock.
- Confirm keyed mating orientation, harness strain relief, connector load support, enclosure fit and access to connectors. Current case CAD is a fit study. Qualify real parts, tolerances, temperature and retention.
- Establish accessory spare-current and key-off behavior before powering a GNSS module from J5. Confirm antenna clearance and backfeed isolation. Give any higher-current cellular accessory its own qualified supply path.
- Check selectable termination and passive receiver signal quality independently on all three FD channels and the legacy receive paths. Measure timestamp uncertainty, queue loss and error indications under mixed capture and storage workloads.
- Run safe-off, supply fault, temperature, sleep and power-loss recording checks on the isolated assembled prototype. Establish evidence for the six shared-budget output positions independently of the passive diagnostic data interface.

The [legacy-network review](LEGACY-BUS-REFERENCE-REVIEW.md) reinforces that connector compatibility, a historical community implementation, and access to a recorded-data file do not establish coverage of a vehicle-specific protocol. Maintain the documented interface and offline signal-definition approach. Manufacturer-compatible service equipment is separate from the passive diagnostic stack.

No new hardware is necessary to review already-recorded diagnostic files. The biggest unresolved engineering issues are measured capture performance, protected power/ground behavior, physical assembly and the remaining evidence for the legacy receivers. The source validation figures and the dock table support a bounded prototype test plan, not a manufacturing or vehicle-operation sign-off.
