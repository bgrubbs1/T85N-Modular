# OBD tool capability review

Reviewed 2026-12-23 against the published T85N repository and representative consumer, OEM-enhanced and open-source diagnostic tools. This is a feature comparison, not a claim that every OBD product was evaluated or that any external tool's vehicle coverage was independently verified.

## T85N baseline

The T85N MCP service exposes ten read-only tools over one startup-selected local SQLite database: session listing and summaries, recorded signal queries and snapshots, session comparisons, recorded DTCs, capture coverage, capture quality, storage health and access-policy reporting. Operator CLI utilities import normalized samples, DTC observations and aggregate capture-quality reports, decode supplied frame records with a user-supplied DBC, and export numerical measurements to Parquet or optional MDF4.

The older 24-tool T85L suite in [TOOLS.md](TOOLS.md) is source-reference functionality, not part of the new T85N service. T85N's MCP server does not connect to a vehicle or CAN adapter, request OBD data, clear codes, or perform ECU service. It does not currently ingest and decode raw OBD-II/ISO-TP responses.

## Comparison and transferable ideas

- [OBDLink](https://www.obdlink.com/obd-apps/obdlink-app/) and [BlueDriver](https://us.bluedriver.com/products/bluedriver-pro-scanner) document live PID views, freeze-frame data, emissions readiness, Mode 06 tests, vehicle information, and enhanced diagnostics on supported vehicles. These are useful categories for offline recorded-data review; their live and manufacturer-specific functions are not T85N capabilities.
- [FORScan](https://forscan.org/documentation_Android.html) documents multi-module code reading, PID logging and service functions. Such vehicle-specific service operations stay with separate qualified equipment and manufacturer procedures.
- [python-OBD](https://github.com/brendan-w/python-OBD/blob/master/docs/Command%20Tables.md) is a useful reference for standard service/PID organization, including Mode 02 freeze-frame values and Mode 09 vehicle information.
- [OBDium](https://github.com/provrb/obdium) demonstrates an OBD-focused MCP, supported-PID and readiness views, freeze frames, graphs, and local demo replay. Its repository declares GPL-3.0; it is a feature reference only. No OBDium code is included in T85N.

External feature descriptions are vendor or project claims and do not establish T85N compatibility, vehicle coverage, or validation.

## Recommended software work

These are recommendations only; this review adds no decoder, importer, database schema, or MCP tools.

1. Add an operator-invoked importer for already-recorded standard OBD captures. Reassemble complete ISO-TP messages offline and retain the original bytes, timestamp, ECU response ID, source, and decoder-definition version. Unknown or incomplete data must remain unknown rather than being guessed.
2. Decode common Mode 01 values, supported-PID bitmaps, and emissions-readiness status from imported evidence.
3. Add Mode 02 freeze-frame observations linked to the DTC that triggered them, while preserving timestamps and source.
4. Consider Modes 03, 07 and 0A DTC observations plus Mode 05/06 monitor results. Preserve raw results and use documented, versioned definitions; do not infer manufacturer-specific meaning.
5. Treat Mode 09 VIN and trip/location data as private local information. Do not expose or publish them by default; any future MCP view needs explicit redaction and local privacy behavior.

The storage design already preserves source labels, timestamps, units and DBC definition hashes for measurements. The same provenance discipline should carry through any future OBD importer. A generic capture format and synthetic replay fixtures would provide useful interoperability and regression tests without connecting a vehicle.

## Hardware determination

No new hardware is required to decode OBD captures that were already recorded by another tool or supplied as local files. The planned passive dock maps the common lines: single-wire CAN on cavity 1; J1850 on 2/10; secondary CAN on 3/11; primary CAN on 6/14; and the legacy line on 7/15. See [connection states](../obd-pancake/Connection-states.csv). In the documented normal mode these are passive pass-through connections; service modes disconnect the T85L branch.

This mapping is design documentation, not proof of electrical continuity, vehicle compatibility, or safe operation. The dock has not been physically validated, and continuous capture, SD throughput, bus loading/termination, key-off current, and vehicle operation remain unverified. These are validation tasks, not evidence that the offline decoder needs another component. The existing nominal-12-V passenger-vehicle scope still excludes 24 V/J1939, DoIP/Ethernet, TPMS RF, LF/key programming and other unsupported hardware domains.

SAE [J1979-2 / OBDonUDS](https://saemobilus.sae.org/standards/j1979-2_202604-e-e-diagnostic-test-modes-obdonuds) is a future software-format consideration for recorded diagnostic traffic. OBDonUDS is not itself synonymous with DoIP; no live UDS support or transport compatibility is claimed here.

## Evidence boundary

The comparison does not change T85N's passive, local-only MCP policy. No physical prototype, real-vehicle OBD behavior, or live legacy-protocol operation is established by this review. See [validation status](VALIDATION.md) and the [OBD dock design](../obd-pancake/README.md).

Historical BMW, MINI, Volkswagen, and Chrysler community bus references are separately cataloged in [legacy vehicle-bus reference review](LEGACY-BUS-REFERENCE-REVIEW.md). They do not expand T85N's supported network scope.
