// Decides when a closed app may be asked to quit. No timers, files or D-Bus in here: everything goes through System.
#pragma once

#include "facts.h"
#include "limits.h"

#include <QJsonArray>
#include <QJsonObject>
#include <map>

namespace kizz::guard {

class Guard
{
public:
    static constexpr int64_t kRetryFirst = 60'000, kRetryMost = 900'000; // when it's busy or something can't be checked
    static constexpr int64_t kShortWindow = 60'000, kShortGrace = 300'000; // a splash or updater often comes before the real window

    explicit Guard(System &system);

    void windows(const WindowReport &report);
    // KWin went away or said something unreadable. Everything is forgotten, so nothing is closed
    void windowsLost();
    void tick();
    // False if nobody is waiting for this answer
    bool answer(const std::string &ask, bool yes);

    QJsonObject status();

private:
    enum class State { Open, Waiting, Checking, Asking, Background, Asked };
    struct Unit {
        std::string invocation;
        bool mixed = false; // had a window that doesn't look like this app's
    };
    struct Tracked {
        State state = State::Open;
        std::map<std::string, Unit> units; // only those that had a window
        int64_t openedAt = 0, due = 0, retry = kRetryFirst, askedAt = 0;
        bool unsaved = false;
        bool approved = false; // the user just said yes
        int round = 0;         // a late answer from an earlier round is ignored
        std::string ask;
        std::string reason;
    };
    struct Owner {
        bool known = false;
        std::string key; // empty: not an app
        std::string unit, invocation; // empty: no sure match
    };
    struct Cached {
        uint64_t start = 0;
        std::string cgroup;
        Owner owner;
    };
    struct Verdict {
        Why no; // empty: may go on
        bool retry = false;
        bool gone = false;
        std::vector<ProcId> targets;
        App app;
    };

    Owner ownerOf(const Window &window);
    void remember(const Owner &owner, const Window &window);
    void lookAtWindows();
    void lastWindowClosed(const std::string &key, Tracked &app);
    void check(const std::string &key);
    void finish(const std::string &key, const Sounds &sounds);
    Verdict inspect(const std::string &key, Tracked &app);
    Why soundIn(const Sounds &sounds, const App &app);
    void settle(const std::string &key, const Verdict &verdict);
    Tracked *still(const std::string &key, int round);
    void arm();
    void record(const std::string &key, const char *result);
    QString nameOf(const std::string &key);

    System &m_sys;
    bool m_known = false;  // KWin has told us about the windows
    bool m_unsure = false; // there is a window whose program can't be found
    std::vector<Window> m_open;
    std::map<int, Cached> m_owners; // by pid of a window
    std::map<std::string, Tracked> m_apps;
    QJsonArray m_recent;
};

// True if the window's own names belong to this app
bool windowFits(const Window &window, const std::string &key, const DesktopEntry *entry);

} // namespace kizz::guard
