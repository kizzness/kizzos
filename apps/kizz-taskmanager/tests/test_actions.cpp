// The guard that decides what may be touched, first against a fake PC and
// then against real processes started by this test.
#include "check.h"

#include "actions.h"
#include "protect.h"

#include <algorithm>
#include <chrono>
#include <csignal>
#include <thread>

#include <sys/resource.h>
#include <sys/wait.h>

using namespace kizz;
using namespace test;

namespace {

struct FakePort : SignalPort {
    std::vector<std::pair<int, int>> sent; // pid, signal
    std::vector<int> lowered;
    int opened = 0, closed = 0;
    std::function<void()> onOpen;
    int open(int pid) override
    {
        ++opened;
        if (onOpen)
            onOpen();
        return pid;
    }
    bool send(int handle, int signal) override
    {
        sent.emplace_back(handle, signal);
        return true;
    }
    void close(int) override { ++closed; }
    bool lowerPriority(int thread, int) override
    {
        lowered.push_back(thread);
        return true;
    }
};

constexpr int kSelf = 500;

struct Rig {
    FakeRoot root;
    ProcReader reader{root.proc(), root.sys()};
    FakePort port;
    Actions actions{reader, port, 1000, kSelf};

    Rig()
    {
        root.add({.pid = 1, .ppid = 0, .comm = "systemd", .uid = 0, .start = 1});
        root.add({.pid = 400, .comm = "konsole", .args = {"konsole"}, .start = 40});
        root.add({.pid = 401, .ppid = 400, .comm = "bash", .args = {"-bash"}, .start = 41});
        root.add({.pid = kSelf, .ppid = 401, .comm = "anything", .args = {"anything"}, .start = 50});
        root.add({.pid = 600, .comm = "editor", .args = {"/usr/bin/editor"}, .start = 60});
    }
    void expectRefused(ProcId id, Refusal why)
    {
        CHECK(actions.check(id) == why);
        for (auto f : {&Actions::terminate, &Actions::kill, &Actions::pause, &Actions::resume, &Actions::lowerPriority})
            EQUAL((actions.*f)({id}).done, 0);
        EQUAL(port.sent.size(), 0u);
        EQUAL(port.lowered.size(), 0u);
        EQUAL(port.opened, port.closed);
    }
};

struct Child {
    pid_t pid;
    Child()
    {
        pid = fork();
        if (pid == 0) {
            for (;;)
                ::pause();
        }
    }
    ~Child()
    {
        if (pid > 0) {
            ::kill(pid, SIGKILL);
            ::waitpid(pid, nullptr, 0);
        }
    }
};

template <class F> bool within(F f)
{
    for (int i = 0; i < 100; ++i) {
        if (f())
            return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    return false;
}

} // namespace

TEST("an ordinary app of the user is allowed")
{
    Rig r;
    CHECK(r.actions.check({600, 60}) == Refusal::None);
    EQUAL(r.actions.terminate({{600, 60}}).done, 1);
    // Ask to close, and wake it in case it was paused.
    EQUAL(r.port.sent.size(), 2u);
    CHECK(r.port.sent[0] == std::make_pair(600, SIGTERM));
    CHECK(r.port.sent[1] == std::make_pair(600, SIGCONT));
    EQUAL(r.port.opened, r.port.closed);
}

TEST("a reused pid is never hit")
{
    Rig r;
    r.expectRefused({600, 59}, Refusal::Reused);
}

TEST("a pid reused at the very last moment is never hit")
{
    Rig r;
    // The program ends and another takes its pid right as we reach for it.
    r.port.onOpen = [&] { r.root.add({.pid = 600, .comm = "other", .args = {"other"}, .start = 61}); };
    EQUAL(r.actions.kill({{600, 60}}).gone, 1);
    EQUAL(r.port.sent.size(), 0u);
}

TEST("gone and finished processes are left alone")
{
    Rig r;
    r.expectRefused({12345, 1}, Refusal::Gone);
    r.root.add({.pid = 601, .comm = "done", .start = 9, .state = 'Z'});
    r.expectRefused({601, 9}, Refusal::Gone);
}

TEST("other users and programs with special rights are refused")
{
    Rig r;
    r.root.add({.pid = 700, .comm = "rooty", .uid = 0, .start = 70});
    r.expectRefused({700, 70}, Refusal::NotYours);
    // Started by the user, running as root.
    write(r.root.proc() / "600/status", "Name:\teditor\nUid:\t1000\t0\t0\t0\n");
    r.expectRefused({600, 60}, Refusal::NotYours);
    std::filesystem::remove(r.root.proc() / "600/status");
    r.expectRefused({600, 60}, Refusal::NotYours);
}

TEST("pid 0, pid 1 and negative pids are refused before anything else")
{
    // To the kernel, 0 and -1 mean "a whole group" and "everything".
    Rig r;
    r.expectRefused({1, 1}, Refusal::Protected);
    r.expectRefused({0, 0}, Refusal::Protected);
    r.expectRefused({-1, 0}, Refusal::Protected);
    EQUAL(r.port.opened, 0);
}

TEST("itself and whatever it was started from are refused")
{
    Rig r;
    r.expectRefused({kSelf, 50}, Refusal::Self);
    r.expectRefused({401, 41}, Refusal::Self);
    r.expectRefused({400, 40}, Refusal::Self);
}

TEST("the desktop's own programs are refused")
{
    for (const std::string name :
         {"plasmashell", "kwin_wayland", "kwin_wayland_wrapper", "Xwayland", "systemd", "(sd-pam)", "pipewire", "pipewire-pulse",
          "wireplumber", "dbus-daemon", "dbus-broker", "dbus-broker-launch", "xdg-desktop-portal", "xdg-desktop-portal-kde",
          "xdg-document-portal", "xdg-permission-store", "sddm", "sddm-helper", "plasmalogin", "login", "ksmserver", "kded6",
          "startplasma-wayland", "org_kde_powerdevil", "polkit-kde-authentication-agent-1", "kizz-taskmanager"}) {
        Rig r;
        // As the kernel shows it: cut to 15 characters, path in the arguments.
        r.root.add({.pid = 800, .comm = name.substr(0, 15), .args = {"/usr/bin/" + name}, .start = 80});
        if (r.actions.check({800, 80}) != Refusal::Protected)
            report(__FILE__, __LINE__, name + " is not protected");
        r.expectRefused({800, 80}, Refusal::Protected);
        // The short name alone must be enough when the arguments are hidden.
        r.root.add({.pid = 801, .comm = name.substr(0, 15), .start = 81});
        r.expectRefused({801, 81}, Refusal::Protected);
    }
}

TEST("anything in the session or system slice is refused")
{
    for (const std::string cg : {"/user.slice/user-1000.slice/user@1000.service/session.slice/some.service",
                                 "/user.slice/user-1000.slice/user@1000.service/init.scope", "/system.slice/x.service"}) {
        Rig r;
        r.root.add({.pid = 800, .comm = "innocent", .args = {"innocent"}, .cgroup = cg, .start = 80});
        r.expectRefused({800, 80}, Refusal::Protected);
    }
}

TEST("similar names are not protected by accident")
{
    for (const std::string name : {"brave", "steam", "konsole", "systemsettings", "loginator", "xdg-dbus-proxy", "initech"})
        if (isCriticalProgram(name))
            report(__FILE__, __LINE__, name + " should not be protected");
}

TEST("mixed lists: only the allowed ones are touched")
{
    Rig r;
    r.root.add({.pid = 800, .comm = "plasmashell", .args = {"plasmashell"}, .start = 80});
    const ActionResult out = r.actions.kill({{600, 60}, {800, 80}, {kSelf, 50}, {600, 1}, {9999, 1}});
    EQUAL(out.done, 1);
    EQUAL(out.refused, 2);
    EQUAL(out.gone, 2);
    EQUAL(r.port.sent.size(), 1u);
    CHECK(r.port.sent[0] == std::make_pair(600, SIGKILL));
}

TEST("lower priority reaches every thread")
{
    Rig r;
    std::filesystem::create_directories(r.root.proc() / "600/task/605");
    EQUAL(r.actions.lowerPriority({{600, 60}}).done, 1);
    EQUAL(r.port.lowered.size(), 2u);
}

TEST("real processes: pause, resume, lower priority, close, and the start time check")
{
    const ProcReader reader;
    KernelSignalPort port;
    Child child;
    REQUIRE(child.pid > 0);
    const auto raw = reader.read(child.pid);
    REQUIRE(raw);
    // The child is a copy of this test, which stands in for "someone's app".
    Actions actions(reader, port, getuid(), getpid());
    const auto state = [&] {
        const auto p = reader.readStat(child.pid);
        return p ? p->state : '?';
    };

    ProcId wrong = raw->id;
    wrong.start += 1;
    EQUAL(actions.kill({wrong}).gone, 1);
    std::this_thread::sleep_for(std::chrono::milliseconds(100));
    EQUAL(waitpid(child.pid, nullptr, WNOHANG), 0); // still there

    EQUAL(actions.pause({raw->id}).done, 1);
    CHECK(within([&] { return state() == 'T'; }));
    EQUAL(actions.resume({raw->id}).done, 1);
    CHECK(within([&] { return state() == 'S'; }));

    EQUAL(actions.lowerPriority({raw->id}).done, 1);
    EQUAL(getpriority(PRIO_PROCESS, static_cast<id_t>(child.pid)), Actions::kLowNice);

    // Close it while paused: the request must still get through.
    actions.pause({raw->id});
    CHECK(within([&] { return state() == 'T'; }));
    EQUAL(actions.alive({raw->id}).size(), 1u);
    EQUAL(actions.terminate({raw->id}).done, 1);
    int status = 0;
    CHECK(within([&] { return waitpid(child.pid, &status, WNOHANG) == child.pid; }));
    CHECK(WIFSIGNALED(status) && WTERMSIG(status) == SIGTERM);
    child.pid = -1;
    EQUAL(actions.alive({raw->id}).size(), 0u);

    // Ourselves, for real.
    const auto me = reader.read(getpid());
    REQUIRE(me);
    CHECK(actions.check(me->id) == Refusal::Self);
    EQUAL(actions.kill({me->id}).done, 0);
}

TEST_MAIN
