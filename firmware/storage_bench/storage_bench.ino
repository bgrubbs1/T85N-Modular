#include <SPI.h>
#include <SdFat.h>
#include "StorageBench.h"

// Isolated storage bench only. Keep vehicle, output loads and external power disconnected.
static const char* kFile = "T85BENCH.DAT";
static const int kCs = A5;
static const uint32_t kMaxRecords = 4096;
SdFat32 sd;

static void deselectOtherSpiDevices() {
    // Frozen T85L board chip selects; keep each non-card device deselected.
    const int pins[] = {D9, D10, A2};
    for (int pin : pins) {
        digitalWrite(pin, HIGH);
        pinMode(pin, OUTPUT);
    }
}

static bool existingRecordsValid() {
    if (!sd.exists(kFile)) {
        return true;
    }
    File32 file = sd.open(kFile, O_RDONLY);
    if (!file) {
        return false;
    }
    const uint32_t size = file.fileSize();
    if (size % StorageBench::recordBytes || size / StorageBench::recordBytes >= kMaxRecords) {
        file.close();
        return false;
    }
    uint8_t record[StorageBench::recordBytes];
    for (uint32_t index = 0; index < size / sizeof(record); ++index) {
        if (file.read(record, sizeof(record)) != sizeof(record)
            || !StorageBench::valid(record, sizeof(record))) {
            file.close();
            return false;
        }
    }
    return file.close();
}

class SdSink : public StorageSink {
public:
    File32 file;

    size_t append(const uint8_t* bytes, size_t count) override {
        return file.write(bytes, count);
    }

    bool sync() override { return file.sync(); }
};

void setup() {
    Serial.begin(115200);
    deselectOtherSpiDevices();
    if (!sd.begin(SdSpiConfig(kCs, SHARED_SPI, SD_SCK_MHZ(4)))
        || !existingRecordsValid()) {
        Serial.println("SD init or record validation failed");
        return;
    }
    SdSink sink;
    if (!sink.file.open(kFile, O_WRONLY | O_CREAT | O_APPEND)) {
        Serial.println("open failed");
        return;
    }
    StorageBench bench(sink);
    const uint8_t sample[] = {'T', '8', '5', 'N'};
    const bool wrote = bench.enqueue(sample, sizeof(sample)) && bench.readyToSleep();
    const bool closed = sink.file.close();
    Serial.println(wrote && closed ? "sync and close reported success" : "write or sync failed");
}

void loop() {}
