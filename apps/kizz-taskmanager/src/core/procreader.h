// Reads /proc and /sys. No maths and no opinions: only what the files say.
// Both roots can be swapped for a fake tree in tests.
#pragma once

#include "types.h"

#include <filesystem>

namespace kizz {

struct SystemRaw {
    std::optional<uint64_t> cpuTotal, cpuIdle;
    std::optional<uint64_t> bootTime;
    std::optional<uint64_t> memTotal, memAvailable, swapTotal, swapFree;
    std::optional<bool> swapIsZram;
    std::optional<double> memPressure, ioPressure;
    std::optional<uint64_t> netRx, netTx;
    std::optional<double> gpuBusy;
};

class ProcReader
{
public:
    explicit ProcReader(std::filesystem::path proc = "/proc", std::filesystem::path sys = "/sys");

    std::vector<int> pids() const;

    // The cheap part, needed on every refresh. Empty if the process is gone.
    std::optional<RawProc> readStat(int pid) const;
    // User, command line, program and cgroup. These rarely change.
    void readIdentity(RawProc &p) const;
    void readIo(RawProc &p) const;
    // Everything above in one go.
    std::optional<RawProc> read(int pid) const;

    std::optional<uint64_t> readPss(int pid) const;
    GpuRead readGpu(int pid) const;
    SystemRaw readSystem() const;
    std::vector<int> threads(int pid) const;

private:
    std::filesystem::path m_proc, m_sys;
    uint64_t m_page;
};

std::optional<std::string> readFile(const std::filesystem::path &path);
std::vector<std::string> splitArgs(const std::string &raw);

} // namespace kizz
