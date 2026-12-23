// Plain data shared by the collector, the grouper and the verdict rules.
// Rule for every number here: std::nullopt means "could not be read". It is
// never turned into 0, so the UI can show a dash instead of a false zero.
#pragma once

#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>

namespace kizz {

// A pid alone can be reused by another program. Together with its start time
// it names one process for as long as the PC is on.
struct ProcId {
    int pid = 0;
    uint64_t start = 0; // clock ticks since boot
    bool operator==(const ProcId &) const = default;
};

// What /proc said about one process, before any maths.
struct RawProc {
    ProcId id;
    int ppid = 0;
    std::string comm;
    char state = '?';
    bool kernel = false;
    uint64_t cpuTicks = 0;
    int nice = 0;
    uint64_t rssBytes = 0;

    std::optional<unsigned> uid; // real user
    std::optional<unsigned> euid;
    std::vector<std::string> args;
    std::string exe;    // empty when the kernel won't tell us
    std::string cgroup; // v2 path, for example /user.slice/.../app-foo-1.scope

    std::optional<uint64_t> ioRead, ioWrite; // bytes since the process started
};

// One graphics client. The same client can be visible through several file
// descriptors, and even several processes, so it carries its own identity.
struct GpuClient {
    std::string id;                          // device + client number
    std::map<std::string, uint64_t> busyNs;  // engine -> busy time
    std::map<std::string, uint64_t> cycles;  // engine -> busy cycles (Intel xe)
    std::map<std::string, uint64_t> totalCycles;
    std::optional<uint64_t> vramBytes;
};

struct GpuRead {
    bool readable = false; // false: we were not allowed to look
    bool opaque = false;   // uses a graphics card whose driver shares no numbers
    std::vector<GpuClient> clients;
};

enum class ProcKind {
    Program,  // the app itself, or something we don't recognise
    Helper,   // useless without its app: tabs, crash reporters, Wine services
    Launcher, // a script or wrapper that waits for the app
    Wrapper   // sandbox plumbing
};

struct Proc {
    RawProc raw;
    std::optional<double> cpu; // percent of the whole PC
    std::optional<uint64_t> mem;
    bool memExact = false; // true: shared memory split fairly (PSS)
    std::optional<double> readBps, writeBps;
    std::optional<double> gpu;            // busiest engine, percent
    std::map<std::string, double> engines; // engine -> percent
    std::optional<uint64_t> vram;

    ProcKind kind = ProcKind::Program;
    std::string label; // plain words, for example "Tab or page"
};

// Adds up numbers while remembering that some could not be read.
struct Sum {
    double value = 0;
    int known = 0;
    int missing = 0;

    template <class T> void add(const std::optional<T> &v)
    {
        if (v) {
            value += static_cast<double>(*v);
            ++known;
        } else {
            ++missing;
        }
    }
    // Unknown when nothing was readable, or when the readable part is 0 and
    // the hidden part could be anything.
    std::optional<double> get() const
    {
        if (known == 0 || (missing > 0 && value <= 0))
            return std::nullopt;
        return value;
    }
    bool partial() const { return missing > 0 && get().has_value(); }
};

struct App {
    std::string key;
    std::string name;
    std::string icon;
    bool system = false;
    bool self = false; // this task manager
    bool game = false;
    bool browser = false;
    bool flatpak = false;
    bool autostart = false; // started with the PC
    bool paused = false;

    std::vector<Proc> procs;
    Sum cpu, mem, gpu, vram, disk;
    bool memExact = true;

    // Parts that probably stayed behind after the app closed.
    std::vector<ProcId> leftovers;
    double leftoverMem = 0;

    double busySeconds = 0; // how long it has used a lot of processor

    uint64_t oldestStart() const;
};

struct SystemSample {
    std::optional<double> cpu; // percent
    std::optional<uint64_t> memTotal, memAvailable, swapTotal, swapFree;
    std::optional<bool> swapIsZram;
    std::optional<double> memPressure; // PSI "some avg10", percent
    std::optional<double> ioPressure;  // the same for waiting on the drive
    std::optional<uint64_t> driveTotal, driveFree; // the drive with the user's files
    std::optional<double> netRxBps, netTxBps;
    std::optional<double> gpu;
    bool gpuPartial = false;
    std::optional<double> diskBps; // only what we are allowed to see
    bool diskPartial = false;
    std::optional<uint64_t> bootTime; // unix seconds
    double busySeconds = 0;           // how long the whole PC has been busy
    long ticksPerSecond = 100;
};

struct Frame {
    double time = 0; // seconds, any steady clock
    SystemSample sys;
    std::vector<App> apps;

    const App *find(const std::string &key) const;
};

} // namespace kizz
