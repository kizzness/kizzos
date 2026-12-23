#include "backend.h"
#include "single_window.h"

#include <QCommandLineParser>
#include <QGuiApplication>
#include <QIcon>
#include <QImage>
#include <QQmlApplicationEngine>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QTimer>

using namespace Qt::StringLiterals;

int main(int argc, char *argv[])
{
    // Drawn by the processor, like the task manager, to save memory
    if (qEnvironmentVariableIsEmpty("QT_QUICK_BACKEND") && qEnvironmentVariableIsEmpty("QSG_RHI_BACKEND"))
        QQuickWindow::setGraphicsApi(QSGRendererInterface::Software);

    QGuiApplication app(argc, argv);
    app.setApplicationName(u"kizz-control"_s);
    app.setApplicationDisplayName(u"Control Center"_s);
    app.setApplicationVersion(QStringLiteral(KIZZ_VERSION));
    app.setDesktopFileName(u"org.kizzos.Control"_s);
    app.setWindowIcon(QIcon::fromTheme(u"preferences-system"_s));
    QQuickStyle::setStyle(u"Basic"_s);

    QCommandLineParser parser;
    parser.addHelpOption();
    parser.addVersionOption();
    const QCommandLineOption demo(u"demo"_s, u"Show sample data and change nothing."_s);
    const QCommandLineOption shot(u"screenshot"_s, u"Save a picture of the window to a file and quit."_s, u"file"_s);
    const QCommandLineOption looks(u"looks"_s, u"Open with the list of looks shown."_s);
    parser.addOptions({demo, shot, looks});
    parser.process(app);

    // Sample data and screenshots always get their own window
    const auto service = parser.isSet(demo) || parser.isSet(shot) ? nullptr : kizz::onlyOnce();

    Backend backend(parser.isSet(demo));
    qmlRegisterSingletonInstance("Kizz.ControlBackend", 1, 0, "Backend", &backend);

    QQmlApplicationEngine engine;
    bool warned = false;
    QObject::connect(&engine, &QQmlEngine::warnings, &app, [&warned] { warned = true; });
    engine.loadFromModule("Kizz.Control", "Main");
    if (engine.rootObjects().isEmpty())
        return 1;
    auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst());
    if (!window)
        return 1;
    if (parser.isSet(looks))
        window->setProperty("looksOpen", true);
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
