#include "backend.h"

#include <QCoreApplication>
#include <QJsonDocument>
#include <QJsonObject>
#include <QProcess>
#include <memory>
#include <utility>

using namespace Qt::StringLiterals;

namespace {

QVariantMap demoItem(const QString &name, const QString &place, bool aside)
{
    return {{u"id"_s, aside ? u"0123abcd"_s : QString()}, {u"file"_s, aside ? QString() : u"/demo"_s}, {u"name"_s, name}, {u"place"_s, place},
            {u"result"_s, u"danger"_s}, {u"word"_s, u"Dangerous"_s}, {u"why"_s, u"It matches a known threat (Sample.Test)."_s},
            {u"done"_s, aside ? u"Set aside, so it can't be opened by accident."_s
                              : u"Left where it is, because a wrong alarm could break something you need."_s},
            {u"advice"_s, aside ? u"If you don't know this file, delete it. Put it back only if you're sure it's fine."_s
                                : u"Don't open it if you don't know it. You can show it in its folder and delete it there."_s},
            {u"askRestore"_s, aside ? u"Put it back?"_s : QString()}, {u"askDelete"_s, aside ? u"Delete it?"_s : QString()}, {u"lost"_s, false}};
}

QVariantMap demoPage(const QString &name)
{
    QVariantMap page{{u"heading"_s, u"Nothing bad was found"_s}, {u"items"_s, QVariantList()},
                     {u"text"_s, u"Last scan: 23 Dec 21:40. Looks clean. Nothing bad found in 48210 files."_s},
                     {u"notes"_s, QStringList{u"Threat list: updated today."_s}}};
    if (name == u"found"_s) {
        page[u"heading"_s] = u"A dangerous file is still here"_s;
        page[u"text"_s] = u"Last scan: 23 Dec 21:40. 2 dangerous, 0 to be careful with, 48208 look clean."_s;
        page[u"items"_s] = QVariantList{demoItem(u"Free game coins <b>setup</b>.exe"_s, u"Home/Downloads"_s, true),
                                        demoItem(u"A very long name of a plugin that somebody sent.rbxm"_s, u"Home/Projects/Old things"_s, false)};
    }
    return page;
}

} // namespace

Backend::Backend(const QStringList &paths, const QString &demo, QObject *parent)
    : QObject(parent)
    , m_paths(paths)
    , m_demo(!demo.isEmpty())
{
    if (!m_demo)
        return;
    m_page = demoPage(demo);
    if (demo == u"scanning"_s) {
        m_working = u"scan"_s;
        m_done = 1200;
        m_total = 48210;
    }
}

void Backend::begin()
{
    if (m_paths.isEmpty())
        load();
    else
        act(u"scan"_s, QStringList{u"paths"_s} + m_paths);
}

void Backend::load()
{
    ask(u"page"_s, {}, [this](const QVariantMap &answer) {
        m_page = answer;
        Q_EMIT pageChanged();
    });
}

void Backend::scan(const QString &what)
{
    act(u"scan"_s, {what});
}

void Backend::stop()
{
    if (m_working != u"scan"_s || !m_process || m_stopping)
        return;
    m_stopping = true;
    Q_EMIT workingChanged();
    m_process->terminate();
}

void Backend::restore(const QString &id)
{
    act(u"restore"_s, {id});
}

void Backend::remove(const QString &id)
{
    act(u"delete"_s, {id});
}

void Backend::show(const QString &file)
{
    act(u"show"_s, {file});
}

void Backend::leave()
{
    QCoreApplication::exit(0);
}

void Backend::act(const QString &what, const QStringList &args)
{
    if (m_demo || !m_working.isEmpty())
        return;
    say(QString(), false);
    ask(what, args, [this, what](const QVariantMap &answer) {
        const QString error = answer.value(u"error"_s).toString();
        const bool trouble = !error.isEmpty() || answer.value(u"trouble"_s).toBool();
        say(error.isEmpty() ? answer.value(u"text"_s).toString() : error, trouble);
        Q_EMIT finished(what, trouble);
        // Also after an error: the list may be older than what is really there
        if (what != u"show"_s)
            load();
    });
}

void Backend::ask(const QString &what, const QStringList &args, std::function<void(const QVariantMap &)> done)
{
    if (m_demo || !m_working.isEmpty())
        return;
    m_working = what;
    m_answer.clear();
    setProgress(0, 0);
    Q_EMIT workingChanged();
    auto *p = m_process = new QProcess(this);
    p->setStandardErrorFile(QProcess::nullDevice());
    p->setStandardInputFile(QProcess::nullDevice());
    const auto readLines = [this, p] {
        while (p->canReadLine())
            read(p->readLine());
    };
    const auto finish = [this, p, readLines, done = std::move(done), told = std::make_shared<bool>(false)] {
        if (*told)
            return;
        *told = true;
        readLines();
        read(p->readAll());
        QVariantMap answer = std::exchange(m_answer, {});
        if (answer.isEmpty())
            answer[u"error"_s] = m_stopping ? u"The scan was stopped before it finished."_s : u"Kizz Scan stopped unexpectedly."_s;
        p->deleteLater();
        m_process = nullptr;
        m_stopping = false;
        m_working.clear();
        Q_EMIT workingChanged();
        done(answer);
    };
    connect(p, &QProcess::readyReadStandardOutput, this, readLines);
    connect(p, &QProcess::finished, this, finish);
    connect(p, &QProcess::errorOccurred, this, [finish](QProcess::ProcessError e) {
        if (e == QProcess::FailedToStart)
            finish();
    });
    // The arguments go straight to the program. No shell ever sees them
    p->start(u"kizz-scan"_s, QStringList{u"for-window"_s, what} + args);
}

void Backend::read(const QByteArray &line)
{
    const QVariantMap said = QJsonDocument::fromJson(line).object().toVariantMap();
    if (said.contains(u"done"_s))
        setProgress(said.value(u"done"_s).toInt(), said.value(u"total"_s).toInt());
    else if (!said.isEmpty())
        m_answer = said;
}

void Backend::setProgress(int done, int total)
{
    if (m_done == done && m_total == total)
        return;
    m_done = done;
    m_total = total;
    Q_EMIT progressChanged();
}

void Backend::say(const QString &message, bool trouble)
{
    if (m_message == message && m_trouble == trouble)
        return;
    m_message = message;
    m_trouble = trouble;
    Q_EMIT messageChanged();
}
