// What Guard knows about the PC, and the one door through which it can look or act.
#pragma once

#include "grouper.h" // the task manager's
#include "names.h"
#include "rules.h"

#include <QByteArray>
#include <functional>
#include <optional>
#include <vector>

namespace kizz::guard {

struct UnitFacts {
    std::string name;
    std::string invocation;
    Place place; // from the unit's own control group
    bool active = false;
};

// What a process has open. The task manager's reader doesn't look at this
struct Peek {
    bool seen = false; // false: we weren't allowed to look
    bool terminal = false;
    bool downloading = false;
    bool recording = false;
    bool playing = false;
};

struct Window {
    int pid = 0;
    std::string desktop; // app ID the window reports
    std::string klass;   // the older window class
    bool normal = false;  // a main window, not a dialog or splash picture
    bool unsaved = false; // its title had a mark for unsaved changes
};

// Every window that is open now, plus the one that just closed
struct WindowReport {
    bool ok = false;
    std::vector<Window> open;
    std::optional<Window> closed;
};
WindowReport parseWindowReport(const QByteArray &json);

struct Stream {
    bool recording = false;
    bool active = false;
    int pid = -1;        // measured by PipeWire. For most apps this is only pipewire-pulse
    int claimedPid = -1; // what the app says
    std::string binary;  // what the app says
    std::string portalApp; // Flatpak ID, checked by PipeWire
    std::vector<std::string> names;
};
struct Sounds {
    bool ok = false;
    std::vector<Stream> streams;
};
Sounds parseSounds(const QByteArray &pwDump);

// The real one talks to systemd, KWin and /proc. The tests use a pretend one.
// An empty answer always means "couldn't find out", and then nothing is closed.
class System
{
public:
    virtual ~System() = default;

    virtual int64_t now() = 0; // milliseconds, any steady clock
    virtual void wakeIn(int64_t ms) = 0; // calls Guard::tick() once. Below 0: don't

    virtual Rules rules() = 0; // read again every time
    virtual const DesktopIndex &index() = 0;
    virtual GroupOptions who() = 0;

    virtual std::optional<RawProc> process(int pid) = 0;
    virtual std::optional<std::vector<Proc>> processes() = 0;
    virtual Peek peek(int pid) = 0;
    virtual std::optional<UnitFacts> unit(const std::string &name) = 0;
    virtual std::optional<std::vector<std::string>> keepingAwake() = 0; // apps that asked the PC not to sleep

    virtual void sounds(std::function<void(const Sounds &)> done) = 0;
    // Done after every earlier window report has arrived. False: windows aren't being reported
    virtual void confirmWindows(std::function<void(bool)> done) = 0;

    virtual void showAsk(const std::string &ask, const QString &appName) = 0;
    virtual void dropAsk(const std::string &ask) = 0;

    // Asks exactly these processes to quit. The only thing here that changes anything
    virtual bool askToQuit(const std::vector<ProcId> &ids) = 0;
};

} // namespace kizz::guard
