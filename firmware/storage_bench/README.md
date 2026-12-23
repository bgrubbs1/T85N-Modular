# Storage bench

Storage-only synthetic test, compiled for UNO Q and physically untested. Before any physical test, isolate the setup from the vehicle and output loads, confirm protected power, wiring and chip selects, and use a suitable expendable FAT32 card. J8 uses A5 according to the frozen T85L reference. The sketch explicitly deselects the three other on-board SPI devices before card initialization. It appends only to T85BENCH.DAT.

The sketch uses greiman/SdFat 2.3.1 (commit cda057318bec196183d4cc92b01bc1dd64bbfb02), SdFat32, shared SPI at 4 MHz, and the boolean sync result. Its startup scan rejects incomplete or corrupt records and refuses to append at 4096 records; it does not repair the file. A successful sync is a library result, not proof of power-loss durability. Actual SPI compatibility, electrical behavior and card reliability remain unverified.

Each 16-byte record contains a marker, payload length (0-12), zero-padded payload and CRC-16/CCITT-FALSE in little-endian order. At most one record is buffered. A short append or sync failure latches a fault and prevents retry in that instance. `readyToSleep()` flushes and syncs; it does not control power or enter sleep.

Host usage from repository root in WSL: `g++ -std=c++11 -Wall -Wextra -Werror tests/storage_mock/test.cpp -o validation/terra-storage/storage_test && validation/terra-storage/storage_test`.

UNO Q compile passed with Arduino Zephyr 1.1.0 using isolated [SdFat 2.3.1](https://github.com/greiman/SdFat/releases/tag/2.3.1). Final program size was 114,252 bytes and dynamic memory 46,856 bytes. The original Arduino SD 1.3.0 attempt failed on a Zephyr __bss_end declaration conflict; SdFat is the selected backend. Continuous recording alongside the CAN controller requires a separate contention and latency test on the assembled board.
