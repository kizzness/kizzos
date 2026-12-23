// The real PC: systemd, KWin, PowerDevil and notifications over D-Bus, plus /proc and pw-dump.
#pragma once

#include "actions.h" // the task manager's
#include "facts.h"
#include "runner.h"
#include "store.h"

#include <QDBusConnection>
#include <QElapsedTimer>
#include <QObject>
#include <QTimer>
#include <QVariantMap>
#include <filesystem>
#include <map>

namespace kizz::guard {

inline constexpr auto kKWin = "org.kde.KWin";
inline constexpr auto kScript = "kizzos-guard";

class Live : public QObject, public System
{
    Q_OBJECT

public:
    explicit Live(QObject *parent = nullptr);

    // Newly installed apps. Call this before handing Guard anything to do, never in between
    void refreshApps();

    int64_t now() override;
    void wakeIn(int64_t ms) override;
    Rules rules() override { return m_store.read(); }
    const DesktopIndex &index() override { return m_index; }
    GroupOptions who() override;
    std::optional<RawProc> process(int pid) override;
    std::optional<std::vector<Proc>> processes() override;
    Peek peek(int pid) override;
    std::optional<UnitFacts> unit(const std::string &name) override;
    std::optional<std::vector<std::string>> keepingAwake() override;
    void sounds(std::function<void(const Sounds &)> done) override;
    void confirmWindows(std::function<void(bool)> done) override;
    void showAsk(const std::string &ask, const QString &appName) override;
    void dropAsk(const std::string &ask) override;
    bool askToQuit(const std::vector<ProcId> &ids) override;

Q_SIGNALS:
    void due();
    void answered(const QString &ask, bool yes);

private Q_SLOTS:
    void actionInvoked(uint id, const QString &action);
    void notificationClosed(uint id, uint reason);

private:
    std::optional<QVariant> property(const QString &service, const QString &path, const QString &interface, const QString &name);
    void closeNotification(uint id);

    QDBusConnection m_bus;
    Store m_store;
    ProcReader m_reader;
    KernelSignalPort m_port;
    Actions m_actions;
    DesktopIndex m_index;
    std::map<std::string, std::filesystem::file_time_type> m_folders;
    Runner m_runner;
    QTimer m_timer;
    QElapsedTimer m_clock;
    std::map<std::string, uint> m_asks; // our ask -> notification number. 0: not known yet
};

} // namespace kizz::guard
