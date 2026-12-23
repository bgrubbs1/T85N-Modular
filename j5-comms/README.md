# J5 GNSS communications add-on

The frozen T85L remains one 85 × 80 mm top-mounted UNO Q shield. A small carrier fits in the taller lid and uses the existing side-facing keyed Hirose DF11-series J5 connection. The sixteen-pin vehicle interface stays at the base. Module insertion and removal occur with power disconnected.

[The 26-contact map](J5-pinout.csv) was extracted directly from the frozen KiCad PCB with the installed pcbnew API. Pin naming follows the board pad numbers and must be checked against the mating drawing. GNSS has a 3.3 V serial receive path at J5.15 and signal return at J5.25. Switched 5 V on J5.20 is a power candidate after spare-current, start-up and backfeed measurements. The remaining contacts are omitted from the GNSS loom. The 12 V vehicle-derived rail at J5.24 and shared logic/power rails require explicit load qualification.

## Receiver and optional modem

Use a GNSS receiver with a 3.3 V UART output, NMEA messages, an integrated or approved external antenna and documented supply. The existing receiver code supports a 9600-baud RMC observation. The Adafruit Ultimate GPS breakout is an example of the low-power receiver class. [Adafruit receiver documentation](https://learn.adafruit.com/adafruit-ultimate-gps?view=all).

Give the GNSS card its own fused current-limited supply path and an initial maximum 100 mA load allowance, pending measured spare current. Check independent shutdown and backfeed before board use. An optional LTE modem needs an independent approved regulated supply, local energy storage and its own switched power domain. For scale, Quectel EG915U hardware guidance calls for a supply capable of 2 A peak when LTE only is used, at approximately 3.8 V. [Quectel hardware guidance](https://quectel.com/content/uploads/2024/02/Quectel_EG915U_Series_Hardware_Design_V1.1.pdf#page=36). Do not infer spare capacity from the T85L regulator rating. The modem connection may use a supported USB interface at the UNO Q, and its battery sleep load and connection must be measured. No SIM, subscription, Internet access or outbound telemetry is configured.

## Fit

Target the 60 × 46 mm upper option tray within the base outline. Place the GNSS antenna toward the plastic lid, clear of metal, the UNO Q Wi-Fi antenna and the power circuitry. If LTE is purchased, confirm regional radio approval and antenna separation, and place its antenna at the opposite edge. Use an external antenna grommet only where required. The J5 harness remains short, keyed, detachable and strain relieved. Record the actual plug body and bend-radius measurement before declaring fit. TPMS RF, LF and key programming are excluded.

## Qty-1 planning estimate

See [Budget.csv](Budget.csv). Figures are engineering allowances only in USD, with shipping, tax, modem subscription and PCBWay minimum/setup fees open.
