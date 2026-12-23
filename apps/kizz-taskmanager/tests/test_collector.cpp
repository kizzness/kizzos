#include "check.h"

#include "monitor.h"
#include "text.h"

using namespace kizz;
using namespace test;

namespace {

MonitorOptions options()
{
    MonitorOptions o;
    o.group.uid = 1000;
    o.group.selfPid = 1;
    o.pssBudgetMs = 10000;
    return o;
}

Monitor monitor(const FakeRoot &root, MonitorOptions o = options())
{
    return Monitor(ProcReader(root.proc(), root.sys()), DesktopIndex(), o);
}

const Proc *findProc(const Frame &f, int pid)
{
    for (const App &a : f.apps)
        for (const Proc &p : a.procs)
            if (p.raw.id.pid == pid)
                return &p;
    return nullptr;
}

} // namespace

TEST("stat: names with spaces and brackets")
{
    FakeRoot root;
    root.add({.pid = 42, .ppid = 7, .comm = "a) R (b", .start = 777, .ticks = 55, .nice = 5});
    const auto p = ProcReader(root.proc(), root.sys()).read(42);
    REQUIRE(p);
    EQUAL(p->comm, "a) R (b");
    EQUAL(p->ppid, 7);
    EQUAL(p->state, 'S');
    EQUAL(p->id.start, 777u);
    EQUAL(p->cpuTicks, 55u);
    EQUAL(p->nice, 5);
    EQUAL(*p->uid, 1000u);
}

TEST("command line: Chromium helpers use spaces instead of separators")
{
    FakeRoot root;
    root.add({.pid = 42,
              .args = {"/opt/brave/brave", "--type=renderer", "--lang=en"},
              .joinArgsWithSpaces = true});
    const auto p = ProcReader(root.proc(), root.sys()).read(42);
    REQUIRE(p);
    EQUAL(p->args.size(), 3u);
    EQUAL(p->args[1], "--type=renderer");
}

TEST("cpu: share of the whole PC, unknown on the first look")
{
    FakeRoot root;
    root.system(1000, 1000);
    root.add({.pid = 42, .ticks = 100});
    Monitor m = monitor(root);
    Frame f = m.sample(0);
    CHECK(!f.sys.cpu);
    REQUIRE(findProc(f, 42));
    CHECK(!findProc(f, 42)->cpu);

    root.system(1300, 1700); // 1000 ticks passed, 300 busy
    root.add({.pid = 42, .ticks = 350});
    root.add({.pid = 43, .ticks = 50}); // started in between
    f = m.sample(2);
    NEAR(f.sys.cpu, 30.0);
    NEAR(findProc(f, 42)->cpu, 25.0);
    NEAR(findProc(f, 43)->cpu, 5.0);
}

TEST("cpu: a reused pid does not inherit the old program's numbers")
{
    FakeRoot root;
    root.system(0, 1000);
    root.add({.pid = 42, .start = 10, .ticks = 900});
    Monitor m = monitor(root);
    m.sample(0);
    root.system(100, 1900);
    root.add({.pid = 42, .start = 5000, .ticks = 100});
    NEAR(findProc(m.sample(2), 42)->cpu, 10.0);
}

TEST("memory: fair share when readable, otherwise the plain number and marked as such")
{
    FakeRoot root;
    root.add({.pid = 42, .rss = 300 * MB, .pss = 120 * MB});
    root.add({.pid = 43, .rss = 300 * MB});
    Monitor m = monitor(root);
    const Frame f = m.sample(0);
    EQUAL(*findProc(f, 42)->mem, 120 * MB);
    CHECK(findProc(f, 42)->memExact);
    EQUAL(*findProc(f, 43)->mem, 300 * MB);
    CHECK(!findProc(f, 43)->memExact);
}

TEST("memory: growth between fair readings is added")
{
    FakeRoot root;
    root.add({.pid = 42, .rss = 300 * MB, .pss = 120 * MB});
    Monitor m = monitor(root);
    m.sample(0);
    root.add({.pid = 42, .rss = 350 * MB, .pss = 900 * MB}); // must not be read again yet
    EQUAL(*findProc(m.sample(2), 42)->mem, 170 * MB);
    EQUAL(*findProc(m.sample(30), 42)->mem, 900 * MB);
}

TEST("memory: with no time to spare, plain numbers are used")
{
    FakeRoot root;
    root.add({.pid = 42, .rss = 300 * MB, .pss = 120 * MB});
    MonitorOptions o = options();
    o.pssBudgetMs = -1;
    Monitor m = monitor(root, o);
    EQUAL(*findProc(m.sample(0), 42)->mem, 300 * MB);
}

TEST("disk: rates, and unknown when the kernel says no")
{
    FakeRoot root;
    root.add({.pid = 42, .io = {{0, 1000}}});
    root.add({.pid = 43});
    Monitor m = monitor(root);
    CHECK(!findProc(m.sample(0), 42)->readBps);
    root.add({.pid = 42, .io = {{10 * MB, 1000 + 4 * MB}}});
    const Frame f = m.sample(2);
    NEAR(findProc(f, 42)->readBps, 5.0 * MB);
    NEAR(findProc(f, 42)->writeBps, 2.0 * MB);
    CHECK(!findProc(f, 43)->readBps);
    CHECK(!findProc(f, 43)->writeBps);
}

TEST("unknown numbers are shown as a dash, real zeros as zero")
{
    EQUAL(formatPercent(std::nullopt), kUnknown);
    EQUAL(formatBytes(std::nullopt), kUnknown);
    EQUAL(formatRate(std::nullopt), kUnknown);
    EQUAL(formatPercent(0), "0%");
    EQUAL(formatPercent(0.4), "<1%");
    EQUAL(formatBytes(5.1 * 1024 * MB), "5.1 GB");
    EQUAL(formatRate(0), "0 MB/s");

    Sum s;
    s.add(std::optional<double>());
    CHECK(!s.get());
    s.add(std::optional<double>(0)); // half hidden and the rest 0: still unknown
    CHECK(!s.get());
    s.add(std::optional<double>(5));
    NEAR(s.get(), 5.0);
    CHECK(s.partial());
}

TEST("system: memory that can't be read stays unknown")
{
    FakeRoot root;
    std::filesystem::remove(root.proc() / "meminfo");
    std::filesystem::remove(root.proc() / "stat");
    Monitor m = monitor(root);
    m.sample(0);
    const Frame f = m.sample(2);
    CHECK(!f.sys.memTotal);
    CHECK(!f.sys.cpu);
    CHECK(!f.sys.netRxBps);
    CHECK(!f.sys.gpu);
}

TEST("system: zram is recognised")
{
    FakeRoot root;
    const std::string head = "Filename\t\t\t\tType\t\tSize\t\tUsed\t\tPriority\n";
    const ProcReader r(root.proc(), root.sys());
    CHECK(!r.readSystem().swapIsZram);
    write(root.proc() / "swaps", head + "/dev/zram0 partition 8388604 0 100\n");
    EQUAL(*r.readSystem().swapIsZram, true);
    write(root.proc() / "swaps", head + "/dev/zram0 partition 8388604 0 100\n/swapfile file 100 0 -2\n");
    EQUAL(*r.readSystem().swapIsZram, false);
}

TEST("network: VPN and loopback traffic is not counted twice")
{
    FakeRoot root;
    const auto dev = [&](uint64_t wifi, uint64_t vpn) {
        const auto line = [](const std::string &n, uint64_t rx, uint64_t tx) {
            return "  " + n + ": " + std::to_string(rx) + " 1 0 0 0 0 0 0 " + std::to_string(tx) + " 1 0 0 0 0 0 0\n";
        };
        write(root.proc() / "net" / "dev", "Inter-|   Receive   |  Transmit\n face |bytes packets|bytes packets\n"
                                               + line("lo", 999, 999) + line("wlp2s0", wifi, wifi / 2) + line("proton0", vpn, vpn)
                                               + line("enp99s0", 0, 0));
    };
    std::filesystem::create_directories(root.sys() / "class/net/wlp2s0/device");
    dev(1000, 1000);
    Monitor m = monitor(root);
    CHECK(!m.sample(0).sys.netRxBps);
    dev(5000, 5000);
    const Frame f = m.sample(2);
    NEAR(f.sys.netRxBps, 2000.0);
    NEAR(f.sys.netTxBps, 1000.0);
}

TEST("gpu: one client seen through several files counts once")
{
    FakeRoot root;
    root.add({.pid = 42});
    root.add({.pid = 43});
    const auto info = [](uint64_t gfx, uint64_t video) {
        return "pos:\t0\nflags:\t02\ndrm-driver:\tamdgpu\ndrm-pdev:\t0000:03:00.0\ndrm-client-id:\t7\ndrm-engine-gfx:\t"
            + std::to_string(gfx) + " ns\ndrm-engine-capacity-gfx:\t1\ndrm-engine-dec:\t" + std::to_string(video)
            + " ns\ndrm-memory-vram:\t204800 KiB\n";
    };
    const auto all = [&](uint64_t gfx, uint64_t video) {
        root.drm(42, 5, info(gfx, video));
        root.drm(42, 6, info(gfx, video));
        root.drm(43, 9, info(gfx, video)); // handed to another program
    };
    all(0, 0);
    Monitor m = monitor(root);
    CHECK(!findProc(m.sample(0), 42)->gpu);
    all(800'000'000, 200'000'000); // in 2 s: 40% and 10%
    const Frame f = m.sample(2);
    NEAR(findProc(f, 42)->gpu, 40.0); // the busiest engine, not the sum
    EQUAL(*findProc(f, 42)->vram, 200 * MB);
    NEAR(findProc(f, 43)->gpu, 0.0);
    NEAR(f.sys.gpu, 40.0);
}

TEST("gpu: Intel xe reports cycles")
{
    FakeRoot root;
    root.add({.pid = 42});
    const auto info = [](int busy, int total) {
        return "drm-driver:\txe\ndrm-pdev:\t0000:00:02.0\ndrm-client-id:\t3\ndrm-cycles-rcs:\t" + std::to_string(busy)
            + "\ndrm-total-cycles-rcs:\t" + std::to_string(total) + "\n";
    };
    root.drm(42, 5, info(100, 1000));
    Monitor m = monitor(root);
    m.sample(0);
    root.drm(42, 5, info(350, 2000));
    NEAR(findProc(m.sample(2), 42)->gpu, 25.0);
}

TEST("gpu: hidden and unsupported cards are unknown, a program without graphics is 0")
{
    FakeRoot root;
    root.add({.pid = 42}); // no fd folder: not allowed to look
    root.add({.pid = 43});
    root.openFiles(43);
    root.add({.pid = 44});
    root.drm(44, 3, "pos:\t0\n", "/dev/nvidia0");
    root.add({.pid = 45});
    root.drm(45, 3, "pos:\t0\ndrm-driver:\tsimpledrm\ndrm-client-id:\t1\n", "/dev/dri/card0");
    Monitor m = monitor(root);
    m.sample(0);
    const Frame f = m.sample(2);
    CHECK(!findProc(f, 42)->gpu);
    NEAR(findProc(f, 43)->gpu, 0.0);
    CHECK(!findProc(f, 44)->gpu);
    CHECK(!findProc(f, 45)->gpu);
}

TEST("finished and vanished processes are left out")
{
    FakeRoot root;
    root.add({.pid = 42, .state = 'Z'});
    root.add({.pid = 43});
    Monitor m = monitor(root);
    CHECK(!findProc(m.sample(0), 42));
    root.remove(43);
    CHECK(!findProc(m.sample(2), 43));
}

TEST("kernel workers have no memory, and that zero is real")
{
    FakeRoot root;
    root.add({.pid = 2, .ppid = 0, .comm = "kthreadd", .uid = 0, .rss = 0, .kernel = true});
    const Frame f = monitor(root).sample(0);
    EQUAL(*findProc(f, 2)->mem, 0u);
}

TEST_MAIN
