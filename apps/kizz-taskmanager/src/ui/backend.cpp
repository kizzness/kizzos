#include "backend.h"

#include "demo.h"
#include "text.h"

#include <QDateTime>
#include <QDir>
#include <QEvent>
#include <QFile>
#include <QIcon>
#include <QJsonArray>
#include <QJsonDocument>
#include <QProcess>
#include <QThreadPool>

#include <algorithm>
#include <chrono>

#include <unistd.h>

using namespace kizz;
using namespace Qt::StringLiterals;

namespace {

const QString kGuard = u"/usr/bin/kizz-guard"_s;

QString qs(const std::string &s)
{
    return QString::fromStdString(s);
}

// Keeps "480 MB" together when a sentence wraps.
QString sentence(const std::string &s)
{
    QString out = qs(s);
    for (const QString &unit : {u" MB"_s, u" GB"_s})
        out.replace(unit, QChar(QChar::Nbsp) + unit.mid(1));
    return out;
}

double steadySeconds()
{
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

// "~" means counted roughly, "+" means part of it is hidden from us.
QString memText(const Sum &sum, bool exact)
{
    const auto v = sum.get();
    return (v && !exact ? u"~"_s : QString()) + qs(formatBytes(v));
}
QString withPlus(const QString &text, const Sum &sum)
{
    return sum.partial() ? text + u'+' : text;
}

QString spokenNumber(const QString &shown)
{
    if (shown == qs(kUnknown))
        return u"unknown"_s;
    QString s = shown;
    if (s.startsWith(u'~'))
        s = u"about "_s + s.mid(1);
    if (s.endsWith(u'+'))
        s = u"at least "_s + s.chopped(1);
    if (s.startsWith(u'<'))
        s = u"less than "_s + s.mid(1);
    return s;
}

double sortValue(const QString &key, const Sum &cpu, const Sum &mem, const Sum &gpu, const Sum &disk)
{
    const Sum &s = key == "cpu"_L1 ? cpu : key == "gpu"_L1 ? gpu : key == "disk"_L1 ? disk : mem;
    return s.get().value_or(-1);
}

} // namespace

Backend::Backend(bool demo, const QString &demoScene, QObject *parent)
    : QObject(parent)
    , m_demo(demo)
    , m_actions(m_reader, m_port, getuid(), getpid())
    , m_startup(Startup::defaultUserDir(), Startup::defaultSystemDirs())
{
    m_timer.setInterval(kRefreshMs);
    m_timer.setTimerType(Qt::CoarseTimer);
    connect(&m_timer, &QTimer::timeout, this, &Backend::refresh);
    if (m_demo) {
        const auto f = std::make_shared<const Frame>(demo::frame(demoScene.toStdString()));
        m_history = demo::history(*f, QDateTime::currentSecsSinceEpoch());
        m_expanded.insert(u"app:brave-browser"_s);
        accept(f);
    }
    reloadStartup();
}

Backend::~Backend()
{
    // The background job uses our members.
    QThreadPool::globalInstance()->waitForDone();
}

void Backend::watch(QWindow *window)
{
    m_window = window;
    window->installEventFilter(this);
    const auto update = [this] { setRunning(m_window->isExposed() && m_window->visibility() != QWindow::Minimized); };
    connect(window, &QWindow::visibilityChanged, this, update);
    connect(window, &QObject::destroyed, this, [this] {
        m_window = nullptr;
        setRunning(false);
    });
    update();
}

bool Backend::eventFilter(QObject *object, QEvent *event)
{
    // Wayland never says "minimised", only that nobody can see the window.
    if (object == m_window && event->type() == QEvent::Expose) {
        QMetaObject::invokeMethod(this, [this] {
            if (m_window)
                setRunning(m_window->isExposed() && m_window->visibility() != QWindow::Minimized);
        }, Qt::QueuedConnection);
    }
    return QObject::eventFilter(object, event);
}

void Backend::setRunning(bool running)
{
    if (m_demo || running == m_timer.isActive())
        return;
    if (running) {
        m_timer.start();
        refresh();
    } else {
        m_timer.stop();
    }
}

void Backend::refresh()
{
    if (m_measuring)
        return;
    m_measuring = true;
    QThreadPool::globalInstance()->start([this] {
        const bool first = !m_monitor;
        if (first) {
            MonitorOptions options;
            options.group = {getuid(), getpid()};
            options.home = QFile::encodeName(QDir::homePath()).toStdString();
            DesktopIndex index;
            index.load(DesktopIndex::systemDirs());
            m_monitor = std::make_unique<Monitor>(m_reader, std::move(index), options);
        }
        auto frame = std::make_shared<const Frame>(m_monitor->sample(steadySeconds()));
        QMetaObject::invokeMethod(this, [this, frame, first] {
            m_measuring = false;
            accept(frame);
            // Rates need two looks. Take the second one sooner.
            if (first)
                QTimer::singleShot(600, this, [this] {
                    if (m_timer.isActive())
                        refresh();
                });
        }, Qt::QueuedConnection);
    });
}

void Backend::accept(std::shared_ptr<const Frame> frame)
{
    m_frame = std::move(frame);
    m_verdict = judge(*m_frame);
    if (!m_demo) {
        m_history.add(*m_frame, QDateTime::currentSecsSinceEpoch());
        Q_EMIT historyChanged();
    }
    rebuildRows();
}

const App *Backend::app(const QString &key) const
{
    return m_frame ? m_frame->find(key.toStdString()) : nullptr;
}

QString Backend::nameOf(const QString &key) const
{
    const App *a = app(key);
    return a ? qs(a->name) : QString();
}

// Only names that can really be drawn. The window shows a letter otherwise.
QString Backend::icon(const std::string &name) const
{
    const QString s = qs(name);
    if (s.isEmpty())
        return {};
    auto it = m_iconKnown.find(s);
    if (it == m_iconKnown.end())
        it = m_iconKnown.insert(s, s.startsWith(u'/') ? QFile::exists(s) : QIcon::hasThemeIcon(s) || !QIcon::fromTheme(s).isNull());
    return *it ? s : QString();
}

void Backend::rebuildRows()
{
    if (!m_frame)
        return;
    std::vector<const App *> apps;
    for (const App &a : m_frame->apps)
        apps.push_back(&a);
    std::sort(apps.begin(), apps.end(), [&](const App *a, const App *b) {
        const double x = sortValue(m_sort, a->cpu, a->mem, a->gpu, a->disk), y = sortValue(m_sort, b->cpu, b->mem, b->gpu, b->disk);
        return x != y ? x > y : a->key < b->key;
    });
    if (!app(m_selected)) {
        const auto first = std::find_if(apps.begin(), apps.end(), [](const App *a) { return canAct(*a); });
        m_selected = first != apps.end() ? qs((*first)->key) : apps.empty() ? QString() : qs(apps.front()->key);
    }

    const double total = m_frame->sys.memTotal ? static_cast<double>(*m_frame->sys.memTotal) : 0;
    const auto speak = [](Row &r) {
        r.spoken = u"%1. %2. Processor %3, memory %4, graphics %5, drive %6"_s.arg(
            r.name, r.sub, spokenNumber(r.cpu), spokenNumber(r.mem), spokenNumber(r.gpu), spokenNumber(r.disk));
    };
    QList<Row> rows;
    for (const App *a : apps) {
        Row r;
        r.key = r.app = qs(a->key);
        r.name = qs(a->name);
        r.sub = qs(plural(static_cast<int>(a->procs.size()), "part", "parts"));
        if (a->paused)
            r.sub = u"Paused, "_s + r.sub;
        if (!a->leftovers.empty())
            r.sub += u", %1 left over"_s.arg(a->leftovers.size());
        r.icon = icon(a->icon);
        r.cpu = withPlus(qs(formatPercent(a->cpu.get())), a->cpu);
        r.mem = memText(a->mem, a->memExact);
        r.gpu = withPlus(qs(formatPercent(a->gpu.get())), a->gpu);
        r.disk = withPlus(qs(formatRate(a->disk.get())), a->disk);
        r.cpuHeavy = a->cpu.get().value_or(0) >= 20;
        r.memHeavy = total > 0 && a->mem.get().value_or(0) >= total * 0.2;
        r.gpuHeavy = a->gpu.get().value_or(0) >= 50;
        r.expandable = true;
        r.expanded = m_expanded.contains(r.key);
        speak(r);
        const bool open = r.expanded;
        const QString parent = r.key;
        rows.append(std::move(r));
        if (!open)
            continue;

        struct Part {
            QString key, name;
            int count = 0;
            Sum cpu, mem, gpu, disk;
            bool exact = true, leftover = false;
        };
        std::vector<Part> parts;
        std::map<std::string, size_t> byLabel;
        for (const Proc &p : a->procs) {
            // Hundreds of system processes are only readable by name.
            const std::string label = !a->system ? p.label : p.raw.kernel ? "Kernel workers" : p.label;
            size_t at = parts.size();
            if (a->system) {
                const auto [it, added] = byLabel.emplace(label, parts.size());
                at = it->second;
            }
            if (at == parts.size()) {
                Part part;
                part.name = qs(label);
                part.key = a->system ? parent + u'/' + part.name
                                     : u"%1/%2:%3"_s.arg(parent).arg(p.raw.id.pid).arg(p.raw.id.start);
                parts.push_back(std::move(part));
            }
            Part &part = parts[at];
            ++part.count;
            part.cpu.add(p.cpu);
            part.mem.add(p.mem);
            part.gpu.add(p.gpu);
            part.disk.add(p.readBps && p.writeBps ? std::optional(*p.readBps + *p.writeBps) : std::nullopt);
            part.exact = part.exact && (p.memExact || p.mem.value_or(0) == 0);
            part.leftover = std::find(a->leftovers.begin(), a->leftovers.end(), p.raw.id) != a->leftovers.end();
        }
        std::stable_sort(parts.begin(), parts.end(), [&](const Part &x, const Part &y) {
            return sortValue(m_sort, x.cpu, x.mem, x.gpu, x.disk) > sortValue(m_sort, y.cpu, y.mem, y.gpu, y.disk);
        });
        for (const Part &p : parts) {
            Row s;
            s.isApp = false;
            s.key = p.key;
            s.app = parent;
            s.name = p.count > 1 ? u"%1 \u00d7%2"_s.arg(p.name).arg(p.count) : p.name;
            s.sub = p.leftover ? u"left over"_s : QString();
            s.leftover = p.leftover;
            s.cpu = withPlus(qs(formatPercent(p.cpu.get())), p.cpu);
            s.mem = memText(p.mem, p.exact);
            s.gpu = withPlus(qs(formatPercent(p.gpu.get())), p.gpu);
            s.disk = withPlus(qs(formatRate(p.disk.get())), p.disk);
            speak(s);
            rows.append(std::move(s));
        }
    }
    m_rows.sync(rows);
    Q_EMIT frameChanged();
}

QVariantMap Backend::verdict() const
{
    if (!m_frame)
        return {{u"headline"_s, u"Checking your PC"_s}, {u"reason"_s, u"This takes a second."_s}, {u"level"_s, u"unknown"_s},
                {u"fix"_s, QString()}, {u"fixKind"_s, QString()}, {u"fixApp"_s, QString()}};
    const char *level = m_verdict.severity == Severity::Problem ? "problem"
        : m_verdict.severity == Severity::Notice                ? "notice"
        : m_verdict.severity == Severity::Good                  ? "good"
                                                                : "unknown";
    const char *kind = m_verdict.fix.kind == FixKind::CloseApp ? "close"
        : m_verdict.fix.kind == FixKind::CloseLeftovers        ? "leftovers"
        : m_verdict.fix.kind == FixKind::LowerPriority         ? "lower"
                                                               : "";
    return {{u"headline"_s, qs(m_verdict.headline)}, {u"reason"_s, sentence(m_verdict.reason)}, {u"level"_s, QLatin1StringView(level)},
            {u"fix"_s, qs(m_verdict.fix.label)}, {u"fixKind"_s, QLatin1StringView(kind)}, {u"fixApp"_s, qs(m_verdict.fix.app)}};
}

QVariantList Backend::meters() const
{
    const SystemSample s = m_frame ? m_frame->sys : SystemSample();
    std::optional<double> mem;
    if (s.memTotal && s.memAvailable && *s.memTotal > 0)
        mem = 100.0 * (1.0 - static_cast<double>(*s.memAvailable) / static_cast<double>(*s.memTotal));
    std::optional<double> net;
    if (s.netRxBps && s.netTxBps)
        net = *s.netRxBps + *s.netTxBps;
    const auto meter = [](const QString &name, const QString &value, const QString &hint) {
        return QVariantMap{{u"name"_s, name}, {u"value"_s, value}, {u"hint"_s, hint},
                           {u"spoken"_s, name + u' ' + spokenNumber(value)}};
    };
    const auto plus = [](const std::string &text, bool partial) { return qs(text) + (partial ? u"+"_s : QString()); };
    return {
        meter(u"CPU"_s, qs(formatPercent(s.cpu)), u"How busy the processor is"_s),
        meter(u"Memory"_s, qs(formatPercent(mem)), u"How much memory is in use"_s),
        meter(u"GPU"_s, plus(formatPercent(s.gpu), s.gpuPartial && s.gpu.has_value()),
              s.gpu ? u"How busy the graphics card is"_s : u"This graphics card doesn't share its numbers"_s),
        meter(u"Disk"_s, plus(formatRate(s.diskBps), s.diskPartial), u"Drive use by your apps. System parts are hidden."_s),
        meter(u"Network"_s, qs(formatRate(net)), u"Everything sent and received. Can't be split by app yet."_s),
    };
}

QVariantList Backend::segments() const
{
    if (!m_frame || !m_frame->sys.memTotal || !m_frame->sys.memAvailable)
        return {};
    const double total = static_cast<double>(*m_frame->sys.memTotal), free = static_cast<double>(*m_frame->sys.memAvailable);
    const double used = std::max(0.0, total - free);
    std::vector<const App *> apps;
    for (const App &a : m_frame->apps)
        if (canAct(a) && a.mem.get().value_or(0) >= total * 0.02)
            apps.push_back(&a);
    std::sort(apps.begin(), apps.end(), [](const App *a, const App *b) { return *a->mem.get() > *b->mem.get(); });
    if (apps.size() > 6)
        apps.resize(6);
    double shown = 0;
    for (const App *a : apps)
        shown += *a->mem.get();
    // Roughly counted memory can add up to more than is really in use.
    const double scale = shown > used && shown > 0 ? used / shown : 1;
    QVariantList out;
    for (const App *a : apps) {
        const double mem = *a->mem.get();
        out.append(QVariantMap{{u"key"_s, qs(a->key)}, {u"name"_s, qs(a->name)}, {u"text"_s, memText(a->mem, a->memExact)},
                               {u"share"_s, mem * scale / total}});
    }
    const double rest = used - shown * scale;
    out.append(QVariantMap{{u"key"_s, QString()}, {u"name"_s, u"Other"_s}, {u"text"_s, qs(formatBytes(rest))}, {u"share"_s, rest / total}});
    out.append(QVariantMap{{u"key"_s, u"free"_s}, {u"name"_s, u"Free"_s}, {u"text"_s, qs(formatBytes(free))}, {u"share"_s, free / total}});
    return out;
}

QVariantMap Backend::detail() const
{
    const App *a = app(m_selected);
    if (!a)
        return {{u"key"_s, QString()}, {u"name"_s, QString()}, {u"icon"_s, QString()}, {u"doing"_s, QString()}, {u"why"_s, QString()},
                {u"lose"_s, QString()}, {u"unseen"_s, QString()}, {u"canAct"_s, false}, {u"paused"_s, false}, {u"leftovers"_s, 0},
                {u"allLeft"_s, false}, {u"lowered"_s, false}, {u"vram"_s, QString()}};
    const Explanation e = explain(*a, m_frame->sys);
    bool lowered = true;
    for (const Proc &p : a->procs)
        lowered = lowered && (p.raw.nice >= Actions::kLowNice || p.kind == ProcKind::Wrapper);
    return {{u"key"_s, m_selected}, {u"name"_s, qs(a->name)}, {u"icon"_s, icon(a->icon)}, {u"doing"_s, sentence(e.doing)}, {u"why"_s, qs(e.why)},
            {u"lose"_s, qs(e.lose)}, {u"unseen"_s, qs(e.unseen)}, {u"canAct"_s, canAct(*a)}, {u"paused"_s, a->paused},
            {u"leftovers"_s, static_cast<int>(a->leftovers.size())}, {u"allLeft"_s, a->leftovers.size() == a->procs.size()},
            {u"lowered"_s, lowered}, {u"vram"_s, a->vram.known > 0 && a->vram.value > 0 ? qs(formatBytes(a->vram.value)) : QString()}};
}

QVariantList Backend::guard() const
{
    QVariantList out;
    if (guardOn()) {
        const auto place = [](const QVariantMap &row) {
            const QString state = row[u"state"_s].toString();
            return row[u"locked"_s].toBool() ? 3 : state == "asking"_L1 ? 0 : state == "open"_L1 ? 2 : 1;
        };
        std::vector<QVariantMap> rows;
        const QJsonArray apps = m_guard.value("apps"_L1).toArray();
        for (const QJsonValue v : apps) {
            const QVariantMap a = v.toObject().toVariantMap();
            const App *seen = app(a[u"key"_s].toString());
            const bool locked = a[u"protected"_s].toBool();
            rows.push_back({{u"key"_s, a[u"key"_s].toString()}, {u"name"_s, a[u"name"_s].toString()}, {u"icon"_s, seen ? icon(seen->icon) : QString()},
                            {u"text"_s, a[locked ? u"protectedReason"_s : u"text"_s].toString()}, {u"would"_s, QString()}, {u"state"_s, a[u"state"_s].toString()},
                            {u"rule"_s, a[u"rule"_s].toString()}, {u"ask"_s, a[u"ask"_s].toString()}, {u"locked"_s, locked}});
        }
        std::sort(rows.begin(), rows.end(), [&](const QVariantMap &x, const QVariantMap &y) {
            const int a = place(x), b = place(y);
            return a != b ? a < b : x[u"name"_s].toString().localeAwareCompare(y[u"name"_s].toString()) < 0;
        });
        for (const QVariantMap &row : rows)
            out.append(row);
        return out;
    }
    if (m_frame)
        for (const GuardNote &n : guardNotes(*m_frame))
            out.append(QVariantMap{{u"key"_s, qs(n.app)}, {u"name"_s, qs(n.name)}, {u"icon"_s, icon(n.icon)}, {u"text"_s, sentence(n.text)}, {u"would"_s, qs(n.would)}});
    return out;
}

void Backend::runGuard(const QStringList &args, std::function<void(bool ok, const QByteArray &out)> done)
{
    auto *p = new QProcess(this);
    p->setStandardInputFile(QProcess::nullDevice());
    connect(p, &QProcess::finished, this, [p, done](int code, QProcess::ExitStatus status) {
        const bool ok = status == QProcess::NormalExit && code == 0;
        const QByteArray out = ok ? p->readAllStandardOutput() : p->readAllStandardError();
        p->deleteLater();
        done(ok, out);
    });
    connect(p, &QProcess::errorOccurred, this, [p, done](QProcess::ProcessError error) {
        if (error != QProcess::FailedToStart)
            return;
        p->deleteLater();
        done(false, {});
    });
    QTimer::singleShot(8000, p, &QProcess::kill);
    p->start(kGuard, args);
}

void Backend::acceptGuard(const QByteArray &json)
{
    const QJsonObject status = QJsonDocument::fromJson(json).object();
    m_guard = status.value("version"_L1).toInt() == 1 ? status : QJsonObject();
    Q_EMIT frameChanged();
}

void Backend::reloadGuard()
{
    if (m_demo || m_askingGuard || !QFile::exists(kGuard))
        return;
    m_askingGuard = true;
    runGuard({u"status"_s, u"--json"_s}, [this](bool ok, const QByteArray &out) {
        m_askingGuard = false;
        acceptGuard(ok ? out : QByteArray());
    });
}

void Backend::changeGuard(const QStringList &args)
{
    runGuard(args, [this](bool ok, const QByteArray &out) {
        if (!ok)
            Q_EMIT notice(out.isEmpty() ? u"Background Guard didn't answer, so nothing was changed."_s : QString::fromUtf8(out).simplified());
        reloadGuard();
    });
}

void Backend::setGuardRule(const QString &key, const QString &rule)
{
    if (!blockedByDemo())
        changeGuard(rule == "none"_L1 ? QStringList{u"remove"_s, key} : QStringList{u"set"_s, key, rule});
}

void Backend::answerGuard(const QString &ask, bool yes)
{
    if (!blockedByDemo())
        changeGuard({u"answer"_s, ask, yes ? u"yes"_s : u"no"_s});
}

QVariantList Backend::history() const
{
    QVariantList out;
    for (const HistoryMinute &m : m_history.minutes(QDateTime::currentSecsSinceEpoch())) {
        const QString time = QDateTime::fromSecsSinceEpoch(m.minute * 60).toString(twelveHours() ? u"h:mm AP"_s : u"HH:mm"_s);
        out.append(QVariantMap{{u"time"_s, time}, {u"seen"_s, m.seen}, {u"mem"_s, m.memPercent / 100.0}, {u"cpu"_s, m.cpuPercent.value_or(0) / 100.0},
                               {u"slow"_s, History::wasSlow(m)}, {u"text"_s, sentence(History::describe(m))}});
    }
    return out;
}

void Backend::select(const QString &key)
{
    if (key == m_selected || !app(key))
        return;
    m_selected = key;
    Q_EMIT frameChanged();
}

void Backend::selectNext(int step)
{
    QStringList keys;
    for (const Row &r : m_rows.rows())
        if (r.isApp)
            keys.append(r.key);
    if (keys.isEmpty())
        return;
    const qsizetype at = keys.indexOf(m_selected);
    select(keys[std::clamp<qsizetype>(at + step, 0, keys.size() - 1)]);
}

int Backend::rowOf(const QString &key) const
{
    for (int i = 0; i < m_rows.rows().size(); ++i)
        if (m_rows.rows()[i].key == key)
            return i;
    return -1;
}

void Backend::toggle(const QString &key)
{
    setExpanded(key, !m_expanded.contains(key));
}

void Backend::setExpanded(const QString &key, bool expanded)
{
    if (expanded)
        m_expanded.insert(key);
    else
        m_expanded.remove(key);
    rebuildRows();
}

void Backend::sortBy(const QString &key)
{
    m_sort = key;
    rebuildRows();
}

bool Backend::blockedByDemo()
{
    if (m_demo)
        Q_EMIT notice(u"This is sample data, so nothing was changed."_s);
    return m_demo;
}

void Backend::askToClose(const QString &name, const std::vector<ProcId> &ask, const std::vector<ProcId> &all)
{
    const ActionResult r = m_actions.terminate(ask);
    if (r.done == 0) {
        Q_EMIT notice(r.gone > 0 && r.refused + r.failed == 0 ? u"%1 was already closed."_s.arg(name)
                                                             : u"%1 can't be closed from here."_s.arg(name));
        return;
    }
    Q_EMIT notice(u"Asked %1 to close."_s.arg(name));
    m_closingName = name;
    m_closingTargets = all;
    const int ticket = ++m_closing;
    QTimer::singleShot(kForceOfferMs, this, [this, ticket, name] {
        if (ticket != m_closing)
            return;
        m_closingTargets = m_actions.alive(m_closingTargets);
        if (m_closingTargets.empty())
            Q_EMIT notice(u"%1 is closed."_s.arg(name));
        else
            Q_EMIT forceOffered(name);
    });
    QTimer::singleShot(700, this, [this] {
        if (running())
            refresh();
    });
}

void Backend::closeApp(const QString &key)
{
    if (const App *a = app(key); a && canAct(*a) && !blockedByDemo())
        askToClose(qs(a->name), closeTargets(*a), allTargets(*a));
}

void Backend::closeLeftovers(const QString &key)
{
    if (const App *a = app(key); a && canAct(*a) && !a->leftovers.empty() && !blockedByDemo())
        askToClose(u"what was left of %1"_s.arg(qs(a->name)), a->leftovers, a->leftovers);
}

void Backend::forceClose()
{
    if (blockedByDemo() || m_closingTargets.empty())
        return;
    const ActionResult r = m_actions.kill(m_closingTargets);
    m_closingTargets.clear();
    Q_EMIT notice(r.refused + r.failed == 0 ? u"%1 was forced to close."_s.arg(m_closingName)
                                           : u"Some parts of %1 could not be closed."_s.arg(m_closingName));
    refresh();
}

void Backend::pauseApp(const QString &key)
{
    const App *a = app(key);
    if (!a || !canAct(*a) || blockedByDemo())
        return;
    const auto all = allTargets(*a);
    // Half a paused app is a broken app: check everything before starting.
    for (const ProcId &id : all) {
        const Refusal why = m_actions.check(id);
        if (why != Refusal::None && why != Refusal::Gone && why != Refusal::Reused) {
            Q_EMIT notice(u"%1 can't be paused safely."_s.arg(qs(a->name)));
            return;
        }
    }
    const ActionResult r = m_actions.pause(all);
    Q_EMIT notice(r.done > 0 ? u"%1 is paused. It stays frozen until you resume it."_s.arg(qs(a->name))
                             : u"%1 can't be paused."_s.arg(qs(a->name)));
    refresh();
}

void Backend::resumeApp(const QString &key)
{
    const App *a = app(key);
    if (!a || !canAct(*a) || blockedByDemo())
        return;
    const ActionResult r = m_actions.resume(allTargets(*a));
    Q_EMIT notice(r.done > 0 ? u"%1 is running again."_s.arg(qs(a->name)) : u"%1 can't be resumed."_s.arg(qs(a->name)));
    refresh();
}

void Backend::lowerApp(const QString &key)
{
    const App *a = app(key);
    if (!a || !canAct(*a) || blockedByDemo())
        return;
    const ActionResult r = m_actions.lowerPriority(allTargets(*a));
    Q_EMIT notice(r.done > 0 ? u"Other apps now go before %1, until you open it again."_s.arg(qs(a->name))
                             : u"The priority of %1 can't be changed."_s.arg(qs(a->name)));
    refresh();
}

void Backend::reloadStartup()
{
    m_startupItems.clear();
    for (const StartupItem &i : m_demo ? demo::startup() : m_startup.list()) {
        m_startupItems.append(QVariantMap{{u"id"_s, qs(i.id)}, {u"name"_s, qs(i.name)}, {u"icon"_s, icon(i.icon)}, {u"comment"_s, qs(i.comment)},
                                          {u"enabled"_s, i.enabled}, {u"locked"_s, i.locked}});
    }
    Q_EMIT startupChanged();
}

void Backend::setStartup(const QString &id, bool enabled)
{
    std::string error;
    if (!blockedByDemo() && !m_startup.setEnabled(id.toStdString(), enabled, &error))
        Q_EMIT notice(qs(error));
    reloadStartup();
}
