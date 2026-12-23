// Runs the collector on this machine's own /proc and checks that the result
// makes sense. Prints what it saw, so a log shows what was really measured.
#include "check.h"

#include "monitor.h"
#include "text.h"
#include "verdict.h"

#include <chrono>
#include <thread>

using namespace kizz;
using namespace test;

TEST("the real /proc")
{
    MonitorOptions o;
    o.group = {getuid(), getpid()};
    DesktopIndex index;
    index.load(DesktopIndex::systemDirs());
    Monitor m(ProcReader(), index, o);

    const auto clock = [] { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); };
    m.sample(clock());
    // Something measurable: keep the processor busy for a moment.
    const double until = clock() + 1.0;
    volatile unsigned spin = 0;
    while (clock() < until)
        spin = spin + 1;
    const double before = clock();
    const Frame f = m.sample(clock());
    const double took = (clock() - before) * 1000;

    std::cout << "    apps installed: " << index.size() << ", one refresh took " << took << " ms\n"
              << "    cpu " << formatPercent(f.sys.cpu) << ", memory free " << formatBytes(f.sys.memAvailable) << " of "
              << formatBytes(f.sys.memTotal) << ", gpu " << formatPercent(f.sys.gpu) << ", net " << formatRate(f.sys.netRxBps)
              << ", disk " << formatRate(f.sys.diskBps) << "\n";
    for (const App &a : f.apps) {
        std::cout << "    " << a.name << ": cpu " << formatPercent(a.cpu.get()) << ", memory " << formatBytes(a.mem.get()) << ", gpu "
                  << formatPercent(a.gpu.get()) << ", disk " << formatRate(a.disk.get()) << "\n";
        for (const Proc &p : a.procs)
            std::cout << "      " << p.raw.id.pid << " " << p.label << " " << formatBytes(p.mem) << (p.memExact ? "" : " (plain)") << "\n";
    }
    const Verdict v = judge(f);
    std::cout << "    \"" << v.headline << "\" " << v.reason << "\n";

    REQUIRE(f.sys.memTotal && f.sys.memAvailable && f.sys.cpu && f.sys.bootTime);
    CHECK(*f.sys.memTotal > *f.sys.memAvailable);
    CHECK(*f.sys.cpu > 0 && *f.sys.cpu <= 100);
    const App *self = f.find("self");
    REQUIRE(self);
    EQUAL(self->procs.size(), 1u);
    CHECK(self->cpu.get().value_or(0) > 1);
    CHECK(self->mem.get().value_or(0) > MB && self->mem.get().value_or(0) < 200.0 * MB);
    CHECK(self->memExact);
    CHECK(self->procs[0].readBps.has_value());
    CHECK(self->procs[0].gpu.has_value()); // no graphics files open: a real 0
    CHECK(v.severity != Severity::Unknown);
}

TEST_MAIN
