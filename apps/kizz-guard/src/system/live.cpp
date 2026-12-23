#include "live.h"

#include "peek.h"

#include <QDBusArgument>
#include <QDBusError>
#include <QDBusMessage>
#include <QDBusObjectPath>
#include <QDBusPendingCallWatcher>
#include <QDBusPendingReply>
#include <QDBusVariant>
#include <algorithm>
#include <unistd.h>

using namespace Qt::StringLiterals;

namespace kizz::guard {

namespace {

constexpr int kWait = 2000; // for answers that should be instant

const QString kSystemd = u"org.freedesktop.systemd1"_s;
const QString kNotify = u"org.freedesktop.Notifications"_s, kNotifyPath = u"/org/freedesktop/Notifications"_s;

} // namespace

Live::Live(QObject *parent)
    : QObject(parent)
    , m_bus(QDBusConnection::sessionBus())
    , m_actions(m_reader, m_port, getuid(), getpid())
{
    m_clock.start();
    m_timer.setSingleShot(true);
    m_timer.setTimerType(Qt::VeryCoarseTimer);
    connect(&m_timer, &QTimer::timeout, this, &Live::due);
    // Naming the service makes Qt accept these signals only from its real owner
    m_bus.connect(kNotify, kNotifyPath, kNotify, u"ActionInvoked"_s, this, SLOT(actionInvoked(uint,QString)));
    m_bus.connect(kNotify, kNotifyPath, kNotify, u"NotificationClosed"_s, this, SLOT(notificationClosed(uint,uint)));
    refreshApps();
}

void Live::refreshApps()
{
    std::map<std::string, std::filesystem::file_time_type> folders;
    const auto dirs = DesktopIndex::systemDirs();
    for (const auto &dir : dirs) {
        std::error_code ec;
        const auto time = std::filesystem::last_write_time(dir / "applications", ec);
        if (!ec)
            folders[dir.string()] = time;
    }
    if (folders == m_folders)
        return;
    m_folders = std::move(folders);
    m_index.load(dirs);
}

int64_t Live::now()
{
    return m_clock.elapsed();
}

void Live::wakeIn(int64_t ms)
{
    if (ms < 0)
        m_timer.stop();
    else
        m_timer.start(int(std::min<int64_t>(ms, 3'600'000)));
}

GroupOptions Live::who()
{
    return {getuid(), getpid()};
}

std::optional<RawProc> Live::process(int pid)
{
    auto p = m_reader.readStat(pid);
    if (p)
        m_reader.readIdentity(*p);
    return p;
}

std::optional<std::vector<Proc>> Live::processes()
{
    std::vector<Proc> out;
    for (const int pid : m_reader.pids()) {
        auto p = m_reader.readStat(pid);
        if (!p || p->kernel)
            continue;
        m_reader.readIdentity(*p);
        Proc proc;
        proc.raw = std::move(*p);
        out.push_back(std::move(proc));
    }
    if (out.empty())
        return std::nullopt;
    return out;
}

Peek Live::peek(int pid)
{
    return peekAt(pid);
}

std::optional<QVariant> Live::property(const QString &service, const QString &path, const QString &interface, const QString &name)
{
    QDBusMessage call = QDBusMessage::createMethodCall(service, path, u"org.freedesktop.DBus.Properties"_s, u"Get"_s);
    call << interface << name;
    const QDBusMessage reply = m_bus.call(call, QDBus::Block, kWait);
    if (reply.type() != QDBusMessage::ReplyMessage || reply.arguments().size() != 1)
        return std::nullopt;
    return reply.arguments().constFirst().value<QDBusVariant>().variant();
}

std::optional<UnitFacts> Live::unit(const std::string &name)
{
    if (!validUnit(name))
        return std::nullopt;
    UnitFacts out;
    out.name = name;
    QDBusMessage call = QDBusMessage::createMethodCall(kSystemd, u"/org/freedesktop/systemd1"_s, u"org.freedesktop.systemd1.Manager"_s, u"GetUnit"_s);
    call << QString::fromStdString(name);
    const QDBusMessage reply = m_bus.call(call, QDBus::Block, kWait);
    if (reply.type() == QDBusMessage::ErrorMessage && reply.errorName() == "org.freedesktop.systemd1.NoSuchUnit"_L1)
        return out; // surely gone
    if (reply.type() != QDBusMessage::ReplyMessage || reply.arguments().isEmpty())
        return std::nullopt;

    const QString path = reply.arguments().constFirst().value<QDBusObjectPath>().path();
    const QString kind = QString::fromStdString(name.ends_with(".scope") ? "org.freedesktop.systemd1.Scope" : "org.freedesktop.systemd1.Service");
    const auto state = property(kSystemd, path, u"org.freedesktop.systemd1.Unit"_s, u"ActiveState"_s);
    const auto invocation = property(kSystemd, path, u"org.freedesktop.systemd1.Unit"_s, u"InvocationID"_s);
    const auto group = property(kSystemd, path, kind, u"ControlGroup"_s);
    if (!state || !invocation || !group)
        return std::nullopt;
    const QString active = state->toString();
    out.active = active == "active"_L1 || active == "reloading"_L1 || active == "activating"_L1;
    out.invocation = invocation->toByteArray().toHex().toStdString();
    out.place = placeOf(group->toString().toStdString(), getuid());
    return out;
}

std::optional<std::vector<std::string>> Live::keepingAwake()
{
    const auto value = property(u"org.kde.Solid.PowerManagement.PolicyAgent"_s, u"/org/kde/Solid/PowerManagement/PolicyAgent"_s,
                                u"org.kde.Solid.PowerManagement.PolicyAgent"_s, u"RequestedInhibitions"_s);
    if (!value || value->metaType() != QMetaType::fromType<QDBusArgument>())
        return std::nullopt;
    const QDBusArgument list = value->value<QDBusArgument>();
    if (list.currentSignature() != "a(ssssu)"_L1)
        return std::nullopt;
    std::vector<std::string> out;
    list.beginArray();
    while (!list.atEnd()) {
        QString what, name, reason, mode;
        uint flags = 0;
        list.beginStructure();
        list >> what >> name >> reason >> mode >> flags;
        list.endStructure();
        out.push_back(name.toStdString());
    }
    list.endArray();
    return out;
}

void Live::sounds(std::function<void(const Sounds &)> done)
{
    m_runner.run(u"/usr/bin/pw-dump"_s, {u"--no-colors"_s}, [done = std::move(done)](int code, const QByteArray &out) {
        done(code == 0 ? parseSounds(out) : Sounds());
    });
}

void Live::confirmWindows(std::function<void(bool)> done)
{
    // KWin sends window reports and this answer over the same connection, so the answer comes after every earlier report
    QDBusMessage call = QDBusMessage::createMethodCall(QLatin1StringView(kKWin), u"/Scripting"_s, u"org.kde.kwin.Scripting"_s, u"isScriptLoaded"_s);
    call << QString::fromLatin1(kScript);
    auto *watcher = new QDBusPendingCallWatcher(m_bus.asyncCall(call, kWait), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher, done = std::move(done)] {
        const QDBusPendingReply<bool> reply = *watcher;
        const bool ok = !reply.isError() && reply.value();
        watcher->deleteLater();
        // Reports that arrived together with the answer may still be waiting in Qt's queue
        QTimer::singleShot(50, this, [done, ok] { done(ok); });
    });
}

void Live::showAsk(const std::string &ask, const QString &appName)
{
    m_asks[ask] = 0;
    QDBusMessage call = QDBusMessage::createMethodCall(kNotify, kNotifyPath, kNotify, u"Notify"_s);
    const QString body = u"%1 has no open window any more. Do you want to close it?"_s.arg(appName.toHtmlEscaped());
    call << u"Background Guard"_s << 0u << u"dialog-question"_s << u"An app is still running"_s << body
         << QStringList{u"close"_s, u"Close it"_s, u"keep"_s, u"Keep it"_s} << QVariantMap() << 0;
    auto *watcher = new QDBusPendingCallWatcher(m_bus.asyncCall(call), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher, ask] {
        const QDBusPendingReply<uint> reply = *watcher;
        watcher->deleteLater();
        if (reply.isError())
            return; // it can still be answered in the task manager
        const auto it = m_asks.find(ask);
        if (it == m_asks.end())
            closeNotification(reply.value()); // settled in the meantime
        else
            it->second = reply.value();
    });
}

void Live::dropAsk(const std::string &ask)
{
    const auto it = m_asks.find(ask);
    if (it == m_asks.end())
        return;
    const uint id = it->second;
    m_asks.erase(it);
    if (id != 0)
        closeNotification(id);
}

void Live::closeNotification(uint id)
{
    QDBusMessage call = QDBusMessage::createMethodCall(kNotify, kNotifyPath, kNotify, u"CloseNotification"_s);
    call << id;
    m_bus.asyncCall(call);
}

void Live::actionInvoked(uint id, const QString &action)
{
    // Every program's notifications come by here. Only ours, and only our two buttons, count
    if (id == 0 || (action != "close"_L1 && action != "keep"_L1))
        return;
    for (const auto &[ask, number] : m_asks) {
        if (number == id) {
            const QString name = QString::fromStdString(ask);
            Q_EMIT answered(name, action == "close"_L1);
            return;
        }
    }
}

void Live::notificationClosed(uint id, uint)
{
    // Dismissing it isn't an answer. The question stays open in the task manager
    for (auto &[ask, number] : m_asks)
        if (number == id)
            number = 0;
}

bool Live::askToQuit(const std::vector<ProcId> &ids)
{
    return m_actions.terminate(ids).done > 0;
}

} // namespace kizz::guard
