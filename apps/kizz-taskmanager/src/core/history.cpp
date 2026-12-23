#include "history.h"

#include "text.h"

#include <algorithm>

namespace kizz {

void History::add(const Frame &frame, int64_t unixSeconds)
{
    const SystemSample &s = frame.sys;
    if (!s.memTotal || !s.memAvailable || *s.memTotal == 0)
        return;
    const int64_t minute = unixSeconds / 60;
    // The clock can be set back. Old entries would then sit in the future.
    while (!m_slots.empty() && m_slots.back().data.minute > minute)
        m_slots.pop_back();
    if (m_slots.empty() || m_slots.back().data.minute != minute) {
        Slot slot;
        slot.data.minute = minute;
        slot.data.seen = true;
        m_slots.push_back(slot);
    }
    while (m_slots.front().data.minute <= minute - kMinutes)
        m_slots.pop_front();

    Slot &slot = m_slots.back();
    const App *mem = nullptr, *cpu = nullptr;
    for (const App &a : frame.apps) {
        if (a.system || a.self)
            continue;
        if (a.mem.get() && (!mem || *a.mem.get() > *mem->mem.get()))
            mem = &a;
        if (a.cpu.get() && (!cpu || *a.cpu.get() > *cpu->cpu.get()))
            cpu = &a;
    }
    const double percent =
        100.0 * (static_cast<double>(*s.memTotal) - static_cast<double>(*s.memAvailable)) / static_cast<double>(*s.memTotal);
    if (percent >= slot.data.memPercent) {
        slot.data.memPercent = percent;
        slot.data.memApp = mem ? mem->name : std::string();
        slot.data.memAppBytes = mem ? *mem->mem.get() : 0;
    }
    if (s.cpu) {
        slot.cpuSum += *s.cpu;
        slot.data.cpuPercent = slot.cpuSum / ++slot.cpuCount;
        if (*s.cpu > slot.cpuTop) {
            slot.cpuTop = *s.cpu;
            slot.data.cpuApp = cpu ? cpu->name : std::string();
            slot.data.cpuAppPercent = cpu ? *cpu->cpu.get() : 0;
        }
    }
}

std::vector<HistoryMinute> History::minutes(int64_t unixSeconds) const
{
    const int64_t last = unixSeconds / 60;
    std::vector<HistoryMinute> out(kMinutes);
    for (int i = 0; i < kMinutes; ++i)
        out[static_cast<size_t>(i)].minute = last - kMinutes + 1 + i;
    for (const Slot &s : m_slots) {
        const int64_t at = s.data.minute - (last - kMinutes + 1);
        if (at >= 0 && at < kMinutes)
            out[static_cast<size_t>(at)] = s.data;
    }
    return out;
}

bool History::wasSlow(const HistoryMinute &m)
{
    return m.seen && (m.memPercent >= 90 || m.cpuPercent.value_or(0) >= 85);
}

std::string History::describe(const HistoryMinute &m)
{
    if (!m.seen)
        return "Task Manager wasn't open, so there is nothing to show.";
    std::string s = "Memory reached " + formatPercent(m.memPercent);
    if (m.cpuPercent)
        s += " and the processor was at " + formatPercent(m.cpuPercent) + " on average";
    s += ".";
    if (!m.memApp.empty())
        s += " " + m.memApp + " used the most memory (" + formatBytes(m.memAppBytes) + ").";
    if (!m.cpuApp.empty() && m.cpuAppPercent >= 5)
        s += " " + m.cpuApp + " used the processor the most (" + formatPercent(m.cpuAppPercent) + ").";
    if (!wasSlow(m))
        s += " Nothing here should have felt slow.";
    return s;
}

} // namespace kizz
