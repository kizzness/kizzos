// The background part: listens to KWin's window reports and answers the kizz-guard command.
#pragma once

#include "guard.h"
#include "live.h"

#include <QDBusContext>
#include <QDBusServiceWatcher>

namespace kizz::guard {

inline constexpr auto kService = "org.kizzos.Guard", kPath = "/Guard";

class Watcher : public QObject, protected QDBusContext
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.kizzos.Guard")

public:
    explicit Watcher(QObject *parent = nullptr);
    bool start(QString *error);

public Q_SLOTS:
    Q_SCRIPTABLE void Windows(const QString &json);
    Q_SCRIPTABLE QString Status();
    Q_SCRIPTABLE bool Answer(const QString &ask, bool yes);

private:
    void askForReport(int tries);
    void kwin(const QString &method, bool withName);

    Live m_live;
    Guard m_guard;
    QDBusServiceWatcher m_kwinWatch;
    bool m_reported = false;
    int m_round = 0;
};

// What "status" says. watcher is what the background part answered, or empty if it isn't running
QJsonObject fullStatus(const QJsonObject &watcher, const Rules &rules);

} // namespace kizz::guard
