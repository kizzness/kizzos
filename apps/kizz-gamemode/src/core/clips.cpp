#include "clips.h"

using namespace Qt::StringLiterals;

namespace kizz {

ClipState parseClipState(int code, const QByteArray &out)
{
    if (code != 0)
        return {};
    const QList<QByteArray> words = out.simplified().split(' ');
    return {true, words.contains("replay"_ba), words.contains("record"_ba)};
}

QStringList startRecorderArgs()
{
    return {u"run"_s, u"--command=gsr-ui"_s, QString(kRecorder)};
}

QStringList recorderArgs(const QString &command)
{
    return {u"run"_s, u"--command=gsr-ui-cli"_s, QString(kRecorder), command};
}

QStringList listFlatpaksArgs()
{
    return {u"list"_s, u"--columns=application"_s};
}

bool hasFlatpak(const QByteArray &list, QLatin1StringView id)
{
    const QList<QByteArray> lines = list.split('\n');
    for (const QByteArray &line : lines)
        if (QLatin1StringView(line.trimmed()) == id)
            return true;
    return false;
}

QString clipProblem(int saveCode, const ClipState &state)
{
    if (!state.running)
        return u"The clip recorder isn't running. Press Win+G and open it first."_s;
    if (!state.replay)
        return u"Instant replay is off. Press Win+G to turn it on."_s;
    if (saveCode != 0)
        return u"The recorder didn't accept the request."_s;
    return {};
}

QStringList notifyArgs(const QString &title, const QString &text)
{
    const QString service = u"org.freedesktop.Notifications"_s;
    // Notify(app, replaces, icon, title, text, actions, hints, milliseconds), with no actions and no hints
    return {u"--user"_s, u"call"_s, service, u"/org/freedesktop/Notifications"_s, service, u"Notify"_s, u"susssasa{sv}i"_s,
            u"Game Mode"_s, u"0"_s, u"applications-games"_s, title, text, u"0"_s, u"0"_s, u"6000"_s};
}

} // namespace kizz
