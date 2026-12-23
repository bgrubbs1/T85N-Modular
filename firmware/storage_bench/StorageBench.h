#pragma once

#include <stdint.h>
#include <stddef.h>

struct StorageSink {
    virtual size_t append(const uint8_t* bytes, size_t count) = 0;
    virtual bool sync() = 0;
    virtual ~StorageSink() {}
};

// Bounded append-only batches. A failed append or sync latches the writer.
class StorageBench {
public:
    static constexpr size_t recordBytes = 16;
    static constexpr size_t maxPayload = 12;
    static constexpr size_t maxQueuedRecords = 32;

    explicit StorageBench(StorageSink& sink, size_t capacity = 1)
        : sink_(sink), capacity_(capacity),
          failed_(capacity == 0 || capacity > maxQueuedRecords) {}

    bool enqueue(const uint8_t* data, size_t size) {
        if (failed_ || queued_ >= capacity_ || size > maxPayload || (!data && size)) {
            return false;
        }
        uint8_t* record = pending_ + queued_ * recordBytes;
        record[0] = 0xa5;
        record[1] = uint8_t(size);
        for (size_t index = 0; index < maxPayload; ++index) {
            record[index + 2] = index < size ? data[index] : 0;
        }
        const uint16_t checksum = crc(record, recordBytes - 2);
        record[14] = uint8_t(checksum);
        record[15] = uint8_t(checksum >> 8);
        ++queued_;
        return true;
    }

    bool flush() {
        if (failed_) {
            return false;
        }
        if (queued_) {
            const size_t bytes = queued_ * recordBytes;
            if (sink_.append(pending_, bytes) != bytes) {
                failed_ = true;
                return false;
            }
            queued_ = 0;
        }
        if (!sink_.sync()) {
            failed_ = true;
            return false;
        }
        return true;
    }

    bool readyToSleep() { return flush(); }
    bool faulted() const { return failed_; }

    static bool valid(const uint8_t* bytes, size_t size) {
        if (!bytes || size != recordBytes || bytes[0] != 0xa5 || bytes[1] > maxPayload) {
            return false;
        }
        const uint16_t checksum = crc(bytes, recordBytes - 2);
        return bytes[14] == uint8_t(checksum) && bytes[15] == uint8_t(checksum >> 8);
    }

private:
    static uint16_t crc(const uint8_t* bytes, size_t count) {
        uint16_t checksum = 0xffff;
        while (count--) {
            checksum ^= uint16_t(*bytes++) << 8;
            for (int bit = 0; bit < 8; ++bit) {
                checksum = (checksum & 0x8000)
                    ? uint16_t((checksum << 1) ^ 0x1021)
                    : uint16_t(checksum << 1);
            }
        }
        return checksum;
    }

    StorageSink& sink_;
    const size_t capacity_;
    uint8_t pending_[maxQueuedRecords * recordBytes];
    size_t queued_ = 0;
    bool failed_ = false;
};
