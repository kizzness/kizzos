#include "marks.h"

#include <QDateTime>
#include <QFile>
#include <QFileInfo>
#include <QStandardPaths>

using namespace Qt::StringLiterals;

QString marksFolder()
{
    return QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + u"/kizz-scan/marks"_s;
}

Marks readMarks(const QString &file)
{
    Marks marks;
    QFile f(file);
    if (!f.open(QIODevice::ReadOnly))
        return marks;
    // One per line: result, size, time, percent-encoded path
    while (!f.atEnd()) {
        const QList<QByteArray> part = f.readLine().trimmed().split(' ');
        if (part.size() != 4)
            continue;
        bool sizeOk = false, timeOk = false;
        const Mark mark{part[0], part[1].toLongLong(&sizeOk), part[2].toLongLong(&timeOk)};
        if (sizeOk && timeOk)
            marks.insert(QFile::decodeName(QByteArray::fromPercentEncoding(part[3])), mark);
    }
    return marks;
}

QStringList iconsFor(const Marks &marks, const QString &path)
{
    const auto it = marks.constFind(path);
    if (it == marks.cend())
        return {};
    const QFileInfo now(path);
    if (now.size() != it->size || now.lastModified().toMSecsSinceEpoch() != it->changed)
        return {};
    if (it->result == "danger")
        return {u"emblem-error"_s};
    if (it->result == "careful")
        return {u"emblem-warning"_s};
    if (it->result == "clean")
        return {u"emblem-success"_s};
    return {};
}
