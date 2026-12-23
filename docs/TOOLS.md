# Existing diagnostic tools and supported T85N scope

The frozen T85L host suite tested all 24 original MCP tools through local stdio using simulated data. These remain source-reference capabilities; T85N does not publish unrestricted bus control or a vehicle-service interface.

| Group | Existing recorded-data tools |
|---|---|
| Telemetry and fault information | observed_obd_sensors, get_vehicle_snapshot, query_telemetry, read_vin, read_dtcs, observed_freeze_frames |
| Capture, decode and comparison | last_can_window, last_fd_samples, decode_legacy, decode_diagnostic_reply, decode_enet_stream, read_fuel_table, observed_calibration |
| Device, power and storage health | device_status, safety_status, check_bench_health, last_isolated_check, get_capabilities, bus_status, logging_status |
| Sensor information | gps_fix, decode_accessory (GPS use only for T85N) |
| Out of T85N scope | observed_j1939, decode_j1939, TPMS mode of decode_accessory |

VIN, trip and location information belong in private local files. The AI can interpret captured measurements or manufacturer service results; the separate qualified tool remains under operator control. An inaccessible or stale record is unknown. Gateway access does not imply actual vehicle support. Use the original T85L software in an isolated local environment to reproduce its 24-tool baseline.

## New T85N local MCP service

| Group | New tools |
|---|---|
| Session and recorded telemetry | list_sessions, session_summary, session_snapshot, query_signals, read_dtcs |
| Documented signal comparison | compare_sessions |
| Observation coverage and storage | capture_status, capture_quality, storage_health |
| Configuration-locked profile evidence | get_access_policy |

The service accepts a single startup-selected SQLite database and exposes read-only recorded observations. Documented DBC decoding, capture integrity audits and Parquet or optional MDF4 export are explicit local operator CLI commands. The opt-in synthetic-review profile filters every session query to simulated records; recorded and bench sessions remain available for passive review.

The T85N service does not yet decode raw OBD-II/ISO-TP responses. A representative external-tool comparison, offline software recommendations, and the hardware-scope determination are documented in [OBD capability review](OBD-CAPABILITY-REVIEW.md).
