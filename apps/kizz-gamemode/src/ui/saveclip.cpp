#include "saveclip.h"

#include "clips.h"
#include "runner.h"

#include <QCoreApplication>
#include <QTimer>

using namespace Qt::StringLiterals;

int saveClip(int argc, char *argv[])
{
    QCoreApplication app(argc, argv);
    Runner runner;
    QTimer::singleShot(0, &runner, [&runner] {
        // Save first, ask questions later: every moment of waiting is cut from the start of the clip
        runner.run(u"flatpak"_s, kizz::recorderArgs(u"replay-save"_s), [&runner](int saved, const QByteArray &) {
            runner.run(u"flatpak"_s, kizz::recorderArgs(u"recording-status"_s), [&runner, saved](int code, const QByteArray &out) {
                const QString problem = kizz::clipProblem(saved, kizz::parseClipState(code, out));
                if (problem.isEmpty()) {
                    QCoreApplication::exit(0); // the recorder shows its own message
                    return;
                }
                runner.run(u"busctl"_s, kizz::notifyArgs(u"No clip saved"_s, problem), [](int, const QByteArray &) {
                    QCoreApplication::exit(1);
                });
            });
        });
    });
    return app.exec();
}
