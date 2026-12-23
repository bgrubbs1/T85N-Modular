# OBD boundary accessory and safe diagnostic dock

T85N retains one flat, frozen T85L board. The normal accessory is a compact, keyed passive dock, with the unused T85L cavity 13 physically open. The dock has a supported mechanical attachment to the vehicle port and housing.

Ford programming and vehicle-specific Ethernet service remain the responsibility of a separate manufacturer-compatible interface. For either service mode the T85L vehicle branch is physically disconnected before using the independent qualified equipment. This design does not provide a programmable elevated-voltage rail, an active pin-routing circuit, an ECU-programming stack or an AI-accessible service selector. [Ford supported diagnostic software information](https://www.motorcraftservice.com/Diagnostic/HelmSupport?categoryId=286&channelId=46&country=usa&language=en-us).

## Connection-state requirements

[Connection-states.csv](Connection-states.csv) specifies every T85L cavity. Service modes are mutually exclusive at the physical boundary, with a single keyed mating cartridge and a commissioning requirement that the passive branch is open before a separate service tool can be attached. No programming path is routed through the diagnostic dock. A software request alone cannot make or change an electrical connection.

| Situation | T85L branch | Service equipment |
|---|---|---|
| Passive normal, compatible dock fitted | Passive continuity only on the permitted cavities | Disconnected |
| Ford service | Completely disconnected at the physical boundary | Separate qualified manufacturer-supported interface |
| Ethernet diagnostic service | Completely disconnected at the physical boundary | Separate compatible manufacturer-supported Ethernet interface |
| Wrong cartridge, ambiguous selection, power loss or fault | Open | Disconnected/de-energized |

There is no simultaneous mode. The selected disconnect principle avoids the elevated-voltage/Ethernet conflict. The user should select a qualified interface using the vehicle's exact module and manufacturer procedure. A custom relay or power design and a compatibility claim would require independent automotive hardware qualification.

## Failure review and costing

[Failure-modes.csv](Failure-modes.csv) defines the independent requirement and evidence for contact weld, reset/brownout, hung software, wrong insertion and backfeed. The safe state depends on physical separation and confirmed continuity loss of the T85L branch. No hardware proof is implied by this table.

[Budget.csv](Budget.csv) covers a simple diagnostic-only dock and its mechanical support. Specialized service equipment, qualification, tool licenses, PCBWay engineering and any board assembly minimum are additional. A passive dock is a separately developed part. It must be measured and tested on isolated fixtures before vehicle use.
