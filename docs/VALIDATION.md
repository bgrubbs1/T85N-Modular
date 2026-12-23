# Local validation

The checks below used an isolated copy of the frozen T85L sources in an ignored validation directory. No device was connected, programmed or tested on a vehicle. No quote or submitted file was changed.

| Check | Result |
|---|---|
| Frozen T85L manifest after work | 325 entries, zero mismatches (SHA-256). |
| PCB interface audit | Native KiCad pcbnew extraction verified all J5 and J1 lands, J901 and J8. |
| C++ host simulations | All existing tests/check.sh stages passed. Three passive SPI rates at 1, 4 and 8 MHz; 58 simulated boots, 246 mocked round trips, three CAN request/reply simulation, passive legacy receiver checks, and packed capture tests. |
| Python baseline | 88 of 88 passed in isolated Ubuntu WSL Python 3.12 with the original pinned MCP 2.3.0, messagepack 1.2.4 and router bridge 0.5.3. MCP stdio smoke called all 24 original tools. |
| Windows initial Python attempt | Default installed MCP was incompatible with the source. The complete baseline suite was subsequently run successfully in isolated WSL. |
| UNO Q compile, passive | 129,664 program bytes, 161,704 dynamic memory bytes. |
| UNO Q compile, service fixture | 142,336 program bytes, 170,852 dynamic memory bytes. |
| UNO Q compile, dummy fixture | 133,528 program bytes, 163,596 dynamic memory bytes. |
| Compiler environment | Arduino CLI 1.5.2-rc.1, Zephyr board core 1.1.0 and installed Arduino_RouterBridge 0.4.3. This differs from the frozen reference's documented 0.4.4 library. All builds were compile-only in an ignored directory. |
| Enclosure | Each of the three CAD outputs is one valid solid and a watertight single-body STL. Pairwise solid overlaps are 0 mm³. No physical connector-fit or vibration test. |
| New architecture tests | Three offline structural checks passed, covering J5 loom isolation, the vehicle-branch mode table and estimate arithmetic. |
| Final new Python suite | 18 tests passed in Ubuntu WSL Python 3.12, including all three architecture checks, mocked read-only tool calls, all nine actual stdio tool calls, synthetic-only policy, database integrity, documented DBC units/definition hash, Parquet export, and skill/package checks. |
| Native storage sketch | Compiled for UNO Q Zephyr 1.1.0 and isolated SdFat 2.3.1. 114,252 program bytes, 46,856 dynamic memory bytes. The storage-only sketch deselects other SPI peripherals and appends a fixed synthetic record with CRC to a dedicated file. No continuous capture or hardware SD validation. |
| Storage host simulation | C++11 mock test compiled with warnings treated as errors and passed. Valid records, partial/invalid records, one-record queue, partial write and sync-fault checks. |
| Public candidate scan | All 44 candidate files passed the staged-content check for private paths, quote identifiers, signed downloads, tokens and private-key markers. All 325 frozen hashes also matched. Isolated baseline sources, dependencies, compiler output, logs, credentials and private captures are excluded. |

The 8 MHz model drops 95 frames when a 25 ms stall is injected into the simulated workload. Actual CAN throughput and SD contention remain unmeasured. The compiled profiles demonstrate software build availability only. The original source release remains the hardware reference. The new case and interface documents are engineering concepts.

The initial local helper dispatch and native local software worker timed out. A bounded, owner-authorized follow-up used Terra for the storage benchmark and Luna for the MCP/skills scaffold. The local integration fixed the SDK's MCP 2.x API mismatch and exercised actual stdio after the mock checks. SQLite, documented DBC decoding, Parquet export and all nine additional read-only tools are implemented. The committed CI runs the new Python suite and storage mock. The full frozen baseline remains a local reference. Continuous native SD logging, live legacy transmit, vehicle service, actual board behavior and physical qualification remain outstanding.

## Capture-quality implementation pass

| Check | Verified result |
|---|---|
| Updated T85N Python suite | 56/56 passed in isolated WSL Python 3.12, including actual stdio calls to all ten read-only MCP tools. |
| Stored capture integrity | 14 synthetic tests passed for strict recorded-file parsing, trailer consistency, timestamp wrap/ambiguity, reported loss and malformed or incomplete files. |
| Aggregate import and MCP policy | 6 integration tests passed for repeat imports, incomplete evidence, unknown counts, input privacy, read-only source filtering and bounded queries. |
| SD-record file integrity | 7 synthetic tests passed for CRC failures, valid-prefix location, incomplete tail and original-byte preservation. |
| Optional MDF4 export | 8 tests passed with actual asammdf 8.8.35, including real file readbacks, exact integer time offsets, duplicate observations, sequence and metadata retention, existing-output refusal and the operator CLI entry point. |
| Dock and enclosure contract | 6 architecture tests passed, adding checks for the normal passive state, complete fault requirements and recorded CAD envelopes. |
| Native storage batching | C++11 host mock passed with warnings treated as errors. Default single-record behavior and bounded batches, fault latching and partial-write prefix behavior are checked. |
| UNO Q storage-only build | Arduino Zephyr 1.1.0 and isolated SdFat 2.3.1 compiled successfully. Program uses 115,276 bytes and global memory 47,268 bytes. Compilation performed without device connection or flashing. |
| Frozen source and architecture | The separate [dock recheck](DOCK-READINESS.md) records a fresh 325-entry hash match, zero ERC/DRC/unconnected/parity findings, native contact-map comparisons, 88 baseline Python tests and the full original C++ model checks. |

This pass implements operator-side [capture and storage quality](CAPTURE-QUALITY.md), optional offline MDF4 numerical export and an improved synthetic storage batch benchmark. Files without trustworthy summary counters retain unknown values. Controller-specific hardware timestamp extraction, LIN LDF decoding, detailed controller error-frame reporting and real sustained three-channel capture remain future work. The 2,820 modeled recording-queue drops reported in the separate dock review remain a performance finding. A storage-only compile and an internally consistent recording audit cannot establish actual loss-free vehicle recording.

Terra and Luna implemented the capture and storage/MDF4 modules in an isolated T85N worktree using the owner-authorized bounded credit allowance, after the local helper and worker attempt produced no implementation. The directing agent integrated the CLI, MCP policy, regression checks, storage benchmark and documentation, and verified the complete suite. Existing submitted T85L manufacturing files remain separate from this software pass.
