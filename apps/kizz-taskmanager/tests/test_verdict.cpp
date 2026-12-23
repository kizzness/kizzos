// Every rule is tested from a fake PC, through the real collector.
#include "check.h"

#include "history.h"
#include "monitor.h"
#include "text.h"
#include "verdict.h"

#include <array>
#include <clocale>

using namespace kizz;
using namespace test;

namespace {

const std::string kApps = "/user.slice/user-1000.slice/user@1000.service/app.slice/";

struct FakePc {
    FakeRoot root;
    Monitor monitor;
    uint64_t busy = 0, idle = 0;
    double now = 0;

    FakePc()
        : monitor(ProcReader(root.proc(), root.sys()), names(), options())
    {
    }
    static DesktopIndex names()
    {
        DesktopIndex i;
        for (const char *n : {"Brave", "Editor", "Chat", "Encoder"}) {
            DesktopEntry e;
            e.id = lower(n);
            e.name = n;
            e.exec = lower(n);
            i.add(e);
        }
        return i;
    }
    static MonitorOptions options()
    {
        MonitorOptions o;
        o.group = {1000, 999999};
        o.pssBudgetMs = 10000;
        o.pssMaxAge = 0;
        return o;
    }
    static FakeProc app(int pid, const std::string &name, uint64_t mb, uint64_t ticks = 0, std::vector<std::string> extra = {})
    {
        FakeProc p;
        p.pid = pid;
        p.comm = name;
        p.args = {"/usr/bin/" + name};
        p.args.insert(p.args.end(), extra.begin(), extra.end());
        p.cgroup = kApps + "app-" + name + "-" + std::to_string(pid / 100) + ".scope";
        p.rss = mb * MB;
        p.pss = mb * MB;
        p.ticks = ticks;
        return p;
    }
    // 2 seconds pass; the PC as a whole is this busy.
    Frame step(int percent)
    {
        busy += static_cast<uint64_t>(percent) * 10;
        idle += static_cast<uint64_t>(100 - percent) * 10;
        root.system(busy, idle);
        now += 2;
        return monitor.sample(now);
    }
};

void expectClean(const Verdict &v)
{
    CHECK(!v.headline.empty());
    CHECK(!v.reason.empty());
    for (const char *jargon : {"PSS", "RSS", "cgroup", "swap", "zram", "SIG", "daemon", "process ", "kernel", "  "}) {
        if (contains(v.headline + " " + v.reason, jargon))
            report(__FILE__, __LINE__, "jargon \"" + std::string(jargon) + "\" in: " + v.headline + " / " + v.reason);
    }
}

} // namespace

TEST("fine: quiet PC")
{
    FakePc pc;
    pc.root.add(FakePc::app(100, "editor", 500));
    pc.step(5);
    const Verdict v = judge(pc.step(5));
    EQUAL(v.rule, "fine");
    CHECK(v.severity == Severity::Good);
    EQUAL(v.headline, "Your PC is running well");
    EQUAL(v.reason, "7.8 GB of memory is free. The biggest app is Editor with 500 MB.");
    CHECK(v.fix.kind == FixKind::None);
    expectClean(v);
}

TEST("unreadable: says so instead of saying everything is fine")
{
    FakePc pc;
    std::filesystem::remove(pc.root.proc() / "meminfo");
    const Verdict v = judge(pc.step(5));
    EQUAL(v.rule, "unreadable");
    CHECK(v.severity == Severity::Unknown);
    CHECK(v.fix.kind == FixKind::None);
}

TEST("memory-low: one app to blame, drive used as memory")
{
    FakePc pc;
    pc.root.memory(16000, 900, 8000, 5000);
    write(pc.root.proc() / "swaps", "Filename Type Size Used Priority\n/swapfile file 8 3 -2\n");
    pc.root.add(FakePc::app(100, "brave", 7000));
    pc.root.add(FakePc::app(200, "editor", 1000));
    const Verdict v = judge(pc.step(10));
    EQUAL(v.rule, "memory-low");
    CHECK(v.severity == Severity::Problem);
    EQUAL(v.headline, "Memory is nearly full, mostly because of Brave");
    CHECK(contains(v.reason, "6.8 GB of your 15.6 GB"));
    CHECK(contains(v.reason, "using the drive as extra memory"));
    CHECK(v.fix.kind == FixKind::CloseApp);
    EQUAL(v.fix.app, "app:brave");
    expectClean(v);
}

TEST("memory-low: compressed memory is not called the drive")
{
    FakePc pc;
    pc.root.memory(16000, 2500, 8000, 5000); // 16% free, a lot moved out
    write(pc.root.proc() / "swaps", "Filename Type Size Used Priority\n/dev/zram0 partition 8 3 100\n");
    pc.root.add(FakePc::app(100, "brave", 7000));
    const Verdict v = judge(pc.step(10));
    EQUAL(v.rule, "memory-low");
    EQUAL(v.headline, "Memory is getting tight, mostly because of Brave");
    CHECK(contains(v.reason, "squeezing memory"));
    CHECK(!contains(v.reason, "drive"));
    expectClean(v);
}

TEST("memory-low: the same memory without pressure is not a problem")
{
    FakePc pc;
    pc.root.memory(16000, 2500, 8000, 8000);
    pc.root.add(FakePc::app(100, "brave", 5000));
    EQUAL(judge(pc.step(10)).rule, "fine");
}

TEST("memory-low: nobody is blamed when no app stands out")
{
    FakePc pc;
    pc.root.memory(16000, 900);
    for (int i = 0; i < 4; ++i)
        pc.root.add(FakePc::app(100 * (i + 1), std::array{"brave", "editor", "chat", "encoder"}[static_cast<size_t>(i)], 1500));
    const Verdict v = judge(pc.step(10));
    EQUAL(v.headline, "Memory is nearly full");
    CHECK(contains(v.reason, "No single app is to blame"));
    CHECK(v.fix.kind == FixKind::None);
    expectClean(v);
}

TEST("memory-low: leftovers are offered before closing something in use")
{
    FakePc pc;
    pc.root.memory(16000, 900);
    pc.root.add(FakePc::app(100, "brave", 7000));
    pc.root.add(FakePc::app(200, "chat", 400, 0, {"--type=renderer"}));
    Verdict v;
    for (int i = 0; i < 7; ++i)
        v = judge(pc.step(10));
    EQUAL(v.rule, "memory-low");
    CHECK(v.fix.kind == FixKind::CloseLeftovers);
    EQUAL(v.fix.app, "app:chat");
    CHECK(contains(v.reason, "probably"));
    expectClean(v);
}

TEST("drive-busy: the app is named only when it can be seen")
{
    FakePc pc;
    const auto work = [&](uint64_t mb, const char *pressure) {
        FakeProc p = FakePc::app(100, "encoder", 300);
        p.io = {{0, mb * MB}};
        pc.root.add(p);
        write(pc.root.proc() / "pressure" / "io", "some avg10=" + std::string(pressure) + " avg60=0.00 avg300=0.00 total=1\nfull avg10=0.00 avg60=0.00 avg300=0.00 total=1\n");
        return judge(pc.step(5));
    };
    work(0, "0.00");
    EQUAL(work(200, "30.00").rule, "fine");
    Verdict v = work(400, "80.00");
    EQUAL(v.rule, "drive-busy");
    CHECK(v.severity == Severity::Notice);
    EQUAL(v.headline, "Encoder is keeping the drive busy");
    CHECK(contains(v.reason, "100 MB"));
    CHECK(v.fix.kind == FixKind::None);
    expectClean(v);
    v = work(400, "80.00"); // it stopped, but something else goes on
    EQUAL(v.headline, "The drive is very busy");
    CHECK(contains(v.reason, "can't see which"));
    expectClean(v);
}

TEST("drive-full: from the free space, not a guess")
{
    Frame f;
    f.sys.memTotal = 8000 * MB;
    f.sys.memAvailable = 5000 * MB;
    EQUAL(judge(f).rule, "fine"); // not read
    f.sys.driveTotal = 119000 * MB;
    f.sys.driveFree = 4000 * MB;
    EQUAL(judge(f).rule, "fine");
    f.sys.driveFree = 2000 * MB;
    const Verdict v = judge(f);
    EQUAL(v.rule, "drive-full");
    CHECK(v.severity == Severity::Problem);
    EQUAL(v.headline, "Your drive is almost full");
    CHECK(contains(v.reason, "2.0 GB"));
    expectClean(v);
    f.sys.driveTotal = 20000 * MB; // a small drive: 5%, not 3 GB
    EQUAL(judge(f).rule, "fine");
}

TEST("cpu-app: only after it lasts, and a short burst resets it")
{
    FakePc pc;
    uint64_t ticks = 0;
    const auto work = [&](int percent) {
        ticks += static_cast<uint64_t>(percent) * 10;
        pc.root.add(FakePc::app(100, "encoder", 300, ticks));
        return judge(pc.step(std::min(100, percent + 5)));
    };
    work(0);
    EQUAL(work(60).rule, "fine");
    EQUAL(work(60).rule, "fine");
    EQUAL(work(5).rule, "fine");
    Verdict v;
    for (int i = 0; i < 5; ++i)
        EQUAL(work(60).rule, "fine");
    v = work(60); // 10 seconds
    EQUAL(v.rule, "cpu-app");
    EQUAL(v.headline, "Encoder is keeping the processor busy");
    CHECK(contains(v.reason, "60%"));
    CHECK(v.fix.kind == FixKind::LowerPriority);
    EQUAL(v.fix.app, "app:encoder");
    expectClean(v);
}

TEST("cpu-game: a busy game is normal")
{
    FakePc pc;
    Verdict v;
    pc.root.add(FakePc::app(100, "steam", 300));
    for (uint64_t i = 0; i < 8; ++i) {
        FakeProc reaper = FakePc::app(101, "steam", 5);
        reaper.ppid = 100;
        reaper.args = {"reaper", "SteamLaunch", "AppId=5", "--", "/x/steamapps/common/Space Game/space"};
        pc.root.add(reaper);
        FakeProc game = FakePc::app(102, "steam", 3000, i * 700);
        game.ppid = 101;
        game.args = {"/x/steamapps/common/Space Game/space"};
        pc.root.add(game);
        v = judge(pc.step(80));
    }
    EQUAL(v.rule, "cpu-game");
    CHECK(v.severity == Severity::Good);
    EQUAL(v.headline, "Space Game is using most of your PC's power");
    CHECK(v.fix.kind == FixKind::None);
    expectClean(v);
}

TEST("cpu-many: busy, but no single app is to blame")
{
    FakePc pc;
    Verdict v;
    for (uint64_t i = 0; i < 8; ++i) {
        int pid = 100;
        for (const char *n : {"brave", "editor", "chat", "encoder"}) {
            pc.root.add(FakePc::app(pid, n, 100, i * 230));
            pid += 100;
        }
        v = judge(pc.step(95));
    }
    EQUAL(v.rule, "cpu-many");
    EQUAL(v.headline, "The processor is working hard");
    CHECK(contains(v.reason, "No single app"));
    CHECK(v.fix.kind == FixKind::None);
    expectClean(v);
}

TEST("leftovers: named, counted, and worded as probable")
{
    FakePc pc;
    for (int pid : {201, 202, 203})
        pc.root.add(FakePc::app(pid, "chat", 160, 0, {"--type=renderer"}));
    EQUAL(judge(pc.step(5)).rule, "fine");
    Verdict v;
    Frame f;
    for (int i = 0; i < 6; ++i)
        v = judge(f = pc.step(5));
    EQUAL(v.rule, "leftovers");
    EQUAL(v.headline, "Chat probably didn't close completely");
    EQUAL(v.reason, "3 parts are still running, using 480 MB of memory. The main program is gone.");
    CHECK(v.fix.kind == FixKind::CloseLeftovers);
    EQUAL(v.fix.label, "Close 3 leftovers");
    expectClean(v);

    // Background Guard sees the same thing and only watches.
    const auto notes = guardNotes(f);
    EQUAL(notes.size(), 1u);
    EQUAL(notes[0].name, "Chat");
    EQUAL(notes[0].would, "Would close them");
}

TEST("memory-hog: a big app with room to spare is a note, not a problem")
{
    FakePc pc;
    pc.root.add(FakePc::app(100, "brave", 6800));
    const Verdict v = judge(pc.step(5));
    EQUAL(v.rule, "memory-hog");
    CHECK(v.severity == Severity::Notice);
    CHECK(v.fix.kind == FixKind::None);
    expectClean(v);
}

TEST("System is never blamed and never fixed")
{
    FakePc pc;
    pc.root.memory(16000, 500);
    FakeProc p = FakePc::app(100, "plasmashell", 14000);
    pc.root.add(p);
    const Verdict v = judge(pc.step(5));
    EQUAL(v.headline, "Memory is nearly full");
    CHECK(v.fix.kind == FixKind::None);
    CHECK(!contains(v.reason, "System"));
}

TEST("guard: heavy apps that start with the PC")
{
    FakePc pc;
    FakeProc p = FakePc::app(100, "chat", 700);
    p.cgroup = kApps + "app-chat@autostart.service";
    pc.root.add(p);
    const auto notes = guardNotes(pc.step(5));
    EQUAL(notes.size(), 1u);
    EQUAL(notes[0].would, "Would ask you once");
}

TEST("times follow the region")
{
    // The test runs without a region, and that means 24 hours
    CHECK(!twelveHours());
    if (std::setlocale(LC_TIME, "en_US.UTF-8")) // only where it is installed
        CHECK(twelveHours());
    std::setlocale(LC_TIME, "C");
}

TEST("explanations: honest about what is not known")
{
    FakePc pc;
    pc.root.add(FakePc::app(100, "brave", 500));
    pc.root.add(FakePc::app(101, "brave", 100, 0, {"--type=renderer"}));
    FakeProc shell = FakePc::app(300, "plasmashell", 200);
    pc.root.add(shell);
    pc.step(5);
    const Frame f = pc.step(5);
    const App *b = f.find("app:brave"), *s = f.find("system");
    REQUIRE(b && s);
    CHECK(canAct(*b));
    CHECK(!canAct(*s));
    CHECK(contains(explain(*b, f.sys).doing, "1 tab or page loaded"));
    CHECK(contains(explain(*b, f.sys).why, "It was opened on "));
    CHECK(contains(explain(*s, f.sys).lose, "can't be closed"));
    // The fake PC hides disk use, so the app shows a dash rather than 0.
    CHECK(!b->disk.get());
}

TEST("history: one entry per minute, one hour, gaps stay gaps")
{
    FakePc pc;
    pc.root.add(FakePc::app(100, "brave", 5000));
    History h;
    const int64_t start = 1'700'000'040; // the start of a minute
    pc.step(10);
    h.add(pc.step(20), start);
    h.add(pc.step(40), start + 2);
    pc.root.memory(16000, 800);
    h.add(pc.step(10), start + 120);
    auto m = h.minutes(start + 120);
    EQUAL(m.size(), 60u);
    CHECK(m[57].seen);
    CHECK(!m[58].seen);
    CHECK(m[59].seen);
    NEAR(m[57].cpuPercent, 30.0);
    NEAR(m[57].memPercent, 50.0);
    EQUAL(m[59].memApp, "Brave");
    CHECK(History::wasSlow(m[59]));
    CHECK(!History::wasSlow(m[57]));
    CHECK(contains(History::describe(m[58]), "wasn't open"));
    m = h.minutes(start + 3600);
    CHECK(!m[0].seen || m[0].minute == start / 60 + 1);
    h.add(pc.step(10), start + 7200);
    int seen = 0;
    for (const auto &x : h.minutes(start + 7200))
        seen += x.seen;
    EQUAL(seen, 1);
}

TEST_MAIN
