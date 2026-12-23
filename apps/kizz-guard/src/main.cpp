#include "watcher.h"

#include <QCoreApplication>
#include <QDBusReply>
#include <QJsonDocument>
#include <cstdio>

using namespace Qt::StringLiterals;
using namespace kizz::guard;

namespace {

enum Exit { Ok = 0, Failed = 1, Usage = 2, Protected = 3 };

constexpr auto kHelp = R"(Background Guard: watches apps that keep running after their last window closes.
It only reports, unless you set a rule for an app.

kizz-guard status [--json]             what it sees and what it would do
kizz-guard rules [--json]              your rules
kizz-guard set APP allow|ask|close     APP is an ID like com.discordapp.Discord
kizz-guard remove APP                  only report again
kizz-guard answer ID yes|no            answer a question that "status" shows
kizz-guard reset-rules                 put a broken rules file aside
kizz-guard watch                       the background part, started by kizz-guard.service
)";

void say(const QString &text, FILE *to = stdout)
{
    std::fputs((text + u'\n').toUtf8().constData(), to);
}

int fail(const QString &text, Exit code = Failed)
{
    say(text, stderr);
    return code;
}

void sayJson(const QJsonObject &o)
{
    std::fputs(QJsonDocument(o).toJson().constData(), stdout);
}

QDBusMessage ask(const QString &method, const QVariantList &arguments = {})
{
    QDBusMessage call = QDBusMessage::createMethodCall(QLatin1StringView(kService), QLatin1StringView(kPath), QLatin1StringView(kService), method);
    call.setArguments(arguments);
    call.setAutoStartService(false);
    return QDBusConnection::sessionBus().call(call, QDBus::Block, 5000);
}

int status(bool json)
{
    const QDBusReply<QString> reply = ask(u"Status"_s);
    const QJsonObject o = fullStatus(reply.isValid() ? QJsonDocument::fromJson(reply.value().toUtf8()).object() : QJsonObject(), Store().read());
    if (json) {
        sayJson(o);
        return Ok;
    }
    say(o.value("watching"_L1).toBool() ? u"Background Guard is watching."_s : u"Background Guard isn't running."_s);
    if (!o.value("rulesOk"_L1).toBool())
        say(o.value("rulesProblem"_L1).toString() + u" Nothing will be closed."_s);
    const QJsonArray apps = o.value("apps"_L1).toArray();
    for (const QJsonValue v : apps) {
        const QJsonObject a = v.toObject();
        say(u"\n%1  (%2, rule: %3)"_s.arg(a.value("name"_L1).toString(), a.value("key"_L1).toString(), a.value("rule"_L1).toString()));
        say(u"  "_s + a.value("text"_L1).toString());
        if (a.value("protected"_L1).toBool() && a.value("text"_L1) != a.value("protectedReason"_L1))
            say(u"  Never closed: "_s + a.value("protectedReason"_L1).toString());
        if (a.value("ask"_L1).isString())
            say(u"  Close it? kizz-guard answer %1 yes|no"_s.arg(a.value("ask"_L1).toString()));
    }
    return Ok;
}

int listRules(bool json)
{
    const QJsonObject all = fullStatus({}, Store().read());
    if (json) {
        QJsonObject o;
        for (const QString &key : {u"version"_s, u"rulesOk"_s, u"rulesProblem"_s, u"graceSeconds"_s, u"rules"_s})
            o.insert(key, all.value(key));
        sayJson(o);
        return Ok;
    }
    if (!all.value("rulesOk"_L1).toBool())
        return fail(all.value("rulesProblem"_L1).toString());
    const QJsonObject rules = all.value("rules"_L1).toObject();
    if (rules.isEmpty())
        say(u"No rules. Background Guard only reports."_s);
    for (auto it = rules.begin(); it != rules.end(); ++it)
        say(it.key() + u"  "_s + it.value().toString());
    return Ok;
}

int setRule(const QString &app, Rule rule)
{
    const std::string key = keyFrom(app.toStdString());
    if (key.empty())
        return fail(u"That isn't an app ID."_s, Usage);
    if (rule == Rule::Ask || rule == Rule::Close) {
        kizz::DesktopIndex index;
        index.load(kizz::DesktopIndex::systemDirs());
        const kizz::DesktopEntry *entry = index.byId(idOf(key));
        if (const Why no = protectedApp(key, entry))
            return fail(u"Background Guard never closes this app. %1"_s.arg(no.text), Protected);
        if (!entry)
            return fail(u"There is no installed app with this ID, so it could never be closed safely."_s, Protected);
    }
    QString error;
    return Store().set(key, rule, &error) ? int(Ok) : fail(error);
}

} // namespace

int main(int argc, char *argv[])
{
    QCoreApplication app(argc, argv);
    QCoreApplication::setApplicationName(u"kizz-guard"_s);
    QCoreApplication::setApplicationVersion(QStringLiteral(KIZZ_VERSION));
    const QStringList args = app.arguments().mid(1);
    const QString command = args.value(0);
    const bool json = args.value(1) == "--json"_L1;

    if (command == "watch"_L1 && args.size() == 1) {
        Watcher watcher;
        QString error;
        return watcher.start(&error) ? app.exec() : fail(error);
    }
    if (command == "status"_L1 && args.size() == (json ? 2 : 1))
        return status(json);
    if (command == "rules"_L1 && args.size() == (json ? 2 : 1))
        return listRules(json);
    if (command == "set"_L1 && args.size() == 3)
        if (const auto rule = ruleFrom(args[2]))
            return setRule(args[1], *rule);
    if (command == "remove"_L1 && args.size() == 2)
        return setRule(args[1], Rule::None);
    if (command == "answer"_L1 && args.size() == 3 && (args[2] == "yes"_L1 || args[2] == "no"_L1)) {
        const QDBusReply<bool> reply = ask(u"Answer"_s, {args[1], args[2] == "yes"_L1});
        if (!reply.isValid())
            return fail(u"Background Guard isn't running."_s);
        return reply.value() ? int(Ok) : fail(u"That question isn't open any more."_s);
    }
    if (command == "reset-rules"_L1 && args.size() == 1) {
        QString error;
        return Store().reset(&error) ? int(Ok) : fail(error);
    }
    if (command == "--version"_L1) {
        say(QCoreApplication::applicationVersion());
        return Ok;
    }
    std::fputs(kHelp, command == "--help"_L1 ? stdout : stderr);
    return command == "--help"_L1 ? Ok : Usage;
}
