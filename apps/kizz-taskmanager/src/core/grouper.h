// Folds processes into apps and gives every process a plain-language role.
#pragma once

#include "desktop.h"
#include "types.h"

namespace kizz {

// What a systemd app unit name says, following the XDG naming rules:
// app[-launcher]-<id>-<random>.scope or app[-launcher]-<id>[@<random>].service
struct AppUnit {
    std::string id;
    std::string unit; // the raw unit name, one per launch
    bool flatpak = false;
    bool autostart = false;
};

std::optional<AppUnit> parseAppUnit(const std::string &cgroup, const DesktopIndex &index);

// Fills in kind and label from the command line.
void classify(Proc &p);

struct GroupOptions {
    unsigned uid = 0;
    int selfPid = 0;
};

// Adds up the numbers of an app from its processes.
void addUp(App &app);

std::vector<App> groupProcesses(std::vector<Proc> procs, const DesktopIndex &index, const GroupOptions &options);

// The processes to ask when closing an app politely: the main program, not
// its tabs or its sandbox. Killing those first would look like a crash.
std::vector<ProcId> closeTargets(const App &app);
std::vector<ProcId> allTargets(const App &app);

} // namespace kizz
