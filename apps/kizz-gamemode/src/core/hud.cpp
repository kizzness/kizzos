#include "hud.h"

#include <QList>
#include <QRegularExpression>
#include <QString>

using namespace Qt::StringLiterals;

namespace kizz {

namespace {

struct Line {
    QByteArray key, value;
};

// The same steps as parseConfigLine in MangoHud's config.cpp
Line parseLine(QByteArray line)
{
    const qsizetype hash = line.indexOf('#');
    if (hash >= 0)
        line.truncate(hash);
    const qsizetype equal = line.indexOf('=');
    if (equal < 0)
        return {line.trimmed(), "1"};
    return {line.left(equal).trimmed(), line.mid(equal + 1).trimmed()};
}

qsizetype lastLineWith(const QList<QByteArray> &lines, const QByteArray &key)
{
    for (qsizetype i = lines.size() - 1; i >= 0; --i)
        if (parseLine(lines[i]).key == key)
            return i;
    return -1;
}

} // namespace

std::optional<QByteArray> hudOption(const QByteArray &text, const QByteArray &key)
{
    const QList<QByteArray> lines = text.split('\n');
    const qsizetype at = lastLineWith(lines, key);
    if (at < 0)
        return std::nullopt;
    return parseLine(lines[at]).value;
}

QByteArray withHudOption(const QByteArray &text, const QByteArray &key, const QByteArray &value)
{
    const QByteArray line = key + '=' + value;
    QList<QByteArray> lines = text.split('\n');
    const qsizetype at = lastLineWith(lines, key);
    if (at >= 0) {
        lines[at] = line;
        return lines.join('\n');
    }
    QByteArray out = text;
    if (!out.isEmpty() && !out.endsWith('\n'))
        out += '\n';
    return out + line + '\n';
}

QByteArray newHudConfig()
{
    return "# Made by Game Mode. You can add your own lines, they are kept\n"
           "no_display=0\n"
           "fps_limit=0\n"
           "cpu_temp\n"
           "gpu_temp\n";
}

bool hudShown(const QByteArray &text)
{
    const auto hidden = hudOption(text, "no_display");
    return !hidden || hidden->toInt() == 0;
}

int frameCap(const QByteArray &text)
{
    const auto value = hudOption(text, "fps_limit");
    if (!value)
        return 0;
    static const QRegularExpression number(u"[0-9]+(?:\\.[0-9]+)?"_s);
    const auto m = number.match(QString::fromLatin1(*value));
    return m.hasMatch() ? qRound(m.captured(0).toDouble()) : 0;
}

bool isKnownCap(int fps)
{
    return fps == 0 || fps == 30 || fps == 60 || fps == 120 || fps == 144;
}

} // namespace kizz
