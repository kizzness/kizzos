// Turns repeated readings into rates and remembers how long things last.
#pragma once

#include "desktop.h"
#include "grouper.h"
#include "procreader.h"

#include <filesystem>
#include <map>
#include <unordered_map>

namespace kizz {

struct MonitorOptions {
    GroupOptions group;
    // Fair memory numbers (PSS) are slow to read for big programs, so only
    // this much time is spent on them per refresh, oldest numbers first.
    double pssBudgetMs = 25;
    double pssMaxAge = 12;     // seconds before a number is read again
    double leftoverAfter = 10; // seconds before a leftover is believed
    std::filesystem::path home; // whose drive to watch for free space, empty for none
};

class Monitor
{
public:
    // Above this share of the whole PC an app counts as busy.
    static constexpr double kAppBusy = 40;
    static constexpr double kPcBusy = 85;

    Monitor(ProcReader reader, DesktopIndex index, MonitorOptions options);

    // now: seconds on any steady clock.
    Frame sample(double now);

private:
    struct Seen {
        RawProc raw;
        int age = 0; // refreshes since the identity was read
        std::optional<uint64_t> pss;
        uint64_t rssAtPss = 0;
        double pssTime = -1e9; // last attempt
        std::map<std::string, std::map<std::string, uint64_t>> busyNs, cycles, totalCycles;
        bool hadGpu = false;
        bool gpuRead = false;
        GpuRead gpu;
    };

    void readGpu(std::vector<Proc> &procs, double dt);
    void readPss(std::vector<Proc> &procs, double now);

    ProcReader m_reader;
    DesktopIndex m_index;
    MonitorOptions m_options;
    std::unordered_map<int, Seen> m_seen;
    std::optional<SystemRaw> m_lastSystem;
    double m_lastTime = 0;
    std::map<std::string, double> m_busySince;
    std::map<std::string, double> m_leftoverSince;
};

} // namespace kizz
