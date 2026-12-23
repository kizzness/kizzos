#include "watcher.h"

#include <QDBusConnection>
#include <QDBusConnectionInterface>
#include <QDBusMessage>
#include <QJsonDocument>

using namespace Qt::StringLiterals;

namespace kizz::guard {

Watcher::Watcher(QObject *parent)
    : QObject(parent)
    , m_guard(m_live)
{
    connect(&m_live, &Live::due, this, [this] {
        m_live.refreshApps();
        m_guard.tick();
    });
    connect(&m_live, &Live::answered, this, [this](const QString &ask, bool yes) { m_guard.answer(ask.toStdString(), yes); });
}

bool Watcher::start(QString *error)
{
    QDBusConnection bus = QDBusConnection::sessionBus();
    if (!bus.isConnected()) {
        *error = u"There is no desktop session to watch."_s;
        return false;
    }
    if (!bus.registerObject(QLatin1StringView(kPath), this, QDBusConnection::ExportScriptableSlots)
        || !bus.registerService(QLatin1StringView(kService))) {
        *error = u"Background Guard is already running."_s;
        return false;
    }
    m_kwinWatch.setConnection(bus);
    m_kwinWatch.setWatchMode(QDBusServiceWatcher::WatchForOwnerChange);
    m_kwinWatch.addWatchedService(QLatin1StringView(kKWin));
    connect(&m_kwinWatch, &QDBusServiceWatcher::serviceOwnerChanged, this, [this](const QString &, const QString &, const QString &now) {
        m_guard.windowsLost();
        m_reported = false;
        ++m_round;
        if (!now.isEmpty())
            QTimer::singleShot(3000, this, [this] { askForReport(5); }); // it normally reports by itself
    });
    askForReport(5);
    return true;
}

void Watcher::kwin(const QString &method, bool withName)
{
    QDBusMessage call = QDBusMessage::createMethodCall(QLatin1StringView(kKWin), u"/Scripting"_s, u"org.kde.kwin.Scripting"_s, method);
    if (withName)
        call << QString::fromLatin1(kScript);
    QDBusConnection::sessionBus().asyncCall(call);
}

// Our KWin script reports when it starts, so it is started again. Other scripts aren't touched
void Watcher::askForReport(int tries)
{
    if (m_reported || tries <= 0)
        return;
    const int round = m_round;
    kwin(u"unloadScript"_s, true);
    // KWin removes the old one a moment later. Until then it wouldn't load a new one
    QTimer::singleShot(500, this, [this, round] {
        if (round == m_round)
            kwin(u"start"_s, false);
    });
    QTimer::singleShot(10'000, this, [this, round, tries] {
        if (round == m_round)
            askForReport(tries - 1);
    });
}

void Watcher::Windows(const QString &json)
{
    // Any program can call this. Only KWin is believed
    if (!calledFromDBus())
        return;
    const QDBusReply<QString> kwin = connection().interface()->serviceOwner(QLatin1StringView(kKWin));
    if (!kwin.isValid() || kwin.value().isEmpty() || message().service() != kwin.value())
        return;
    const WindowReport report = parseWindowReport(json.toUtf8());
    m_reported = report.ok;
    m_live.refreshApps();
    m_guard.windows(report);
}

QString Watcher::Status()
{
    return QString::fromUtf8(QJsonDocument(m_guard.status()).toJson(QJsonDocument::Compact));
}

bool Watcher::Answer(const QString &ask, bool yes)
{
    return m_guard.answer(ask.toStdString(), yes);
}

QJsonObject fullStatus(const QJsonObject &watcher, const Rules &rules)
{
    QJsonObject out{{u"watching"_s, false}, {u"windowsKnown"_s, false}, {u"apps"_s, QJsonArray()}, {u"recent"_s, QJsonArray()}};
    for (auto it = watcher.begin(); it != watcher.end(); ++it)
        out.insert(it.key(), it.value());
    QJsonObject list;
    for (const auto &[key, rule] : rules.apps)
        list.insert(QString::fromStdString(key), ruleName(rule));
    out.insert(u"version"_s, 1);
    out.insert(u"rulesOk"_s, rules.ok);
    out.insert(u"rulesProblem"_s, rules.problem);
    out.insert(u"graceSeconds"_s, rules.graceSeconds);
    out.insert(u"rules"_s, list);
    return out;
}

} // namespace kizz::guard
