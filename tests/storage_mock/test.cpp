#include "../../firmware/storage_bench/StorageBench.h"
#include <cassert>
#include <vector>

struct MockSink : StorageSink {
    std::vector<uint8_t> bytes;
    size_t limit = StorageBench::recordBytes;
    bool sync_ok = true;

    size_t append(const uint8_t* data, size_t count) override {
        const size_t written = count < limit ? count : limit;
        bytes.insert(bytes.end(), data, data + written);
        return written;
    }

    bool sync() override { return sync_ok; }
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
}
