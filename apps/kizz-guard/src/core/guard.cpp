#include "guard.h"

#include "text.h"

#include <QDateTime>
#include <QUuid>
#include <algorithm>
#include <set>

using namespace Qt::StringLiterals;

namespace kizz::guard {

namespace {

// Every name an app goes by, in lower case
std::set<std::string> namesOf(const std::string &key, const DesktopEntry *entry)
{
    std::set<std::string> out;
    const std::string id = lower(idOf(key));
    out.insert(id);
    out.insert(id.substr(id.rfind('.') + 1));
    if (entry) {
        out.insert(lower(execProgram(entry->exec)));
        const auto it = entry->keys.find("StartupWMClass");
        if (it != entry->keys.end())
            out.insert(lower(it->second));
    }
    out.erase(std::string());
    return out;
}

// Generous on purpose: this is only used to leave an app alone
bool soundsLike(const std::string &name, const std::set<std::string> &names)
{
    const std::string low = lower(name);
    return std::any_of(names.begin(), names.end(), [&](const std::string &n) {
        return low == n || (low.size() > 2 && n.size() > 2 && (contains(low, n) || contains(n, low)));
    });
}

bool ended(const RawProc &p)
{
    return p.state == 'Z' || p.state == 'X';
}

std::string programOf(const RawProc &p)
{
    return baseName(!p.exe.empty() ? p.exe : p.args.empty() ? p.comm : p.args[0]);
}

// The one app unit a process is in, or empty if the slightest thing about it is odd
std::string unitOf(const RawProc &p, const DesktopIndex &index, unsigned uid)
{
    const Place place = placeOf(p.cgroup, uid);
    if (!place.user || place.slice != "app.slice" || !validUnit(place.unit))
        return {};
    const auto unit = parseAppUnit(p.cgroup, index);
    return unit && unit->unit == place.unit ? place.unit : std::string();
}

} // namespace

bool windowFits(const Window &window, const std::string &key, const DesktopEntry *entry)
{
    const std::set<std::string> names = namesOf(key, entry);
    std::string desktop = lower(window.desktop);
    if (desktop.ends_with(".desktop"))
        desktop.resize(desktop.size() - 8);
    return names.contains(desktop) || names.contains(lower(window.klass));
}

Guard::Guard(System &system)
    : m_sys(system)
{
}

QString Guard::nameOf(const std::string &key)
{
    const DesktopEntry *entry = m_sys.index().byId(idOf(key));
    return cleanLabel(QString::fromStdString(entry && !entry->name.empty() ? entry->name : idOf(key)));
}

// ---- Which app a window belongs to

Guard::Owner Guard::ownerOf(const Window &window)
{
    const auto p = window.pid > 1 ? m_sys.process(window.pid) : std::nullopt;
    if (!p || p->cgroup.empty() || !p->uid)
        return {};
    const auto it = m_owners.find(window.pid);
    if (it != m_owners.end() && it->second.start == p->id.start && it->second.cgroup == p->cgroup)
        return it->second.owner;

    Owner out;
    out.known = true;
    Proc proc;
    proc.raw = *p;
    const GroupOptions who = m_sys.who();
    const std::vector<App> apps = groupProcesses({proc}, m_sys.index(), who);
    if (apps.size() == 1 && validKey(apps[0].key))
        out.key = apps[0].key;
    bool sure = true;
    if (!out.key.empty()) {
        const std::string name = unitOf(*p, m_sys.index(), who.uid);
        const auto unit = name.empty() ? std::nullopt : m_sys.unit(name);
        sure = name.empty() || unit;
        if (unit && unit->active && unit->name == name && unit->place == placeOf(p->cgroup, who.uid) && validInvocation(unit->invocation)) {
            out.unit = name;
            out.invocation = unit->invocation;
        }
    }
    if (sure)
        m_owners[window.pid] = {p->id.start, p->cgroup, out};
    return out;
}

void Guard::remember(const Owner &owner, const Window &window)
{
    if (owner.key.empty())
        return;
    auto it = m_apps.find(owner.key);
    if (it == m_apps.end()) {
        if (!window.normal || owner.unit.empty())
            return;
        it = m_apps.emplace(owner.key, Tracked()).first;
        it->second.openedAt = m_sys.now();
    }
    auto &units = it->second.units;
    if (owner.unit.empty())
        return;
    auto unit = units.find(owner.unit);
    if (unit != units.end() && unit->second.invocation != owner.invocation) {
        units.erase(unit); // same name, but started again
        unit = units.end();
    }
    if (unit == units.end()) {
        if (!window.normal)
            return;
        unit = units.emplace(owner.unit, Unit{owner.invocation, false}).first;
    }
    if (!windowFits(window, owner.key, m_sys.index().byId(idOf(owner.key))))
        unit->second.mixed = true;
}

void Guard::windows(const WindowReport &report)
{
    if (!report.ok) {
        windowsLost();
        return;
    }
    // Browsers move themselves to another unit after their window appeared, so look once more where the old ones are now
    std::vector<Window> before = std::move(m_open);
    if (report.closed)
        before.push_back(*report.closed);
    for (const Window &w : before) {
        const auto known = m_owners.find(w.pid);
        const auto p = known == m_owners.end() ? std::nullopt : m_sys.process(w.pid);
        if (p && p->id.start == known->second.start)
            remember(ownerOf(w), w);
    }
    m_known = true;
    m_open = report.open;
    lookAtWindows();

    // Hiding in the background with unsaved changes. Forgotten when a window opens again
    if (report.closed && report.closed->unsaved) {
        const Owner owner = ownerOf(*report.closed);
        for (auto &[key, app] : m_apps)
            if (key == owner.key || windowFits(*report.closed, key, m_sys.index().byId(idOf(key))))
                app.unsaved = true;
    }

    std::set<int> pids;
    for (const Window &w : m_open)
        pids.insert(w.pid);
    std::erase_if(m_owners, [&](const auto &item) { return !pids.contains(item.first); });
}

void Guard::windowsLost()
{
    for (const auto &[key, app] : m_apps)
        if (!app.ask.empty())
            m_sys.dropAsk(app.ask);
    m_apps.clear();
    m_owners.clear();
    m_open.clear();
    m_known = m_unsure = false;
    m_sys.wakeIn(-1);
}

void Guard::lookAtWindows()
{
    m_unsure = false;
    std::set<std::string> open;
    for (const Window &w : m_open) {
        const Owner owner = ownerOf(w);
        m_unsure = m_unsure || !owner.known;
        remember(owner, w);
        if (!owner.key.empty())
            open.insert(owner.key);
        // A name alone never gets an app closed, but it is enough to count as still open
        for (const auto &[key, app] : m_apps)
            if (windowFits(w, key, m_sys.index().byId(idOf(key))))
                open.insert(key);
    }
    for (auto it = m_apps.begin(); it != m_apps.end();) {
        auto &[key, app] = *it;
        if (open.contains(key)) {
            if (app.state != State::Open) {
                if (!app.ask.empty())
                    m_sys.dropAsk(app.ask);
                const int round = app.round + 1;
                Tracked fresh;
                fresh.units = std::move(app.units);
                fresh.openedAt = m_sys.now();
                fresh.round = round;
                app = std::move(fresh);
            }
        } else if (app.state == State::Open) {
            lastWindowClosed(key, app);
            if (app.units.empty()) {
                it = m_apps.erase(it);
                continue;
            }
        }
        ++it;
    }
    arm();
}

void Guard::lastWindowClosed(const std::string &key, Tracked &app)
{
    // Most apps are simply gone now
    std::erase_if(app.units, [&](const auto &item) {
        const auto unit = m_sys.unit(item.first);
        return unit && (!unit->active || unit->invocation != item.second.invocation);
    });
    app.state = State::Background;
    app.reason.clear();
    ++app.round;
    const Rules rules = m_sys.rules();
    const Rule rule = rules.of(key);
    if (rule != Rule::Ask && rule != Rule::Close)
        return; // nothing to plan, so nothing more to look at
    if (const Why no = protectedApp(key, m_sys.index().byId(idOf(key)))) {
        app.reason = no.code;
        return;
    }
    int64_t grace = int64_t(rules.graceSeconds) * 1000;
    if (m_sys.now() - app.openedAt < kShortWindow)
        grace = std::max(grace, kShortGrace);
    app.state = State::Waiting;
    app.due = m_sys.now() + grace;
    app.retry = kRetryFirst;
}

// ---- Checking and closing

void Guard::arm()
{
    int64_t next = -1;
    for (const auto &[key, app] : m_apps)
        if (app.state == State::Waiting && (next < 0 || app.due < next))
            next = app.due;
    m_sys.wakeIn(next < 0 ? -1 : std::max<int64_t>(0, next - m_sys.now()));
}

void Guard::tick()
{
    std::vector<std::string> due;
    for (const auto &[key, app] : m_apps)
        if (app.state == State::Waiting && app.due <= m_sys.now())
            due.push_back(key);
    for (const std::string &key : due)
        check(key);
    arm();
}

Guard::Tracked *Guard::still(const std::string &key, int round)
{
    const auto it = m_apps.find(key);
    return it != m_apps.end() && it->second.state == State::Checking && it->second.round == round ? &it->second : nullptr;
}

void Guard::check(const std::string &key)
{
    const auto it = m_apps.find(key);
    if (it == m_apps.end())
        return;
    it->second.state = State::Checking;
    const int round = ++it->second.round;

    // The cheap look first. Only if that says yes is it worth asking about sound
    const Verdict first = inspect(key, it->second);
    if (first.no || first.gone) {
        settle(key, first);
        return;
    }
    m_sys.sounds([this, key, round](const Sounds &sounds) {
        if (!still(key, round))
            return;
        // Last, because this makes sure no window report is still on its way
        m_sys.confirmWindows([this, key, round, sounds](bool ok) {
            if (!still(key, round))
                return;
            if (!ok) {
                settle(key, Verdict{why("windows-unknown"), true, false, {}, {}});
                return;
            }
            lookAtWindows();
            if (still(key, round))
                finish(key, sounds);
        });
    });
}

void Guard::finish(const std::string &key, const Sounds &sounds)
{
    Tracked &app = m_apps.at(key);
    Verdict v = inspect(key, app); // everything again: time has passed
    if (!v.no && !v.gone) {
        v.no = soundIn(sounds, v.app);
        v.retry = bool(v.no);
    }
    if (!v.no && !v.gone && v.targets.empty())
        v.no = why("unclear");
    if (v.no || v.gone) {
        settle(key, v);
        return;
    }

    if (m_sys.rules().of(key) != Rule::Close && !app.approved) {
        app.state = State::Asking;
        app.reason.clear();
        app.ask = QUuid::createUuid().toString(QUuid::WithoutBraces).toStdString();
        m_sys.showAsk(app.ask, nameOf(key));
        return;
    }
    app.approved = false;
    const bool sent = m_sys.askToQuit(v.targets);
    app.state = sent ? State::Asked : State::Background;
    app.reason = sent ? "asked" : "not-closed";
    app.askedAt = m_sys.now();
    record(key, sent ? "asked" : "not-closed");
}

void Guard::settle(const std::string &key, const Verdict &verdict)
{
    const auto it = m_apps.find(key);
    if (it == m_apps.end())
        return;
    Tracked &app = it->second;
    if (verdict.gone) {
        m_apps.erase(it);
        arm();
        return;
    }
    app.approved = false; // a yes counts for now, not for some time later
    app.reason = verdict.no.code;
    if (verdict.retry) {
        app.state = State::Waiting;
        app.due = m_sys.now() + app.retry;
        app.retry = std::min(app.retry * 2, kRetryMost);
    } else {
        app.state = State::Background;
    }
    arm();
}

Guard::Verdict Guard::inspect(const std::string &key, Tracked &tracked)
{
    Verdict out;
    const auto no = [&](const char *code) {
        out.no = why(code);
        return out;
    };
    const auto later = [&](const char *code) {
        out.no = why(code);
        out.retry = true;
        return out;
    };

    const Rules rules = m_sys.rules();
    const Rule rule = rules.of(key);
    if (!rules.ok)
        return no("rules-broken");
    if (rule != Rule::Ask && rule != Rule::Close)
        return no(rule == Rule::Allow ? "allowed" : "no-rule");
    const DesktopIndex &index = m_sys.index();
    const DesktopEntry *entry = index.byId(idOf(key));
    if ((out.no = protectedApp(key, entry)))
        return out;
    if (!entry)
        return no("unknown-app");
    if (tracked.unsaved)
        return no("work");
    if (!m_known)
        return later("windows-unknown");
    if (m_unsure)
        return later("unclear");

    // The same start of the same units?
    for (auto it = tracked.units.begin(); it != tracked.units.end();) {
        const auto unit = m_sys.unit(it->first);
        if (!unit)
            return later("unknown");
        if (!unit->active || unit->invocation != it->second.invocation) {
            it = tracked.units.erase(it);
            continue;
        }
        if (it->second.mixed)
            return no("mixed");
        ++it;
    }
    if (tracked.units.empty()) {
        out.gone = true;
        return out;
    }

    auto procs = m_sys.processes();
    if (!procs)
        return later("unknown");
    const GroupOptions who = m_sys.who();
    std::vector<App> apps = groupProcesses(std::move(*procs), index, who);
    App *mine = nullptr;
    for (App &app : apps) {
        if (app.key == key) {
            mine = &app;
            continue;
        }
        // Something the task manager counts as another app, or as part of the system, lives in the same unit
        for (const Proc &p : app.procs)
            if (tracked.units.contains(placeOf(p.raw.cgroup, who.uid).unit))
                return no("mixed");
    }
    if (!mine)
        return later("unclear");
    if (mine->system || mine->self)
        return no("system");
    if (mine->game)
        return no("game");

    std::map<std::string, App> starts; // one per unit
    std::set<std::string> names = namesOf(key, entry);
    names.insert(lower(entry->name));
    for (const Proc &p : mine->procs) {
        if (ended(p.raw))
            continue;
        const std::string unit = unitOf(p.raw, index, who.uid);
        if (unit.empty() || !p.raw.euid || *p.raw.euid != who.uid)
            return no("unclear");
        const DesktopEntry *other = p.kind == ProcKind::Program ? index.byProgram(programOf(p.raw)) : nullptr;
        if (other && "app:" + lower(other->id) != key && lower(execProgram(entry->exec)) != lower(execProgram(other->exec)))
            return no("mixed");
        const Peek peek = m_sys.peek(p.raw.id.pid);
        if ((out.no = protectedProcess(p, peek))) {
            out.retry = peek.downloading || peek.recording || peek.playing || out.no.code == "recording";
            return out;
        }
        if (p.kind == ProcKind::Program) {
            if (!peek.seen)
                return later("unknown");
            names.insert(lower(programOf(p.raw)));
        }
        if (tracked.units.contains(unit))
            starts[unit].procs.push_back(p);
    }
    const auto awake = m_sys.keepingAwake();
    if (!awake)
        return later("unknown");
    for (const std::string &name : *awake)
        if (soundsLike(name, names))
            return later("awake");

    for (const auto &[unit, app] : starts)
        for (const ProcId &id : closeTargets(app))
            out.targets.push_back(id);
    out.app = std::move(*mine);
    return out;
}

Why Guard::soundIn(const Sounds &sounds, const App &app)
{
    if (!sounds.ok)
        return why("unknown");
    const DesktopEntry *entry = m_sys.index().byId(idOf(app.key));
    std::set<std::string> names = namesOf(app.key, entry);
    std::set<int> pids;
    if (entry)
        names.insert(lower(entry->name));
    names.erase(std::string());
    for (const Proc &p : app.procs) {
        pids.insert(p.raw.id.pid);
        if (p.kind == ProcKind::Program)
            names.insert(lower(programOf(p.raw)));
    }

    bool unknown = false;
    for (const Stream &s : sounds.streams) {
        if (!s.active)
            continue;
        const bool ours = pids.contains(s.pid) || pids.contains(s.claimedPid) || lower(s.portalApp) == idOf(app.key)
            || std::any_of(s.names.begin(), s.names.end(), [&](const std::string &n) { return soundsLike(n, names); });
        if (ours)
            return why(s.recording ? "recording" : "playing");
        if (!s.portalApp.empty())
            continue;
        // Is it surely somebody else's? Apps using the older sound interface only show up as pipewire-pulse
        const auto direct = s.pid > 1 ? m_sys.process(s.pid) : std::nullopt;
        if (direct && direct->comm != "pipewire-pulse")
            continue;
        const auto claimed = s.claimedPid > 1 ? m_sys.process(s.claimedPid) : std::nullopt;
        if (!claimed || s.binary.empty() || (programOf(*claimed) != s.binary && claimed->comm != s.binary.substr(0, 15)))
            unknown = true;
    }
    return unknown ? why("sound-unknown") : Why();
}

bool Guard::answer(const std::string &ask, bool yes)
{
    for (auto &[key, app] : m_apps) {
        if (app.state != State::Asking || app.ask.empty() || app.ask != ask)
            continue;
        const std::string name = key;
        m_sys.dropAsk(ask);
        app.ask.clear();
        if (yes) {
            app.approved = true;
            check(name);
        } else {
            app.state = State::Background;
            app.reason = "kept";
            record(name, "kept");
        }
        return true;
    }
    return false;
}

void Guard::record(const std::string &key, const char *result)
{
    m_recent.prepend(QJsonObject{{u"key"_s, QString::fromStdString(key)},
                                 {u"name"_s, nameOf(key)},
                                 {u"time"_s, QDateTime::currentSecsSinceEpoch()},
                                 {u"result"_s, QLatin1StringView(result)}});
    while (m_recent.size() > 20)
        m_recent.removeLast();
}

// ---- For the task manager

QJsonObject Guard::status()
{
    const Rules rules = m_sys.rules();
    const GroupOptions who = m_sys.who();
    QJsonArray list;
    auto procs = m_sys.processes();
    const std::vector<App> apps = procs ? groupProcesses(std::move(*procs), m_sys.index(), who) : std::vector<App>();
    for (const App &a : apps) {
        if (a.system || a.self || !validKey(a.key))
            continue;
        const auto it = m_apps.find(a.key);
        const Tracked *t = it == m_apps.end() ? nullptr : &it->second;
        const Rule rule = rules.of(a.key);
        const Why fixed = protectedApp(a.key, m_sys.index().byId(idOf(a.key)));

        QString state = u"background"_s, text;
        std::string code;
        int seconds = -1;
        if (!m_known) {
            state = u"unknown"_s;
            code = "windows-unknown";
        } else if (!t) {
            code = "never-had-window";
            for (const Window &w : m_open)
                if (ownerOf(w).key == a.key) {
                    state = u"open"_s;
                    code = "unclear";
                }
        } else if (t->state == State::Open) {
            state = u"open"_s;
            text = u"It has a window open."_s;
        } else if (t->state == State::Waiting) {
            state = u"waiting"_s;
            seconds = int(std::max<int64_t>(0, t->due - m_sys.now()) / 1000);
            code = t->reason;
            if (code.empty())
                text = u"Its last window was closed. Guard is waiting to see if one comes back."_s;
        } else if (t->state == State::Checking) {
            state = u"checking"_s;
            text = u"Guard is checking if it's safe to close."_s;
        } else if (t->state == State::Asking) {
            state = u"asking"_s;
            text = u"It has no window any more, but it's still running."_s;
        } else if (t->state == State::Asked) {
            state = u"asked"_s;
            code = m_sys.now() - t->askedAt > 30'000 ? "still-running" : "asked";
        } else {
            code = t->reason;
        }
        if (fixed && state != "open"_L1)
            code = fixed.code;
        else if (code.empty() && text.isEmpty())
            code = !rules.ok ? "rules-broken" : rule == Rule::Allow ? "allowed" : rule == Rule::None ? "no-rule" : "next-time";
        if (text.isEmpty())
            text = why(code.c_str()).text;

        std::set<std::string> copies;
        for (const Proc &p : a.procs)
            if (const std::string unit = placeOf(p.raw.cgroup, who.uid).unit; validUnit(unit))
                copies.insert(unit);
        QString name = cleanLabel(QString::fromStdString(a.name));
        list.append(QJsonObject{
            {u"key"_s, QString::fromStdString(a.key)},
            {u"name"_s, name.isEmpty() ? nameOf(a.key) : name},
            {u"rule"_s, ruleName(rule)},
            {u"protected"_s, bool(fixed)},
            {u"protectedReason"_s, fixed.text},
            {u"state"_s, state},
            {u"code"_s, QString::fromStdString(code)},
            {u"text"_s, text},
            {u"secondsLeft"_s, seconds < 0 ? QJsonValue() : QJsonValue(seconds)},
            {u"ask"_s, t && t->state == State::Asking ? QJsonValue(QString::fromStdString(t->ask)) : QJsonValue()},
            {u"copies"_s, int(copies.size())},
            {u"processes"_s, int(a.procs.size())},
        });
    }
    return QJsonObject{{u"watching"_s, true}, {u"windowsKnown"_s, m_known}, {u"apps"_s, list}, {u"recent"_s, m_recent}};
}

} // namespace kizz::guard
