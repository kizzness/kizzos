#include "backend.h"

#include <QCoreApplication>
#include <QJsonDocument>
#include <QJsonObject>
#include <QProcess>
#include <memory>
#include <utility>

using namespace Qt::StringLiterals;

namespace {

QVariantMap demoItem(const QString &name, const QString &when, const QString &size)
{
    return {{u"file"_s, name}, {u"id"_s, when}, {u"name"_s, name}, {u"when"_s, when}, {u"size"_s, size}};
}

QVariantMap demoPage(const QString &what)
{
    QVariantMap page{{u"notes"_s, QStringList{u"These are on this same drive, so if the drive breaks, they're gone too."_s}},
                     {u"empty"_s, QString()}, {u"exists"_s, what != u"deleted"_s}, {u"byName"_s, what == u"deleted"_s}};
    if (what == u"deleted"_s) {
        page[u"heading"_s] = u"Documents"_s;
        page[u"text"_s] = u"Deleted, moved or renamed. The time is when it was last seen here."_s;
        page[u"items"_s] = QVariantList{demoItem(u"Shopping list.txt"_s, u"Today 14:00"_s, u"420 bytes"_s),
                                        demoItem(u"Holiday pictures"_s, u"Yesterday 19:00"_s, u"Folder"_s),
                                        demoItem(u"A very long name of a letter that somebody wrote.odt"_s, u"Friday 09:00"_s, u"38 KB"_s)};
        return page;
    }
    page[u"heading"_s] = u"Game ideas.txt"_s;
    page[u"text"_s] = u"How it was before."_s;
    if (what == u"empty"_s) {
        page[u"items"_s] = QVariantList();
        page[u"empty"_s] = u"There is no other version of “Game ideas.txt”.\n\nFile History last looked today at 14:00, and only keeps what it sees about once an hour."_s;
        return page;
    }
    QVariantList items;
    const QList<std::pair<QString, QString>> versions{{u"Today 14:00"_s, u"2.4 KB"_s}, {u"Today 11:00"_s, u"2.1 KB"_s},
                                                  {u"Yesterday 20:00"_s, u"1.8 KB"_s}, {u"Friday 17:00"_s, u"1.8 KB"_s},
                                                  {u"2 December 09:00"_s, u"640 bytes"_s}};
    for (const auto &[when, size] : versions)
        items.append(demoItem(u"Game ideas.txt"_s, when, size));
    page[u"items"_s] = items;
    return page;
}

} // namespace

Backend::Backend(const QString &what, const QString &path, bool demo, QObject *parent)
    : QObject(parent)
    , m_what(what)
    , m_path(path)
    , m_demo(demo)
{
    if (m_demo)
        m_page = demoPage(what);
    else
        load();
}

void Backend::load()
{
    ask(m_what, {m_path}, [this](const QVariantMap &answer) {
        // After restoring, a list that can't be read again mustn't hide that it worked
        if (answer.contains(u"error"_s) && !m_page.isEmpty())
            return;
        m_page = answer;
        Q_EMIT pageChanged();
    });
}

void Backend::openCopy(const QString &file, const QString &id)
{
    ask(u"open"_s, {file, id}, [this](const QVariantMap &answer) {
        const QString error = answer.value(u"error"_s).toString();
        say(error.isEmpty() ? answer.value(u"text"_s).toString() : error, !error.isEmpty());
    });
}

void Backend::restore(const QString &file, const QString &id)
{
    ask(u"restore"_s, {file, id}, [this](const QVariantMap &answer) {
        const QString error = answer.value(u"error"_s).toString();
        const bool trouble = !error.isEmpty() || answer.value(u"trouble"_s).toBool();
        say(error.isEmpty() ? answer.value(u"text"_s).toString() : error, trouble);
        Q_EMIT restored(trouble);
        if (error.isEmpty())
            load();
    });
}

void Backend::leave()
{
    QCoreApplication::exit(0);
}

void Backend::ask(const QString &what, const QStringList &args, std::function<void(const QVariantMap &)> done)
{
    if (m_demo || !m_working.isEmpty())
        return;
    setWorking(what == m_what ? u"list"_s : what);
    if (what != m_what)
        say(QString(), false);
    auto *p = new QProcess(this);
    p->setStandardErrorFile(QProcess::nullDevice());
    p->setStandardInputFile(QProcess::nullDevice());
    const auto finish = [this, p, done = std::move(done), told = std::make_shared<bool>(false)] {
        if (*told)
            return;
        *told = true;
        QVariantMap answer = QJsonDocument::fromJson(p->readAllStandardOutput()).object().toVariantMap();
        if (answer.isEmpty())
            answer[u"error"_s] = u"File History stopped unexpectedly."_s;
        p->deleteLater();
        setWorking(QString());
        done(answer);
    };
    connect(p, &QProcess::finished, this, finish);
    connect(p, &QProcess::errorOccurred, this, [finish](QProcess::ProcessError e) {
        if (e == QProcess::FailedToStart)
            finish();
    });
    p->start(u"kizz-history"_s, QStringList{u"for-window"_s, what} + args);
}

void Backend::say(const QString &message, bool trouble)
{
    if (m_message == message && m_trouble == trouble)
        return;
    m_message = message;
    m_trouble = trouble;
    Q_EMIT messageChanged();
}

void Backend::setWorking(const QString &working)
{
    if (m_working == working)
        return;
    m_working = working;
    Q_EMIT workingChanged();
}
