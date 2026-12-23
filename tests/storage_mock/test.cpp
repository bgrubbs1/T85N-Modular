#include "../../firmware/storage_bench/StorageBench.h"
#include <cassert>
#include <vector>

struct MockSink : StorageSink {
    std::vector<uint8_t> bytes;
    size_t limit = StorageBench::recordBytes;
    bool sync_ok = true;
    size_t appends = 0;
    size_t syncs = 0;

    size_t append(const uint8_t* data, size_t count) override {
        ++appends;
        const size_t written = count < limit ? count : limit;
        bytes.insert(bytes.end(), data, data + written);
        return written;
    }

    bool sync() override { ++syncs; return sync_ok; }
};

int main() {
    uint8_t sample[] = {1, 2, 3};
    MockSink sink;
    StorageBench bench(sink);
    assert(bench.enqueue(sample, sizeof(sample)));
    assert(!bench.enqueue(sample, sizeof(sample))); // one pending record only
    assert(bench.readyToSleep());
    assert(sink.bytes.size() == StorageBench::recordBytes);
    assert(StorageBench::valid(sink.bytes.data(), StorageBench::recordBytes));
    assert(!StorageBench::valid(sink.bytes.data(), StorageBench::recordBytes - 1));
    assert(!StorageBench::valid(nullptr, StorageBench::recordBytes));
    sink.bytes[3] ^= 1;
    assert(!StorageBench::valid(sink.bytes.data(), StorageBench::recordBytes));

    MockSink partial;
    partial.limit = 7;
    StorageBench failedWrite(partial);
    assert(failedWrite.enqueue(sample, sizeof(sample)));
    assert(!failedWrite.readyToSleep());
    assert(failedWrite.faulted());
    assert(!failedWrite.enqueue(sample, sizeof(sample)));
    assert(!failedWrite.flush());

    MockSink failedSync;
    failedSync.sync_ok = false;
    StorageBench failedCommit(failedSync);
    assert(!failedCommit.readyToSleep());
    assert(failedCommit.faulted());
    assert(!bench.enqueue(sample, StorageBench::maxPayload + 1));
    assert(!bench.enqueue(nullptr, 1));

    MockSink batch;
    batch.limit = 3 * StorageBench::recordBytes;
    StorageBench writer(batch, 3);
    for (uint8_t value = 0; value < 3; ++value) {
        assert(writer.enqueue(&value, 1));
    }
    assert(!writer.enqueue(sample, sizeof(sample)));
    assert(writer.flush());
    assert(batch.appends == 1 && batch.syncs == 1);
    for (size_t index = 0; index < 3; ++index) {
        const uint8_t* record = batch.bytes.data() + index * StorageBench::recordBytes;
        assert(StorageBench::valid(record, StorageBench::recordBytes));
        assert(record[2] == index);
    }
    assert(writer.enqueue(sample, sizeof(sample)));
    assert(writer.readyToSleep());
    assert(batch.appends == 2 && batch.syncs == 2);

    MockSink tornBatch;
    tornBatch.limit = StorageBench::recordBytes + 7;
    StorageBench tornWriter(tornBatch, 2);
    assert(tornWriter.enqueue(sample, sizeof(sample)));
    assert(tornWriter.enqueue(sample, sizeof(sample)));
    assert(!tornWriter.flush());
    assert(tornWriter.faulted());
    assert(StorageBench::valid(tornBatch.bytes.data(), StorageBench::recordBytes));
    assert(!tornWriter.flush());
    assert(tornBatch.appends == 1 && tornBatch.syncs == 0);

    MockSink rejected;
    StorageBench invalidCapacity(rejected, StorageBench::maxQueuedRecords + 1);
    assert(invalidCapacity.faulted());
    assert(!invalidCapacity.enqueue(sample, sizeof(sample)));
}
