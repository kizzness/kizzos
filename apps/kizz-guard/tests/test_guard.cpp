// The safety rules, on a pretend PC with its own clock. Every test ends with the same question: who was asked to quit?
#include "guard.h"

#include <QTest>
#include <utility>

using namespace Qt::StringLiterals;
using namespace kizz;
using namespace kizz::guard;

namespace {

constexpr unsigned kUid = 1000;
const std::string kKey = "app:com.discordapp.discord";
const std::string kUnit = "app-com.discordapp.Discord@1.service";
const std::string kRoot = "/user.slice/user-1000.slice/user@1000.service/";

std::string invocation(char c)
{
    return std::string(32, c);
}

class FakePc : public System
{
public:
    int64_t time = 1'000'000, wake = -1;
    Rules set;
    DesktopIndex apps;
    std::vector<Proc> procs;
    std::map<std::string, UnitFacts> units;
    std::map<int, Peek> open;
    std::optional<std::vector<std::string>> awake = std::vector<std::string>();
    Sounds sound{true, {}};
    bool unitsKnown = true, procsKnown = true, windowsKnown = true;
    std::function<void()> beforeConfirm; // something that happens while Guard is still checking

    std::vector<int> quit;
    std::vector<std::string> asks;
    int soundLooks = 0;

    int64_t now() override { return time; }
    void wakeIn(int64_t ms) override { wake = ms < 0 ? -1 : time + ms; }
    Rules rules() override { return set; }
    const DesktopIndex &index() override { return apps; }
    GroupOptions who() override { return {kUid, 1}; }
    std::optional<RawProc> process(int pid) override
    {
        for (const Proc &p : procs)
            if (p.raw.id.pid == pid)
                return p.raw;
        return std::nullopt;
    }
    std::optional<std::vector<Proc>> processes() override { return procsKnown ? std::optional(procs) : std::nullopt; }
    Peek peek(int pid) override { return open.contains(pid) ? open[pid] : Peek{true}; }
    std::optional<UnitFacts> unit(const std::string &name) override
    {
        if (!unitsKnown)
            return std::nullopt;
        return units.contains(name) ? units[name] : UnitFacts{name, {}, {}, false};
    }
    std::optional<std::vector<std::string>> keepingAwake() override { return awake; }
    void sounds(std::function<void(const Sounds &)> done) override
    {
        ++soundLooks;
        done(sound);
    }
    void confirmWindows(std::function<void(bool)> done) override
    {
        if (beforeConfirm)
            std::exchange(beforeConfirm, nullptr)();
        done(windowsKnown);
    }
    void showAsk(const std::string &ask, const QString &) override { asks.push_back(ask); }
    void dropAsk(const std::string &ask) override { std::erase(asks, ask); }
    bool askToQuit(const std::vector<ProcId> &ids) override
    {
        for (const ProcId &id : ids)
            quit.push_back(id.pid);
        return true;
    }

    void install(const std::string &id, const std::string &name, const std::string &exec, const std::string &categories = "Network;")
    {
        DesktopEntry e;
        e.id = id;
        e.name = name;
        e.exec = exec;
        e.keys = {{"Categories", categories}, {"Exec", exec}};
        apps.add(e);
    }
    Proc &run(int pid, const std::string &unit, const std::string &program, int ppid = 1, std::vector<std::string> args = {})
    {
        Proc p;
        p.raw.id = {pid, uint64_t(pid) * 10};
        p.raw.ppid = ppid;
        p.raw.comm = program.substr(0, 15);
        p.raw.exe = "/opt/" + program;
        p.raw.state = 'S';
        p.raw.uid = p.raw.euid = kUid;
        p.raw.args = {p.raw.exe};
        p.raw.args.insert(p.raw.args.end(), args.begin(), args.end());
        p.raw.cgroup = kRoot + "app.slice/" + unit;
        if (!units.contains(unit))
            units[unit] = {unit, invocation('a'), placeOf(p.raw.cgroup, kUid), true};
        procs.push_back(p);
        return procs.back();
    }
    void end(int pid)
    {
        std::erase_if(procs, [&](const Proc &p) { return p.raw.id.pid == pid; });
    }
};

struct Pc {
    FakePc sys;
    Guard guard{sys};
    std::vector<Window> windows;

    explicit Pc(Rule rule = Rule::Close)
    {
        sys.install("com.discordapp.Discord", "Discord", "discord");
        sys.run(100, kUnit, "discord");
        sys.run(101, kUnit, "discord", 100, {"--type=renderer"});
        if (rule != Rule::None)
            sys.set.apps[kKey] = rule;
    }
    static Window window(int pid = 100, const std::string &desktop = "com.discordapp.Discord") { return {pid, desktop, "discord", true, false}; }

    void open(const Window &w = window())
    {
        windows.push_back(w);
        guard.windows({true, windows, std::nullopt});
    }
    void close()
    {
        const Window w = windows.back();
        windows.pop_back();
        guard.windows({true, windows, w});
    }
    void pass(int64_t seconds)
    {
        const int64_t until = sys.time + seconds * 1000;
        while (sys.wake >= 0 && sys.wake <= until) {
            sys.time = std::max(sys.time, sys.wake);
            sys.wake = -1;
            guard.tick();
        }
        sys.time = until;
    }
    // The normal way: a window that was open for a while is closed
    void useAndClose()
    {
        open();
        pass(600);
        close();
    }
    QJsonObject app(const std::string &key = kKey)
    {
        const QJsonArray all = guard.status().value("apps"_L1).toArray();
        for (const QJsonValue v : all)
            if (v["key"_L1].toString().toStdString() == key)
                return v.toObject();
        return {};
    }
    QString code() { return app().value("code"_L1).toString(); }
};

using Pids = std::vector<int>;

} // namespace

class TestGuard : public QObject
{
    Q_OBJECT

private Q_SLOTS:
    // ---- What it is for

    void closesOnlyTheMainProgramAfterTheWait()
    {
        Pc pc;
        pc.useAndClose();
        QCOMPARE(pc.app()["state"_L1].toString(), u"waiting"_s);
        pc.pass(59);
        QCOMPARE(pc.sys.quit, Pids{});
        pc.pass(2);
        QCOMPARE(pc.sys.quit, Pids{100}); // not its tabs: that would look like a crash
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{100}); // asked once, never forced
        QCOMPARE(pc.code(), u"still-running"_s);
    }
    void closesEveryCopyThatHadAWindow()
    {
        Pc pc;
        pc.sys.run(200, "app-com.discordapp.Discord@2.service", "discord");
        pc.sys.run(300, "app-com.discordapp.Discord@3.service", "discord"); // never seen with a window
        pc.open();
        pc.open(Pc::window(200));
        pc.pass(600);
        pc.close();
        pc.pass(600);
        QCOMPARE(pc.sys.quit, Pids{}); // the other window is still open
        pc.close();
        pc.pass(61);
        QCOMPARE(pc.sys.quit, (Pids{100, 200}));
    }

    // ---- Nothing without the user

    void onlyReportsWithoutARule()
    {
        Pc pc(Rule::None);
        pc.useAndClose();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QVERIFY(pc.sys.asks.empty());
        QCOMPARE(pc.sys.soundLooks, 0); // and does no work
        QCOMPARE(pc.sys.wake, int64_t(-1));
        QCOMPARE(pc.code(), u"no-rule"_s);
    }
    void aRuleSetTooLateCountsNextTime()
    {
        Pc pc(Rule::None);
        pc.useAndClose();
        pc.sys.set.apps[kKey] = Rule::Close;
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{}); // choosing a rule never closes something that is already running
        QCOMPARE(pc.code(), u"next-time"_s);
        pc.useAndClose();
        pc.pass(61);
        QCOMPARE(pc.sys.quit, Pids{100});
    }
    void allowMeansAllow()
    {
        Pc pc(Rule::Allow);
        pc.useAndClose();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.code(), u"allowed"_s);
    }
    void askNeedsAYes()
    {
        Pc pc(Rule::Ask);
        pc.useAndClose();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.sys.asks.size(), size_t(1));
        const std::string ask = pc.sys.asks[0];
        QCOMPARE(pc.app()["ask"_L1].toString().toStdString(), ask);
        QVERIFY(!pc.guard.answer("something else", true));
        QVERIFY(!pc.guard.answer("", true));
        QVERIFY(pc.guard.answer(ask, true));
        QCOMPARE(pc.sys.quit, Pids{100});
        QVERIFY(!pc.guard.answer(ask, true)); // counts once
        QCOMPARE(pc.sys.quit, Pids{100});
    }
    void askTakesANo()
    {
        Pc pc(Rule::Ask);
        pc.useAndClose();
        pc.pass(100);
        const std::string ask = pc.sys.asks.at(0);
        QVERIFY(pc.guard.answer(ask, false));
        QVERIFY(!pc.guard.answer(ask, true));
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.code(), u"kept"_s);
        QVERIFY(pc.sys.asks.empty());
    }
    void aYesIsCheckedAgain()
    {
        Pc pc(Rule::Ask);
        pc.useAndClose();
        pc.pass(100);
        pc.sys.sound.streams = {{false, true, -1, 100, "discord", "", {"Discord"}}};
        QVERIFY(pc.guard.answer(pc.sys.asks.at(0), true));
        QCOMPARE(pc.sys.quit, Pids{});
        // The old yes doesn't count later. It asks again
        pc.sys.sound.streams.clear();
        pc.pass(120);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.sys.asks.size(), size_t(1));
    }
    void aReopenedWindowTakesTheQuestionBack()
    {
        Pc pc(Rule::Ask);
        pc.useAndClose();
        pc.pass(100);
        const std::string ask = pc.sys.asks.at(0);
        pc.open();
        QVERIFY(pc.sys.asks.empty());
        QVERIFY(!pc.guard.answer(ask, true));
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void changedRulesCountRightAway()
    {
        Pc pc;
        pc.useAndClose();
        pc.sys.set.apps[kKey] = Rule::Allow;
        pc.pass(1000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void aBrokenRulesFileClosesNothing()
    {
        Pc pc;
        pc.useAndClose();
        pc.sys.set.ok = false; // even with the old rules still in there
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.code(), u"rules-broken"_s);
        pc.open();
        pc.pass(600);
        pc.close();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
    }

    // ---- The window came back, or the unit isn't the same any more

    void windowCameBackWhileWaiting()
    {
        Pc pc;
        pc.useAndClose();
        pc.pass(50);
        pc.open();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.app()["state"_L1].toString(), u"open"_s);
        pc.close();
        pc.pass(59);
        QCOMPARE(pc.sys.quit, Pids{}); // the wait starts over
        pc.pass(2);
        QCOMPARE(pc.sys.quit, Pids{100});
    }
    void windowCameBackWhileChecking()
    {
        Pc pc;
        pc.useAndClose();
        pc.sys.beforeConfirm = [&] { pc.open(); };
        pc.pass(1000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void aWindowThatOnlySharesTheNameCounts()
    {
        Pc pc;
        pc.useAndClose();
        pc.sys.run(500, "app-other@1.service", "other");
        pc.open(Pc::window(500)); // says it is Discord, but runs somewhere else
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void aDialogCounts()
    {
        Pc pc;
        pc.useAndClose();
        Window dialog = Pc::window();
        dialog.normal = false;
        pc.open(dialog);
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void unitWasRestarted()
    {
        for (const bool whileChecking : {false, true}) {
            Pc pc;
            pc.useAndClose();
            const auto restart = [&] { pc.sys.units[kUnit].invocation = invocation('b'); };
            if (whileChecking)
                pc.sys.beforeConfirm = restart;
            else
                restart();
            pc.pass(100'000);
            QCOMPARE(pc.sys.quit, Pids{});
        }
    }
    void unitMovedOrIsUnknown()
    {
        Pc pc;
        pc.useAndClose();
        pc.sys.unitsKnown = false;
        pc.pass(3000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.code(), u"unknown"_s);
    }
    void anotherProcessGotThePid()
    {
        Pc pc;
        pc.useAndClose();
        pc.sys.end(100);
        pc.sys.end(101);
        pc.sys.units.erase(kUnit);
        pc.sys.run(100, "app-other@1.service", "other");
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
    }

    // ---- Unsure means hands off

    void unsureMatches_data()
    {
        QTest::addColumn<QString>("cgroup");
        QTest::newRow("session part") << u"session.slice/app-com.discordapp.Discord@1.service"_s;
        QTest::newRow("background part") << u"background.slice/app-com.discordapp.Discord@1.service"_s;
        QTest::newRow("no slice") << u"app-com.discordapp.Discord@1.service"_s;
        QTest::newRow("plain service") << u"app.slice/discord.service"_s;
        QTest::newRow("unit in a unit") << u"app.slice/app-konsole@1.service/app-com.discordapp.Discord@1.service"_s;
        QTest::newRow("odd characters") << u"app.slice/app-com.discordapp.Discord@$(reboot).service"_s;
        QTest::newRow("two signs") << u"app.slice/app-com.discordapp.Discord@1@2.service"_s;
    }
    void unsureMatches()
    {
        QFETCH(QString, cgroup);
        Pc pc;
        const std::string path = kRoot + cgroup.toStdString();
        for (Proc &p : pc.sys.procs)
            p.raw.cgroup = path;
        const std::string name = path.substr(path.rfind('/') + 1);
        pc.sys.units = {{name, {name, invocation('a'), placeOf(path, kUid), true}}};
        pc.useAndClose();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void anotherUsersUnit()
    {
        Pc pc;
        for (Proc &p : pc.sys.procs)
            p.raw.cgroup = "/user.slice/user-1001.slice/user@1001.service/app.slice/" + kUnit;
        pc.useAndClose();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void systemdSaysItIsElsewhere()
    {
        Pc pc;
        pc.sys.units[kUnit].place.slice = "session.slice";
        pc.useAndClose();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void anotherAppsWindowCameFromTheSameUnit()
    {
        Pc pc;
        pc.sys.run(102, kUnit, "viewer", 100);
        pc.open();
        pc.open({102, "org.example.Viewer", "viewer", true, false});
        pc.pass(600);
        pc.close();
        pc.close();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.code(), u"mixed"_s);
    }
    void anotherInstalledAppRunsInside()
    {
        Pc pc;
        pc.sys.install("org.example.Player", "Player", "player");
        pc.sys.run(102, kUnit, "player", 100);
        pc.useAndClose();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.code(), u"mixed"_s);
    }
    void aSystemPartRunsInside()
    {
        Pc pc;
        pc.sys.run(102, kUnit, "plasmashell", 100);
        pc.useAndClose();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void aWindowNobodyKnows()
    {
        Pc pc;
        pc.open({999, "", "", true, false}); // no such process
        pc.useAndClose();
        pc.pass(3000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.code(), u"unclear"_s);
    }
    void neverHadAWindow()
    {
        Pc pc;
        pc.guard.windows({true, {}, std::nullopt}); // Guard started after the window was gone
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.code(), u"never-had-window"_s);
    }
    void unknownApp()
    {
        Pc pc;
        pc.sys.apps = DesktopIndex();
        pc.useAndClose();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void kwinStopsReporting()
    {
        for (const int how : {0, 1, 2}) {
            Pc pc;
            pc.useAndClose();
            if (how == 0)
                pc.guard.windowsLost();
            else if (how == 1)
                pc.guard.windows({}); // unreadable
            else
                pc.sys.windowsKnown = false;
            pc.pass(3000);
            QCOMPARE(pc.sys.quit, Pids{});
        }
    }
    void thingsThatCannotBeRead()
    {
        for (const int what : {0, 1, 2, 3}) {
            Pc pc;
            pc.useAndClose();
            if (what == 0)
                pc.sys.procsKnown = false;
            else if (what == 1)
                pc.sys.open[100] = Peek{false};
            else if (what == 2)
                pc.sys.awake = std::nullopt;
            else
                pc.sys.sound.ok = false;
            pc.pass(3000);
            QCOMPARE(pc.sys.quit, Pids{});
            pc.sys.procsKnown = true; // status needs them too
            QCOMPARE(pc.code(), u"unknown"_s);
        }
    }

    // ---- Protected, whatever the rule says

    void protectedApps_data()
    {
        QTest::addColumn<QString>("id");
        QTest::addColumn<QString>("program");
        QTest::addColumn<QString>("categories");
        QTest::addColumn<QString>("code");
        const auto row = [](const char *id, const char *program, const char *categories, const char *code) {
            QTest::newRow(id) << QString::fromLatin1(id) << QString::fromLatin1(program) << QString::fromLatin1(categories) << QString::fromLatin1(code);
        };
        row("org.vinegarhq.Vinegar", "vinegar", "", "studio");
        row("org.vinegarhq.Sober", "sober", "", "roblox");
        row("com.usebottles.bottles", "bottles", "", "studio");
        row("com.valvesoftware.Steam", "steam", "", "steam");
        row("net.lutris.Lutris", "lutris", "", "game");
        row("com.example.Shooter", "shooter", "ActionGame;Game;", "game");
        row("org.kde.konsole", "konsole", "", "terminal");
        row("com.example.Term", "term", "TerminalEmulator;", "terminal");
        row("org.kde.dolphin", "dolphin", "", "files");
        row("org.kde.kate", "kate", "", "work");
        row("com.example.Writer", "writer", "Office;", "work");
        row("com.obsproject.Studio", "obs", "", "recorder");
        row("com.dec05eba.gpu_screen_recorder", "gpu-screen-recorder-gtk", "", "recorder");
        row("com.protonvpn.www", "protonvpn-app", "Network;", "vpn");
        row("org.kde.plasmashell", "shell", "", "system");
        row("systemsettings", "settings", "", "system");
        row("org.kizzos.TaskManager", "tasks", "", "system");
    }
    void protectedApps()
    {
        QFETCH(QString, id);
        QFETCH(QString, program);
        QFETCH(QString, categories);
        QFETCH(QString, code);
        Pc pc;
        pc.sys.procs.clear();
        const std::string name = id.toStdString();
        std::string escaped = name;
        for (size_t at = 0; (at = escaped.find('-', at)) != std::string::npos;)
            escaped.replace(at, 1, "\\x2d");
        pc.sys.install(name, "Some App", program.toStdString(), categories.toStdString());
        pc.sys.run(400, "app-" + escaped + "@1.service", program.toStdString());
        const std::string key = "app:" + id.toLower().toStdString();
        pc.sys.set.apps[key] = Rule::Close;
        pc.open({400, name, name, true, false});
        pc.pass(600);
        pc.close();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(QString::fromStdString(protectedApp(key, pc.sys.apps.byId(name)).code), code);
        if (const QJsonObject app = pc.app(key); !app.isEmpty()) {
            QCOMPARE(app["protected"_L1].toBool(), true);
            QVERIFY(!app["protectedReason"_L1].toString().isEmpty());
        }
    }
    void protectedThingsInside_data()
    {
        QTest::addColumn<QString>("program");
        QTest::addColumn<QString>("argument");
        QTest::newRow("Wine") << u"wineserver"_s << QString();
        QTest::newRow("a Windows program") << u"RobloxStudioBeta.exe"_s << QString();
        QTest::newRow("Steam") << u"steam"_s << QString();
        QTest::newRow("a game's files") << u"run"_s << u"/home/me/.local/share/Steam/steamapps/common/Game/game"_s;
        QTest::newRow("a game started by Steam") << u"reaper"_s << u"SteamLaunch"_s;
        QTest::newRow("a recorder") << u"gpu-screen-recorder"_s << QString();
    }
    void protectedThingsInside()
    {
        QFETCH(QString, program);
        QFETCH(QString, argument);
        Pc pc;
        pc.sys.run(102, kUnit, program.toStdString(), 100, argument.isEmpty() ? std::vector<std::string>() : std::vector{argument.toStdString()});
        pc.useAndClose();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void busyWithSomething()
    {
        const auto test = [](Peek peek, const QString &code) {
            Pc pc;
            peek.seen = true;
            pc.sys.open[101] = peek; // a helper is enough
            pc.useAndClose();
            pc.pass(3000);
            QCOMPARE(pc.sys.quit, Pids{});
            QCOMPARE(pc.code(), code);
        };
        test({.terminal = true}, u"terminal"_s);
        test({.downloading = true}, u"downloading"_s);
        test({.recording = true}, u"recording"_s);
        test({.playing = true}, u"playing"_s);
    }
    void sound()
    {
        const auto left = [](const Stream &s) {
            Pc pc;
            pc.sys.run(600, "pipewire-pulse.service", "pipewire-pulse");
            pc.sys.run(700, "app-other@1.service", "other");
            pc.sys.sound.streams = {s};
            pc.useAndClose();
            pc.pass(3000);
            return pc.sys.quit.empty();
        };
        QVERIFY(left({false, true, 600, 101, "discord", "", {"x"}}));
        QVERIFY(left({true, true, 101, -1, "", "", {}}));
        QVERIFY(left({false, true, 600, 2, "", "com.discordapp.Discord", {}}));
        QVERIFY(left({false, true, 600, -1, "", "", {"Discord"}}));
        QVERIFY(left({false, true, 600, -1, "", "", {"WEBRTC VoiceEngine"}}));       // somebody's, but whose?
        QVERIFY(left({false, true, 600, 700, "something", "", {"playback"}}));        // the number doesn't fit the name
        QVERIFY(!left({false, true, 600, 700, "other", "", {"playback"}}));           // surely another app
        QVERIFY(!left({false, true, 600, 2, "", "com.spotify.Client", {"Spotify"}})); // checked by PipeWire
        QVERIFY(!left({false, false, 600, 101, "discord", "", {"Discord"}}));         // silent
    }
    void keepsThePcAwake()
    {
        Pc pc;
        pc.sys.awake = std::vector<std::string>{"Discord"};
        pc.useAndClose();
        pc.pass(200);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.code(), u"awake"_s);
        pc.sys.awake->clear();
        pc.pass(1000);
        QCOMPARE(pc.sys.quit, Pids{100}); // only as long as it's busy
    }
    void busyAppsAreNotCheckedOften()
    {
        Pc pc;
        pc.sys.awake = std::vector<std::string>{"Discord"};
        int looks = 0;
        pc.useAndClose();
        const int64_t until = pc.sys.time + 24 * 3600 * 1000;
        while (pc.sys.wake >= 0 && pc.sys.wake <= until) {
            pc.sys.time = pc.sys.wake;
            pc.guard.tick();
            ++looks;
        }
        QVERIFY2(looks > 90 && looks < 105, QByteArray::number(looks));
    }
    void unsavedChanges()
    {
        Pc pc;
        Window w = Pc::window();
        w.unsaved = true;
        pc.open(w);
        pc.pass(600);
        pc.close();
        pc.pass(100'000);
        QCOMPARE(pc.sys.quit, Pids{});
        QCOMPARE(pc.code(), u"work"_s);
    }

    // ---- Real apps are messy

    void aSplashWindowIsNotTheApp()
    {
        Pc pc;
        pc.open();
        pc.pass(5);
        pc.close(); // the updater is done, the real window takes a while
        pc.pass(200);
        QCOMPARE(pc.sys.quit, Pids{});
        pc.open();
        pc.pass(1000);
        QCOMPARE(pc.sys.quit, Pids{});
    }
    void movedToItsOwnUnitAfterTheWindowOpened()
    {
        Pc pc;
        pc.open();
        pc.pass(600);
        const std::string own = "app-com.discordapp.Discord-100.scope";
        pc.sys.units.erase(kUnit);
        for (Proc &p : pc.sys.procs)
            p.raw.cgroup = kRoot + "app.slice/" + own;
        pc.sys.units[own] = {own, invocation('c'), placeOf(kRoot + "app.slice/" + own, kUid), true};
        pc.close();
        pc.pass(61);
        QCOMPARE(pc.sys.quit, Pids{100});
    }
    void quitByItself()
    {
        Pc pc;
        pc.useAndClose();
        pc.sys.procs.clear();
        pc.sys.units.clear();
        pc.pass(1000);
        QCOMPARE(pc.sys.quit, Pids{});
        QVERIFY(pc.app().isEmpty());
        QCOMPARE(pc.sys.wake, int64_t(-1));
    }
    void statusIsForReading()
    {
        Pc pc(Rule::Ask);
        pc.sys.apps = DesktopIndex();
        pc.sys.install("com.discordapp.Discord", "Dis\u202ecord\n<b>", "discord");
        pc.useAndClose();
        const QJsonObject o = pc.app();
        QCOMPARE(o["name"_L1].toString(), u"Discord <b>"_s);
        QCOMPARE(o["rule"_L1].toString(), u"ask"_s);
        QCOMPARE(o["copies"_L1].toInt(), 1);
        QCOMPARE(o["processes"_L1].toInt(), 2);
        QCOMPARE(o["secondsLeft"_L1].toInt(), 60);
        QVERIFY(o["ask"_L1].isNull());
        QCOMPARE(pc.guard.status()["windowsKnown"_L1].toBool(), true);
    }
};

QTEST_GUILESS_MAIN(TestGuard)
#include "test_guard.moc"
