#include "backend.h"

#include <QCommandLineParser>
#include <QGuiApplication>
#include <QIcon>
#include <QImage>
#include <QQmlApplicationEngine>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QTimer>
#include <cstdio>
#include <memory>

using namespace Qt::StringLiterals;

int main(int argc, char *argv[])
{
    // Drawn by the processor, like Control Center, to save memory
    if (qEnvironmentVariableIsEmpty("QT_QUICK_BACKEND") && qEnvironmentVariableIsEmpty("QSG_RHI_BACKEND"))
        QQuickWindow::setGraphicsApi(QSGRendererInterface::Software);

    QGuiApplication app(argc, argv);
    app.setApplicationName(u"kizz-scan"_s);
    app.setApplicationDisplayName(u"Kizz Scan"_s);
    app.setApplicationVersion(QStringLiteral(KIZZ_VERSION));
    app.setDesktopFileName(u"org.kizzos.scan"_s);
    app.setWindowIcon(QIcon::fromTheme(u"security-high"_s));
    // The window says when it's done, because it may still be stopping a scan after it was closed
    app.setQuitOnLastWindowClosed(false);
    QQuickStyle::setStyle(u"Basic"_s);

    QCommandLineParser parser;
    parser.addHelpOption();
    parser.addVersionOption();
    const QCommandLineOption demo(u"demo"_s, u"Show sample data and change nothing."_s);
    const QCommandLineOption shot(u"screenshot"_s, u"Save a picture of the window to a file and quit."_s, u"file"_s);
    parser.addOptions({demo, shot});
    parser.addPositionalArgument(u"paths"_s, u"Files or folders to scan, percent-encoded. With --demo: found, clean or scanning."_s, u"[paths...]"_s);
    parser.process(app);
    const bool sample = parser.isSet(demo);
    const QStringList args = parser.positionalArguments();
    if (sample && (args.size() != 1 || !QStringList{u"found"_s, u"clean"_s, u"scanning"_s}.contains(args.first())))
        parser.showHelp(2);

    Backend backend(sample ? QStringList() : args, sample ? args.first() : QString());
    qmlRegisterSingletonInstance("Kizz.ScanBackend", 1, 0, "Backend", &backend);

    QQmlApplicationEngine engine;
    bool warned = false;
    QObject::connect(&engine, &QQmlEngine::warnings, &app, [&warned] { warned = true; });
    engine.loadFromModule("Kizz.Scan", "Main");
    if (engine.rootObjects().isEmpty())
        return 1;
    auto *window = qobject_cast<QQuickWindow *>(engine.rootObjects().constFirst());
    if (!window)
        return 1;

    // kizz-scan waits for this word. Without it, it shows the plain windows instead, so nothing may start before
    const auto open = [&backend, told = std::make_shared<bool>(false)] {
        if (*told)
            return;
        *told = true;
        std::puts("open");
        std::fflush(stdout);
        backend.begin();
    };
    QObject::connect(window, &QQuickWindow::frameSwapped, &app, open);
    QTimer::singleShot(5000, &app, open); // a window behind others may not be drawn at all

    if (parser.isSet(shot)) {
        const QString file = parser.value(shot);
        QTimer::singleShot(sample ? 900 : 4000, window, [window, file, &warned] {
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
