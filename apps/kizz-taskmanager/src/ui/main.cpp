#include "backend.h"
#include "monitor.h"
#include "single_window.h"
#include "verdict.h"

#include <QCommandLineParser>
#include <QDir>
#include <QFile>
#include <QGuiApplication>
#include <QIcon>
#include <QImage>
#include <QJsonDocument>
#include <QJsonObject>
#include <QQmlApplicationEngine>
#include <QQuickImageProvider>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QStandardPaths>

#include <chrono>
#include <cstdio>
#include <thread>

#include <unistd.h>

using namespace Qt::StringLiterals;

namespace {

class IconProvider : public QQuickImageProvider
{
public:
    IconProvider()
        : QQuickImageProvider(QQuickImageProvider::Pixmap)
    {
    }
    QPixmap requestPixmap(const QString &id, QSize *size, const QSize &wanted) override
    {
        const QSize s = wanted.isValid() && !wanted.isEmpty() ? wanted : QSize(32, 32);
        const QIcon icon = id.startsWith(u'/') ? QIcon(id) : QIcon::fromTheme(id);
        const QPixmap pixmap = icon.pixmap(s);
        if (size)
            *size = pixmap.size();
        return pixmap;
    }
};

// Measures for some seconds without a window and prints the same answer the window would show at the end
int say(int seconds)
{
    using namespace kizz;
    MonitorOptions options;
    options.group = {getuid(), getpid()};
    options.home = QFile::encodeName(QDir::homePath()).toStdString();
    DesktopIndex index;
    index.load(DesktopIndex::systemDirs());
    Monitor monitor(ProcReader(), std::move(index), options);
    const auto now = [] { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); };
    const double end = now() + seconds;
    Frame frame = monitor.sample(now());
    while (now() < end) {
        std::this_thread::sleep_for(std::chrono::seconds(2));
        frame = monitor.sample(now());
    }
    const Verdict v = judge(frame);
    const QJsonObject out{{u"rule"_s, QString::fromStdString(v.rule)}, {u"headline"_s, QString::fromStdString(v.headline)},
                          {u"reason"_s, QString::fromStdString(v.reason)}, {u"fix"_s, QString::fromStdString(v.fix.label)}};
    std::puts(QJsonDocument(out).toJson(QJsonDocument::Compact).constData());
    return 0;
}

} // namespace

int main(int argc, char *argv[])
{
    if (argc == 3 && qstrcmp(argv[1], "--say") == 0)
        return say(qBound(4, QByteArray(argv[2]).toInt(), 120));

    // Drawn by the processor on purpose: it saves the memory of a graphics
    // driver, and the window still works when the graphics card is stuck.
    if (qEnvironmentVariableIsEmpty("QT_QUICK_BACKEND") && qEnvironmentVariableIsEmpty("QSG_RHI_BACKEND"))
        QQuickWindow::setGraphicsApi(QSGRendererInterface::Software);

    QGuiApplication app(argc, argv);
    app.setApplicationName(u"kizz-taskmanager"_s);
    app.setApplicationDisplayName(u"Task Manager"_s);
    app.setApplicationVersion(QStringLiteral(KIZZ_VERSION));
    app.setDesktopFileName(u"org.kizzos.TaskManager"_s);
    // Plasma sets both of these. Without it, icons would silently be missing.
    QStringList iconDirs = QIcon::themeSearchPaths();
    for (const QString &dir : QStandardPaths::locateAll(QStandardPaths::GenericDataLocation, u"icons"_s, QStandardPaths::LocateDirectory))
        if (!iconDirs.contains(dir))
            iconDirs.append(dir);
    QIcon::setThemeSearchPaths(iconDirs);
    QIcon::setFallbackThemeName(u"breeze-dark"_s);
    app.setWindowIcon(QIcon::fromTheme(u"utilities-system-monitor"_s));
    QQuickStyle::setStyle(u"Basic"_s);

    QCommandLineParser parser;
    parser.setApplicationDescription(u"Shows what is using this PC, and why."_s);
    parser.addHelpOption();
    parser.addVersionOption();
    const QCommandLineOption demo(u"demo"_s, u"Show sample data instead of this PC."_s);
    const QCommandLineOption scene(u"scene"_s, u"Which sample: busy or calm."_s, u"name"_s, u"busy"_s);
    const QCommandLineOption tab(u"tab"_s, u"Open on a tab: apps, guard, startup or history."_s, u"name"_s, u"apps"_s);
    const QCommandLineOption shot(u"screenshot"_s, u"Save a picture of the window to a file and quit."_s, u"file"_s);
    const QCommandLineOption size(u"size"_s, u"Window size, for example 960x600."_s, u"size"_s, u"960x600"_s);
    const QCommandLineOption dialog(u"dialog"_s, u"With --screenshot: open a dialog first (close or force)."_s, u"name"_s);
    parser.addOptions({demo, scene, tab, shot, size, dialog});
    parser.process(app);

    const QStringList tabs = {u"apps"_s, u"guard"_s, u"startup"_s, u"history"_s};
    const qsizetype tabIndex = tabs.indexOf(parser.value(tab));
    const QStringList wh = parser.value(size).split(u'x');
    if (tabIndex < 0 || wh.size() != 2 || wh[0].toInt() <= 0 || wh[1].toInt() <= 0) {
        qCritical("Unknown --tab or --size");
        return 2;
    }

    // Sample data and screenshots always get their own window
    const auto service = parser.isSet(demo) || parser.isSet(shot) ? nullptr : kizz::onlyOnce();

    Backend backend(parser.isSet(demo), parser.value(scene));
    qmlRegisterSingletonInstance("Kizz.Backend", 1, 0, "Backend", &backend);

    QQmlApplicationEngine engine;
    engine.addImageProvider(u"icon"_s, new IconProvider);
    bool warned = false;
    QObject::connect(&engine, &QQmlEngine::warnings, &app, [&warned] { warned = true; });
    engine.setInitialProperties({{u"tab"_s, static_cast<int>(tabIndex)}, {u"width"_s, wh[0].toInt()}, {u"height"_s, wh[1].toInt()}});
    engine.loadFromModule("Kizz.TaskManager", "Main");
    if (engine.rootObjects().isEmpty())
        return 1;
    auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst());
    if (!window)
        return 1;
    kizz::raiseOnLaunch(service.get(), window);
    if (service) {
        // For example Control Center's "Startup apps" while this is already open
        QObject::connect(service.get(), &KDBusService::activateRequested, window, [&parser, &tab, &tabs, window](const QStringList &args) {
            if (parser.parse(args) && parser.isSet(tab) && tabs.contains(parser.value(tab)))
                window->setProperty("tab", static_cast<int>(tabs.indexOf(parser.value(tab))));
        });
    }
    backend.watch(window);

    if (parser.isSet(shot)) {
        const QString file = parser.value(shot), which = parser.value(dialog);
        QTimer::singleShot(200, window, [window, which] {
            if (!which.isEmpty())
                QMetaObject::invokeMethod(window, "showDialog", Q_ARG(QVariant, which));
        });
        // Real data needs two measurements before every number is there.
        QTimer::singleShot(parser.isSet(demo) ? 900 : 3500, window, [window, file, &warned] {
            const QImage image = window->grabWindow();
            const bool saved = !image.isNull() && image.save(file);
            if (!saved)
                qCritical("The screenshot could not be saved");
            if (warned)
                qCritical("The interface reported warnings");
            QCoreApplication::exit(saved && !warned ? 0 : 1);
        });
    }
    return app.exec();
}
