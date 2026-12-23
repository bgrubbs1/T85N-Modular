# Frozen T85L reference

This T85N repository is developed alongside, and depends on, the original frozen 85 × 80 mm T85L board. It preserves the separate board revision and production request. No new PCB manufacturing package is included. Existing functionality is described at the level established by the frozen schematic and software evidence.

- Board: SHA-256 7dbb1bbf3cf7133f0286df67f648de410a264dbb20af6f0f3db770793dc21f12.
- Schematic: SHA-256 8d693be2ff7004ce8abeCA3361e6cf087e792f4e663c8203c7ea2967c64ffcae.
- Frozen board: three CAN FD physical paths, single-wire Classical CAN, K-Line/LIN, J1850, six shared-budget output positions, six analog input positions, microSD socket, protected nominal 12 V supply and ATtiny supervisor.
- No physical prototype, current draw, vehicle connectivity, live transmit, thermal or load-dump qualification is established.
- The original release records 406 fitted references, 397 top SMT and nine through-hole. The new options are unquoted planning concepts.

## Background reading

The project's reading list includes the following owner-supplied references:

- Yogesh Ojha, *Car Hacking 101: Practical Guide to Exploiting CAN-Bus using Instrument Cluster Simulator*, Medium, Part I (28 pages), Part II (32 pages), and Part III (21 pages).
- Craig Smith, *The Car Hacker’s Handbook*, No Starch Press, 2016.
- CSS Electronics, *CAN Bus – The Ultimate Guide (PDF | 240+ Pages | 17 Intros)*. The supplied three-page PDF records the guide overview.

These references provide background for vehicle-network terminology, interpretation of recorded CAN data, instrument-cluster simulation, and defensive interface review. T85N's practical diagnostic review is scoped to recorded or synthetic data and isolated lab fixtures. The public repository records bibliographic citations; the original reference documents are retained privately.

See the [reading-derived hardware and capture improvement backlog](READING-HARDWARE-IMPROVEMENTS.md) for full-text coverage, source checks and prioritized validation tasks.
