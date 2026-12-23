# Legacy vehicle-bus reference review

Reviewed 2026-12-23 at the user's request. These are historical or community references, not an authoritative compatibility set for T85N. Some discuss reverse engineering or vehicle control. This note records only high-level architecture and provenance; it intentionally omits vehicle-specific message identifiers, payloads, timing, control sequences, and reproduction steps.

## What is relevant to T85N

- An OBD connector is a physical access point, not proof that every vehicle network or message behind it is standardized OBD-II. OEM body, comfort, infotainment and diagnostic networks can use different interfaces and semantics.
- Network names such as MINI K-CAN, BMW I-BUS, and Volkswagen comfort CAN are not interchangeable with one another or with generic emissions diagnostics. Protocol, wiring, and support are generation- and vehicle-specific.
- A third-party interface may expose traffic beyond standardized emissions data. That does not establish that T85N's dock, transceiver, firmware, or recorded-data tools support that network.
- These materials reinforce the existing T85N boundary: local recorded-data review only; no bus injection, replay to a vehicle, steering/comfort actuation, coding, or service operations. Keep experiments synthetic or on electrically isolated bench fixtures.
- The DEF CON Mini paper is a security case study, not a T85N implementation guide. Its high-level lesson is to keep passive observation, bench experiments, and vehicle operation as distinct evidence classes; a bench demonstration does not establish safe vehicle behavior.
- No additional hardware is justified by these references for decoding files already recorded elsewhere. Any proposal to add a physical network needs its own verified pinout, interface design, licensing/provenance review, and isolated electrical validation.

## Source notes

| Reference | Review status and safe takeaway |
|---|---|
| [TheKSmith, “Hack Vehicle Bus Cheap & Easy,” part 1](https://theksmith.com/software/hack-vehicle-bus-cheap-easy-part-1/) and [part 2](https://theksmith.com/software/hack-vehicle-bus-cheap-easy-part-2/) | The supplied pages could not be retrieved during this review. Their content was not used to derive implementation details. Treat as informal, vehicle-specific material unless independently verified. |
| [DEF CON 21, “How to Hack Your Mini Cooper” paper](https://media.defcon.org/DEF%20CON%2021/DEF%20CON%2021%20presentations/DEF%20CON%2021%20-%20Staggs-How-to-Hack-Your-Mini-Cooper-Updated.pdf) | Search indexing surfaced a public paper matching the supplied filename. The attached “WP 2” file was not available in the workspace, so an exact revision match is unconfirmed. The paper concerns a specific older MINI and includes operational message-level material; this repository does not reproduce its identifiers, payloads, wiring, or procedures. The transferable lesson is to distinguish passive logs and isolated bench evidence from on-vehicle behavior. |
| [Steering-Wheel-Interface](https://github.com/theksmith/Steering-Wheel-Interface) | The repository describes an Android interface for radio steering-wheel buttons on certain Jeep/Chrysler/Dodge vehicles and marks the project discontinued in 2014, pointing to a successor. It is an example of a vehicle-specific interface, not a generic OBD scanner. GitHub reports no asserted license; no code was reused. |
| [MINI CAN reverse-engineering PDF](http://bobodyne.com/web-docs/robots/MINI/CAN/MINI_CAN.pdf) | Search indexing identifies a historical, vehicle-specific reverse-engineering document. It is not treated as an OEM specification or a T85N-compatible DBC. This repository does not reproduce its message tables or control semantics. |
| [CanHack](http://www.canhack.org/) | The supplied domain could not be retrieved. Search results surfaced Canis Labs/CANPico materials with a similar name, but the relationship to this URL was not established; no conclusions are attributed to it. |
| [SECUduino Volkswagen comfort-CAN article](http://secuduino.blogspot.com/2011/04/grupo-volkswagen-can-confort.html) | Search indexing identifies a 2011 community project about a Volkswagen comfort network. This is a separate, vehicle-specific domain from generic emissions OBD. No actuation procedure or message data is reproduced. |
| [Archived OpenBMW bus page](http://web.archive.org/web/20041204074622/www.openbmw.org/bus/) | The supplied archive could not be retrieved. Its 2004 capture date makes it historical context only, not current wiring or compatibility authority. |
| [Resler I-BUS interface](http://www.reslers.de/IBUS/index.html) | The supplied legacy URL could not be retrieved. Search results for related Resler documentation describe an interface to a BMW-specific I-BUS with receive and control functions. It is not generic OBD-II; no control details are adopted. |
| [LoopyBunny K-CAN notes](http://www.loopybunny.co.uk/CarPC/k_can.html) | The supplied page returned no usable content in this review. Treat as an unverified, model-specific historical reference; no signal mapping or control claims are adopted. |

Unavailable links are recorded for provenance, not as evidence that their contents were fully audited. Search-result summaries were used only to identify broad subject matter, not to validate technical behavior.

## T85N disposition

T85N's passive OBD dock documentation covers the specified standard connector cavities; it does not add a BMW I-BUS, MINI K-CAN, Volkswagen comfort-CAN, or Chrysler-specific interface. The nine T85N MCP tools remain local SQLite readers. Importing any future third-party capture would require a separately documented, offline parser and explicit provenance; this review adds neither hardware nor software support.

See the [OBD capability review](OBD-CAPABILITY-REVIEW.md), [dock connection states](../obd-pancake/Connection-states.csv), and [validation status](VALIDATION.md).
