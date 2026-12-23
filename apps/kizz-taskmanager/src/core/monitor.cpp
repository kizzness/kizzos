#include "monitor.h"

#include <algorithm>
#include <chrono>
#include <set>

#include <unistd.h>

namespace kizz {

namespace {

std::optional<double> rate(std::optional<uint64_t> now, std::optional<uint64_t> before, double dt)
{
    if (!now || !before || dt <= 0 || *now < *before)
        return std::nullopt;
    return static_cast<double>(*now - *before) / dt;
}

} // namespace

Monitor::Monitor(ProcReader reader, DesktopIndex index, MonitorOptions options)
    : m_reader(std::move(reader))
    , m_index(std::move(index))
    , m_options(options)
{
}

Frame Monitor::sample(double now)
{
    const bool first = !m_lastSystem;
    const double dt = now - m_lastTime;
    const SystemRaw raw = m_reader.readSystem();

    Frame frame;
    frame.time = now;
    SystemSample &sys = frame.sys;
    sys.ticksPerSecond = ::sysconf(_SC_CLK_TCK);
    sys.bootTime = raw.bootTime;
    sys.memTotal = raw.memTotal;
    sys.memAvailable = raw.memAvailable;
    sys.swapTotal = raw.swapTotal;
    sys.swapFree = raw.swapFree;
    sys.swapIsZram = raw.swapIsZram;
    sys.memPressure = raw.memPressure;
    sys.ioPressure = raw.ioPressure;
    if (!m_options.home.empty()) {
        std::error_code ec;
        const auto space = std::filesystem::space(m_options.home, ec);
        if (!ec && space.capacity > 0) {
            sys.driveTotal = space.capacity;
            sys.driveFree = space.available;
        }
    }

    double cpuDelta = 0;
    if (!first) {
        sys.netRxBps = rate(raw.netRx, m_lastSystem->netRx, dt);
        sys.netTxBps = rate(raw.netTx, m_lastSystem->netTx, dt);
        if (raw.cpuTotal && m_lastSystem->cpuTotal && *raw.cpuTotal > *m_lastSystem->cpuTotal) {
            cpuDelta = static_cast<double>(*raw.cpuTotal - *m_lastSystem->cpuTotal);
            // Idle time can step back slightly between readings.
            const double idle = *raw.cpuIdle > *m_lastSystem->cpuIdle
                ? static_cast<double>(*raw.cpuIdle - *m_lastSystem->cpuIdle)
                : 0;
            sys.cpu = std::clamp(100.0 * (1.0 - idle / cpuDelta), 0.0, 100.0);
        }
    }

    std::vector<Proc> procs;
    std::unordered_map<int, Seen> seen;
    for (const int pid : m_reader.pids()) {
        auto stat = m_reader.readStat(pid);
        if (!stat || stat->state == 'Z' || stat->state == 'X')
            continue;

        const auto old = m_seen.find(pid);
        const bool known = old != m_seen.end() && old->second.raw.id == stat->id;
        Seen now_ = known ? std::move(old->second) : Seen();

        Proc p;
        p.raw = *stat;
        // Programs change their command line and cgroup right after starting.
        // Later on, looking now and then is enough.
        if (!known || now_.age < 5 || now_.age % 15 == 0) {
            m_reader.readIdentity(p.raw);
        } else {
            p.raw.uid = now_.raw.uid;
            p.raw.euid = now_.raw.euid;
            p.raw.args = now_.raw.args;
            p.raw.exe = now_.raw.exe;
            p.raw.cgroup = now_.raw.cgroup;
        }
        m_reader.readIo(p.raw);

        if (!first) {
            // A process we haven't seen before started after the last look, so
            // everything it has done happened since then.
            const uint64_t ticksBefore = known ? now_.raw.cpuTicks : 0;
            if (cpuDelta > 0 && p.raw.cpuTicks >= ticksBefore)
                p.cpu = std::min(100.0, 100.0 * static_cast<double>(p.raw.cpuTicks - ticksBefore) / cpuDelta);
            const std::optional<uint64_t> zero = 0;
            p.readBps = rate(p.raw.ioRead, known ? now_.raw.ioRead : zero, dt);
            p.writeBps = rate(p.raw.ioWrite, known ? now_.raw.ioWrite : zero, dt);
        }

        now_.raw = p.raw;
        ++now_.age;
        seen[pid] = std::move(now_);
        procs.push_back(std::move(p));
    }
    m_seen = std::move(seen);

    readGpu(procs, first ? 0 : dt);
    readPss(procs, now);

    frame.apps = groupProcesses(std::move(procs), m_index, m_options.group);

    std::set<std::string> busy, left;
    const auto lasting = [&](std::map<std::string, double> &since, std::set<std::string> &current, const std::string &key) {
        current.insert(key);
        return now - since.emplace(key, now).first->second;
    };
    std::map<std::string, double> engines;
    int gpuKnown = 0, gpuMissing = 0;
    Sum disk;
    for (App &app : frame.apps) {
        if (app.cpu.get().value_or(0) >= kAppBusy)
            app.busySeconds = lasting(m_busySince, busy, app.key);
        // Helpers live a moment longer than their app when it closes. Only
        // the ones that stay are worth mentioning.
        if (!app.leftovers.empty() && lasting(m_leftoverSince, left, app.key) < m_options.leftoverAfter) {
            app.leftovers.clear();
            app.leftoverMem = 0;
        }
        for (const Proc &p : app.procs) {
            for (const auto &[engine, percent] : p.engines)
                engines[engine] += percent;
            p.gpu ? ++gpuKnown : ++gpuMissing;
        }
        disk.value += app.disk.value;
        disk.known += app.disk.known;
        disk.missing += app.disk.missing;
    }
    if (sys.cpu.value_or(0) >= kPcBusy)
        sys.busySeconds = lasting(m_busySince, busy, "\npc");
    std::erase_if(m_busySince, [&](const auto &e) { return !busy.contains(e.first); });
    std::erase_if(m_leftoverSince, [&](const auto &e) { return !left.contains(e.first); });

    sys.diskBps = disk.get();
    sys.diskPartial = disk.partial();
    if (raw.gpuBusy) {
        sys.gpu = std::min(100.0, *raw.gpuBusy);
    } else if (!engines.empty()) {
        double most = 0;
        for (const auto &[engine, percent] : engines)
            most = std::max(most, percent);
        sys.gpu = std::min(100.0, most);
        sys.gpuPartial = gpuMissing > 0;
    }

    m_lastSystem = raw;
    m_lastTime = now;
    return frame;
}

void Monitor::readGpu(std::vector<Proc> &procs, double dt)
{
    std::set<std::string> counted;
    for (Proc &p : procs) {
        if (p.raw.kernel)
            continue;
        Seen &s = m_seen[p.raw.id.pid];
        // Looking through every open file of every program is slow. Programs
        // that don't draw are only checked again now and then.
        const bool look = s.hadGpu || !s.gpuRead || s.age <= 3 || s.age % 8 == p.raw.id.pid % 8;
        if (look) {
            s.gpu = m_reader.readGpu(p.raw.id.pid);
            s.gpuRead = true;
        }
        if (!s.gpu.readable)
            continue;
        s.hadGpu = !s.gpu.clients.empty();

        double best = 0;
        bool measured = s.gpu.clients.empty();
        uint64_t vram = 0;
        bool haveVram = false;
        for (const GpuClient &c : s.gpu.clients) {
            // A client shared by two programs is one client.
            const bool mine = counted.insert(c.id).second;
            if (!mine) {
                measured = true;
                continue;
            }
            if (c.vramBytes) {
                vram += *c.vramBytes;
                haveVram = true;
            }
            const std::string device = c.id.substr(0, c.id.find('#')) + "|";
            const auto before = s.busyNs.find(c.id);
            if (before != s.busyNs.end() && dt > 0) {
                measured = true;
                for (const auto &[engine, ns] : c.busyNs) {
                    const auto b = before->second.find(engine);
                    if (b != before->second.end() && ns >= b->second)
                        p.engines[device + engine] += 100.0 * static_cast<double>(ns - b->second) / (dt * 1e9);
                }
                for (const auto &[engine, cycles] : c.cycles) {
                    const auto total = c.totalCycles.find(engine);
                    const auto &oldCycles = s.cycles[c.id], &oldTotal = s.totalCycles[c.id];
                    const auto b = oldCycles.find(engine), t = oldTotal.find(engine);
                    if (total == c.totalCycles.end() || b == oldCycles.end() || t == oldTotal.end()
                        || total->second <= t->second || cycles < b->second)
                        continue;
                    p.engines[device + engine] += 100.0 * static_cast<double>(cycles - b->second)
                        / static_cast<double>(total->second - t->second);
                }
            }
            s.busyNs[c.id] = c.busyNs;
            s.cycles[c.id] = c.cycles;
            s.totalCycles[c.id] = c.totalCycles;
        }
        for (auto &[engine, percent] : p.engines) {
            percent = std::min(100.0, percent);
            best = std::max(best, percent);
        }
        // Part of it used a card that shares no numbers: 0 would be a guess.
        if (measured && !(s.gpu.opaque && best <= 0))
            p.gpu = best;
        if (haveVram)
            p.vram = vram;
    }
}

void Monitor::readPss(std::vector<Proc> &procs, double now)
{
    using Clock = std::chrono::steady_clock;
    std::vector<Proc *> due;
    for (Proc &p : procs) {
        if (p.raw.kernel) {
            // Kernel threads have no memory of their own. This 0 is real.
            p.mem = 0;
            p.memExact = true;
            continue;
        }
        if (now - m_seen[p.raw.id.pid].pssTime >= m_options.pssMaxAge)
            due.push_back(&p);
    }
    // Never read ones first, big ones before small ones.
    std::sort(due.begin(), due.end(), [&](const Proc *a, const Proc *b) {
        const Seen &x = m_seen[a->raw.id.pid], &y = m_seen[b->raw.id.pid];
        if (x.pssTime != y.pssTime)
            return x.pssTime < y.pssTime;
        return a->raw.rssBytes > b->raw.rssBytes;
    });
    const auto begin = Clock::now();
    for (const Proc *p : due) {
        if (std::chrono::duration<double, std::milli>(Clock::now() - begin).count() > m_options.pssBudgetMs)
            break;
        Seen &s = m_seen[p->raw.id.pid];
        s.pss = m_reader.readPss(p->raw.id.pid);
        s.rssAtPss = p->raw.rssBytes;
        s.pssTime = now;
    }
    for (Proc &p : procs) {
        if (p.raw.kernel)
            continue;
        const Seen &s = m_seen[p.raw.id.pid];
        if (s.pss) {
            // Between readings, growth is almost always the app's own memory.
            const double grown = static_cast<double>(p.raw.rssBytes) - static_cast<double>(s.rssAtPss);
            p.mem = static_cast<uint64_t>(std::max(0.0, static_cast<double>(*s.pss) + grown));
            p.memExact = true;
        } else {
            p.mem = p.raw.rssBytes;
        }
    }
}

} // namespace kizz
