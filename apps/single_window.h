// One window per app: starting it again brings the open window to the front instead.
#pragma once

#include <KDBusService>

#include <QCoreApplication>
#include <QWindow>
#include <memory>

namespace kizz {

// Call this before anything slow. If the app is already open, it tells that one and ends this process.
// Without a session bus the app simply starts as usual
inline std::unique_ptr<KDBusService> onlyOnce()
{
    QCoreApplication::setOrganizationDomain(QStringLiteral("kizzos.org"));
    return std::make_unique<KDBusService>(KDBusService::StartupOptions(KDBusService::Unique) | KDBusService::NoExitOnFailure);
}

inline void raiseOnLaunch(KDBusService *service, QWindow *window)
{
    if (!service)
        return;
    // KDBusService passes on the launcher's activation token, which Qt uses here. KWin wants it before it raises a window
    QObject::connect(service, &KDBusService::activateRequested, window, [window] {
        window->show();
        window->raise();
        window->requestActivate();
    });
}

} // namespace kizz
