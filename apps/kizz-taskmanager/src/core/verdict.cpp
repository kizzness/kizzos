#include "verdict.h"

#include "text.h"

#include <algorithm>
#include <ctime>

namespace kizz {

namespace {

constexpr double kMB = 1024.0 * 1024.0;

const App *biggestBy(const Frame &f, double (*value)(const App &))
{
    const App *best = nullptr;
    for (const App &a : f.apps) {
        if (a.system || a.self)
            continue;
        if (!best || value(a) > value(*best))
            best = &a;
    }
    return best;
}

double memOf(const App &a) { return a.mem.get().value_or(0); }
double cpuOf(const App &a) { return a.cpu.get().value_or(0); }
double diskOf(const App &a) { return a.disk.get().value_or(0); }

std::string about(const App &a)
{
    return (a.memExact ? "" : "about ") + formatBytes(a.mem.get());
}

int tabs(const App &a)
{
    return static_cast<int>(
        std::count_if(a.procs.begin(), a.procs.end(), [](const Proc &p) { return p.label == "Tab or page"; }));
}

std::string clockTime(const App &app, const SystemSample &sys)
{
    if (!sys.bootTime || app.procs.empty())
        return {};
    const std::time_t started =
        static_cast<std::time_t>(*sys.bootTime + app.oldestStart() / static_cast<uint64_t>(sys.ticksPerSecond));
    const std::time_t now = std::time(nullptr);
    std::tm a{}, b{};
    if (!localtime_r(&started, &a) || !localtime_r(&now, &b))
        return {};
    char buf[64];
    const bool today = a.tm_yday == b.tm_yday && a.tm_year == b.tm_year;
    const std::string clock = twelveHours() ? "at %l:%M %p" : "at %H:%M";
    std::strftime(buf, sizeof buf, (today ? clock : "on %A " + clock).c_str(), &a);
    std::string s = buf;
    // %l pads with a space.
    for (size_t at; (at = s.find("  ")) != std::string::npos;)
        s.erase(at, 1);
    return s;
}

} // namespace

bool canAct(const App &app)
{
    return !app.system && !app.self;
}

Verdict judge(const Frame &f)
{
    const SystemSample &s = f.sys;
    Verdict v;
    if (!s.memTotal || !s.memAvailable || *s.memTotal == 0) {
        v.rule = "unreadable";
        v.headline = "Can't tell how your PC is doing";
        v.reason = "The memory numbers could not be read, so there is no honest answer to give.";
        return v;
    }

    const double total = static_cast<double>(*s.memTotal);
    const double free = static_cast<double>(*s.memAvailable);
    const double used = total - free;
    const double swapUsed = s.swapTotal && s.swapFree && *s.swapTotal > *s.swapFree
        ? static_cast<double>(*s.swapTotal - *s.swapFree)
        : 0;
    const App *big = biggestBy(f, memOf);
    const bool swapping = swapUsed > std::max(256 * kMB, total * 0.05);
    const bool squeezed = s.memPressure.value_or(0) >= 10;

    // The app with the most leftovers, and all of them together.
    const App *left = nullptr;
    double leftMem = 0;
    int leftCount = 0, leftApps = 0;
    for (const App &a : f.apps) {
        if (a.leftovers.empty() || !canAct(a))
            continue;
        ++leftApps;
        leftCount += static_cast<int>(a.leftovers.size());
        leftMem += a.leftoverMem;
        if (!left || a.leftoverMem > left->leftoverMem)
            left = &a;
    }
    const auto closeLeftovers = [&] {
        return Fix{FixKind::CloseLeftovers, left->key,
                   "Close " + plural(static_cast<int>(left->leftovers.size()), "leftover", "leftovers")};
    };

    // 1. Memory is running out.
    const bool nearlyFull = free < total * 0.10;
    if (nearlyFull || (free < total * 0.20 && (swapping || squeezed))) {
        v.rule = "memory-low";
        v.severity = Severity::Problem;
        const bool blame = big && memOf(*big) >= used * 0.25;
        const std::string state = nearlyFull ? "Memory is nearly full" : "Memory is getting tight";
        if (blame) {
            v.headline = state + ", mostly because of " + big->name;
            v.reason = big->name + " is using " + about(*big) + " of your " + formatBytes(total) + ".";
        } else {
            v.headline = state;
            v.reason = "No single app is to blame.";
            if (big)
                v.reason += " The biggest is " + big->name + " with " + about(*big) + ".";
        }
        if (swapping) {
            v.reason += s.swapIsZram.value_or(false)
                ? " Your PC is squeezing memory to make things fit, which can feel slow."
                : " Your PC is using the drive as extra memory, which is slow.";
        } else if (squeezed) {
            v.reason += " Apps are already waiting for memory.";
        }
        // Leftovers go first: closing them loses nothing you had open.
        if (left && leftMem >= 100 * kMB) {
            v.reason += " " + plural(leftCount, "part", "parts") + " of closed apps probably stayed behind, using "
                + formatBytes(leftMem) + ".";
            v.fix = closeLeftovers();
        } else if (blame) {
            v.fix = {FixKind::CloseApp, big->key, "Close " + big->name};
        }
        return v;
    }

    // 2. No room left for files. Updates and saving fail then, so it goes before everything that only makes the PC slow.
    if (s.driveTotal && s.driveFree) {
        const double room = static_cast<double>(*s.driveFree);
        if (room < std::min(3 * 1024 * kMB, static_cast<double>(*s.driveTotal) * 0.05)) {
            v.rule = "drive-full";
            v.severity = Severity::Problem;
            v.headline = "Your drive is almost full";
            v.reason = "Only " + formatBytes(room) + " of " + formatBytes(static_cast<double>(*s.driveTotal))
                + " is free. Saving files and updates may fail. Press Win A and go to Storage and health to see what can go.";
            return v;
        }
    }

    // 3. The processor has been busy for a while.
    const App *hot = nullptr;
    for (const App &a : f.apps)
        if (canAct(a) && a.busySeconds >= 10 && (!hot || cpuOf(a) > cpuOf(*hot)))
            hot = &a;
    if (hot) {
        const std::string share = formatPercent(hot->cpu.get());
        if (hot->game) {
            v.rule = "cpu-game";
            v.severity = Severity::Good;
            v.headline = hot->name + " is using most of your PC's power";
            v.reason = "It is using " + share + " of the processor. That's normal for many games.";
            if (cpuOf(*hot) < 50)
                v.headline = hot->name + " is keeping your PC busy";
            return v;
        }
        v.rule = "cpu-app";
        v.severity = Severity::Problem;
        v.headline = hot->name + " is keeping the processor busy";
        v.reason = "It has been using a lot for a while, " + share
            + " of the processor right now. Other apps may feel slow. If it's doing something you asked for, just let it finish.";
        v.fix = {FixKind::LowerPriority, hot->key, "Let other apps go first"};
        return v;
    }
    if (s.busySeconds >= 10) {
        v.rule = "cpu-many";
        v.severity = Severity::Problem;
        v.headline = "The processor is working hard";
        const App *top = biggestBy(f, cpuOf);
        v.reason = "It has been close to its limit for a while. No single app is to blame.";
        if (top && cpuOf(*top) >= 1)
            v.reason += " The busiest is " + top->name + " with " + formatPercent(top->cpu.get()) + ".";
        return v;
    }

    // 4. Programs keep waiting for the drive. The number is an average over 10 seconds, so a short read doesn't count.
    if (s.ioPressure.value_or(0) >= 60) {
        v.rule = "drive-busy";
        v.severity = Severity::Notice;
        const App *top = biggestBy(f, diskOf);
        if (top && diskOf(*top) >= 5 * kMB) {
            v.headline = top->name + " is keeping the drive busy";
            v.reason = "It is reading or writing " + formatRate(diskOf(*top))
                + ". Opening apps and files may take longer until it is done.";
        } else {
            v.headline = "The drive is very busy";
            v.reason = "Opening apps and files may take longer. Task Manager can't see which program it is. It may be the system itself, for example an update.";
        }
        return v;
    }

    // 5. Something stayed behind.
    if (left) {
        v.rule = "leftovers";
        v.severity = Severity::Notice;
        const std::string mem = leftMem >= kMB ? ", using " + formatBytes(leftMem) + " of memory" : std::string();
        if (leftApps == 1) {
            v.headline = left->name + " probably didn't close completely";
            v.reason = plural(leftCount, "part is", "parts are") + " still running" + mem + ". The main program is gone.";
        } else {
            v.headline = "Some apps probably didn't close completely";
            v.reason = plural(leftCount, "part", "parts") + " of " + std::to_string(leftApps) + " apps are still running" + mem
                + ". Their main programs are gone.";
        }
        v.fix = closeLeftovers();
        return v;
    }

    // 6. One app has taken a big share, but there is room.
    if (big && memOf(*big) >= total * 0.40) {
        v.rule = "memory-hog";
        v.severity = Severity::Notice;
        v.headline = big->name + " is using a lot of memory";
        v.reason = "It has " + about(*big) + " of your " + formatBytes(total) + ". " + formatBytes(free)
            + " is still free, so your PC should be fine for now.";
        return v;
    }

    // 7. Nothing to report.
    v.rule = "fine";
    v.severity = Severity::Good;
    v.headline = "Your PC is running well";
    v.reason = formatBytes(free) + " of memory is free.";
    if (big && memOf(*big) > 0)
        v.reason += " The biggest app is " + big->name + " with " + about(*big) + ".";
    if (!s.cpu)
        v.reason += " Still measuring the processor.";
    return v;
}

Explanation explain(const App &app, const SystemSample &sys)
{
    Explanation e;
    if (app.system) {
        e.doing = "Running the desktop, sound, network and drivers.";
        e.why = "It is the operating system.";
        e.lose = "It can't be closed. Your PC needs it to run.";
        e.unseen = "Task Manager runs without special rights, so it can't see everything system parts do.";
        return e;
    }
    if (app.self) {
        e.doing = "Measuring the other apps every 2 seconds. It stops while minimised.";
        e.why = "You have it open.";
        e.lose = "Close its window to stop it.";
        return e;
    }

    const bool allLeft = !app.leftovers.empty() && app.leftovers.size() == app.procs.size();
    const double cpu = cpuOf(app), disk = app.disk.get().value_or(0), gpu = app.gpu.get().value_or(0);
    const int pages = tabs(app);
    std::vector<std::string> doing;
    if (cpu >= 25)
        doing.push_back("Working hard: " + formatPercent(cpu) + " of the processor");
    else if (cpu >= 3)
        doing.push_back("Working: " + formatPercent(cpu) + " of the processor");
    if (gpu >= 5)
        doing.push_back("using the graphics card (" + formatPercent(gpu) + ")");
    if (disk >= kMB)
        doing.push_back("using the drive (" + formatRate(disk) + ")");

    if (app.paused) {
        e.doing = "Nothing. It is paused.";
    } else if (allLeft) {
        e.doing = "Probably nothing useful. The main program is gone.";
    } else if (doing.empty()) {
        e.doing = app.cpu.get() ? "Mostly waiting. It isn't working on anything heavy." : "Still measuring.";
    } else {
        for (size_t i = 0; i < doing.size(); ++i)
            e.doing += (i ? ", " : "") + doing[i];
        e.doing += ".";
        if (e.doing[0] >= 'a' && e.doing[0] <= 'z')
            e.doing[0] = static_cast<char>(e.doing[0] - 'a' + 'A');
    }
    if (pages > 0)
        e.doing += " It keeps " + plural(pages, "tab or page", "tabs or pages") + " loaded.";
    if (!app.leftovers.empty() && !allLeft)
        e.doing += " " + plural(static_cast<int>(app.leftovers.size()), "part", "parts") + " of an older copy probably stayed behind.";

    const std::string when = clockTime(app, sys);
    if (allLeft)
        e.why = "Probably left over after it was closed.";
    else if (app.autostart)
        e.why = "It starts with your PC.";
    else if (app.game)
        e.why = when.empty() ? "Steam started it." : "Steam started it " + when + ".";
    else
        e.why = when.empty() ? "It was opened after your PC started." : "It was opened " + when + ".";

    if (allLeft)
        e.lose = "Probably nothing.";
    else if (app.game)
        e.lose = "Progress since the last save is lost.";
    else if (app.browser)
        e.lose = "Tabs usually come back next time. Text typed into pages may be lost.";
    else
        e.lose = "Anything you haven't saved may be lost. Task Manager can't check that for you.";

    std::string shy;
    if (!app.memExact)
        shy = "Memory is a little too high, because shared memory is counted more than once.";
    if (app.disk.partial() || app.gpu.partial() || app.cpu.partial())
        shy += std::string(shy.empty() ? "" : " ") + "A + means some parts are hidden, so the real number may be higher.";
    e.unseen = shy;
    return e;
}

std::vector<GuardNote> guardNotes(const Frame &frame)
{
    std::vector<GuardNote> out;
    for (const App &a : frame.apps) {
        if (!canAct(a))
            continue;
        if (!a.leftovers.empty()) {
            out.push_back({a.key, a.name, a.icon,
                           plural(static_cast<int>(a.leftovers.size()), "part", "parts") + " probably left over after closing, using "
                               + formatBytes(a.leftoverMem) + ".",
                           "Would close them"});
        } else if (a.autostart && (memOf(a) >= 300 * kMB || cpuOf(a) >= 5)) {
            const bool heavyMem = memOf(a) >= 300 * kMB;
            out.push_back({a.key, a.name, a.icon,
                           "Started with your PC and is using "
                               + (heavyMem ? about(a) + " of memory." : formatPercent(a.cpu.get()) + " of the processor."),
                           "Would ask you once"});
        }
    }
    return out;
}

} // namespace kizz
