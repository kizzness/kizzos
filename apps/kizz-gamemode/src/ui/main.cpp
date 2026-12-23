#include "backend.h"
#include "saveclip.h"
#include "single_window.h"

#include <QCommandLineParser>
#include <QGuiApplication>
#include <QIcon>
#include <QImage>
#include <QQmlApplicationEngine>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QTimer>
#include <cstring>

using namespace Qt::StringLiterals;

int main(int argc, char *argv[])
{
    // Before anything graphical is loaded, so the key works as fast as it can
    if (argc == 2 && std::strcmp(argv[1], "--save-clip") == 0)
        return saveClip(argc, argv);

    // Drawn by the processor, so the window takes no graphics memory from the game
    if (qEnvironmentVariableIsEmpty("QT_QUICK_BACKEND") && qEnvironmentVariableIsEmpty("QSG_RHI_BACKEND"))
        QQuickWindow::setGraphicsApi(QSGRendererInterface::Software);

    QGuiApplication app(argc, argv);
    app.setApplicationName(u"kizz-gamemode"_s);
    app.setApplicationDisplayName(u"Game Mode"_s);
    app.setApplicationVersion(QStringLiteral(KIZZ_VERSION));
    app.setDesktopFileName(u"org.kizzos.GameMode"_s);
    app.setWindowIcon(QIcon::fromTheme(u"applications-games"_s));
    QQuickStyle::setStyle(u"Basic"_s);

    QCommandLineParser parser;
    parser.addHelpOption();
    parser.addVersionOption();
    const QCommandLineOption demo(u"demo"_s, u"Show sample data and change nothing."_s);
    const QCommandLineOption shot(u"screenshot"_s, u"Save a picture of the window to a file and quit."_s, u"file"_s);
    // Handled above. Listed here so that --help shows it
    const QCommandLineOption clip(u"save-clip"_s, u"Save the instant replay without opening a window. Use it on its own."_s);
    parser.addOptions({demo, shot, clip});
    parser.process(app);
    if (parser.isSet(clip)) {
        qCritical("--save-clip can't be combined with other options");
        return 1;
    }

    // Sample data and screenshots always get their own window
    const auto service = parser.isSet(demo) || parser.isSet(shot) ? nullptr : kizz::onlyOnce();

    Backend backend(parser.isSet(demo));
    qmlRegisterSingletonInstance("Kizz.GameModeBackend", 1, 0, "Backend", &backend);

    QQmlApplicationEngine engine;
    bool warned = false;
    QObject::connect(&engine, &QQmlEngine::warnings, &app, [&warned] { warned = true; });
    engine.loadFromModule("Kizz.GameMode", "Main");
    if (engine.rootObjects().isEmpty())
        return 1;
    auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst());
    if (!window)
        return 1;
    kizz::raiseOnLaunch(service.get(), window);

    if (parser.isSet(shot)) {
        const QString file = parser.value(shot);
        QTimer::singleShot(parser.isSet(demo) ? 900 : 4000, window, [window, file, &warned] {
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
