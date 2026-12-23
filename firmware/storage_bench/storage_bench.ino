#include <SPI.h>
#include <SdFat.h>
#include "StorageBench.h"

// Isolated storage bench only. Keep vehicle, output loads and external power disconnected.
static const char* kFile = "T85BENCH.DAT";
static const int kCs = A5;
static const uint32_t kMaxRecords = 4096;
static const uint32_t kBenchmarkRecords = 256;
SdFat32 sd;

static void deselectOtherSpiDevices() {
    // Frozen T85L board chip selects; keep each non-card device deselected.
    const int pins[] = {D9, D10, A2};
    for (int pin : pins) {
        digitalWrite(pin, HIGH);
        pinMode(pin, OUTPUT);
    }
}

static bool existingRecordsValid(uint32_t& count) {
    count = 0;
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
    count = size / sizeof(record);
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
    uint32_t existing = 0;
    if (!sd.begin(SdSpiConfig(kCs, SHARED_SPI, SD_SCK_MHZ(4)))
        || !existingRecordsValid(existing)) {
        Serial.println("SD init or record validation failed");
        return;
    }
    SdSink sink;
    if (!sink.file.open(kFile, O_WRONLY | O_CREAT | O_APPEND)) {
        Serial.println("open failed");
        return;
    }
    StorageBench bench(sink, StorageBench::maxQueuedRecords);
    const uint32_t room = kMaxRecords - existing;
    const uint32_t target = room < kBenchmarkRecords ? room : kBenchmarkRecords;
    uint32_t confirmed = 0;
    bool wrote = true;
    const uint32_t started = millis();
    while (confirmed < target && wrote) {
        const uint32_t remaining = target - confirmed;
        const size_t batch = remaining < StorageBench::maxQueuedRecords
            ? remaining : StorageBench::maxQueuedRecords;
        for (size_t index = 0; index < batch; ++index) {
            const uint32_t ordinal = existing + confirmed + index;
            const uint8_t sample[] = {'T', '8', '5', 'N',
                uint8_t(ordinal), uint8_t(ordinal >> 8),
                uint8_t(ordinal >> 16), uint8_t(ordinal >> 24)};
            if (!bench.enqueue(sample, sizeof(sample))) {
                wrote = false;
                break;
            }
        }
        if (wrote) {
            wrote = bench.flush();
            if (wrote) {
                confirmed += batch;
            }
        }
    }
    if (wrote) {
        wrote = bench.readyToSleep();
    }
    const bool closed = sink.file.close();
    Serial.println(wrote && closed ? "sync and close reported success" : "write or sync failed");
    Serial.print("Records with successful batch sync: ");
    Serial.println(confirmed);
    Serial.print("Elapsed ms: ");
    Serial.println(millis() - started);
}

void loop() {}
