// The last hour, one entry per minute. Lives in memory only and is gone when
// the window closes.
#pragma once

#include "types.h"

#include <deque>

namespace kizz {

struct HistoryMinute {
    int64_t minute = 0; // unix time / 60
    bool seen = false;  // false: Task Manager wasn't looking
    double memPercent = 0;               // highest
    std::optional<double> cpuPercent;    // average
    std::string memApp, cpuApp;          // biggest at the worst moment
    double memAppBytes = 0, cpuAppPercent = 0;
};

class History
{
public:
    static constexpr int kMinutes = 60;

    void add(const Frame &frame, int64_t unixSeconds);
    // Always kMinutes entries, oldest first, ending with the current minute.
    std::vector<HistoryMinute> minutes(int64_t unixSeconds) const;

    static std::string describe(const HistoryMinute &m);
    static bool wasSlow(const HistoryMinute &m);

private:
    struct Slot {
        HistoryMinute data;
        double cpuSum = 0;
        int cpuCount = 0;
        double cpuTop = -1;
    };
    std::deque<Slot> m_slots;
};

} // namespace kizz
