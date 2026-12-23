#include "runner.h"

#include <QProcess>
#include <QProcessEnvironment>
#include <QTimer>
#include <memory>

using namespace Qt::StringLiterals;

void Runner::run(const QString &program, const QStringList &args, Done done, int timeoutMs)
{
    auto *p = new QProcess(this);
    auto env = QProcessEnvironment::systemEnvironment();
    env.insert(u"LC_ALL"_s, u"C.UTF-8"_s); // the output is read by us, not by people
    p->setProcessEnvironment(env);
    p->setStandardErrorFile(QProcess::nullDevice());
    p->setStandardInputFile(QProcess::nullDevice());
    auto told = std::make_shared<bool>(false);
    const auto finish = [p, done = std::move(done), told](int code) {
        if (*told)
            return;
        *told = true;
        const QByteArray out = code == 0 ? p->readAllStandardOutput() : QByteArray();
        p->deleteLater();
        done(code, out);
    };
    connect(p, &QProcess::finished, this, [finish](int code, QProcess::ExitStatus status) {
        finish(status == QProcess::NormalExit ? code : -1);
    });
    connect(p, &QProcess::errorOccurred, this, [finish](QProcess::ProcessError e) {
        if (e == QProcess::FailedToStart)
            finish(-1);
    });
    QTimer::singleShot(timeoutMs, p, &QProcess::kill);
    p->start(program, args);
}
