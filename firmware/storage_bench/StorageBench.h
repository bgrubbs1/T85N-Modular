#pragma once

#include <stdint.h>
#include <stddef.h>

struct StorageSink {
    virtual size_t append(const uint8_t* bytes, size_t count) = 0;
    virtual bool sync() = 0;
    virtual ~StorageSink() {}
};

// One bounded, append-only record. A failed append or sync latches the writer.
class StorageBench {
public:
    static constexpr size_t recordBytes = 16;
    static constexpr size_t maxPayload = 12;

    explicit StorageBench(StorageSink& sink) : sink_(sink) {}

    bool enqueue(const uint8_t* data, size_t size) {
        if (failed_ || queued_ || size > maxPayload || (!data && size)) {
            return false;
        }
        pending_[0] = 0xa5;
        pending_[1] = uint8_t(size);
        for (size_t index = 0; index < maxPayload; ++index) {
            pending_[index + 2] = index < size ? data[index] : 0;
        }
        const uint16_t checksum = crc(pending_, recordBytes - 2);
        pending_[14] = uint8_t(checksum);
        pending_[15] = uint8_t(checksum >> 8);
        queued_ = true;
        return true;
    }

    bool flush() {
        if (failed_) {
            return false;
        }
        if (queued_) {
            if (sink_.append(pending_, recordBytes) != recordBytes) {
                failed_ = true;
                return false;
            }
            queued_ = false;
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
    uint8_t pending_[recordBytes];
    bool queued_ = false;
    bool failed_ = false;
};
