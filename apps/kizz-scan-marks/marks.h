// Reads the list of results that Kizz Scan leaves behind. It never scans anything itself.
#pragma once

#include <QByteArray>
#include <QHash>
#include <QString>
#include <QStringList>

struct Mark {
    QByteArray result; // clean, careful or danger
    qint64 size = 0;
    qint64 changed = 0; // milliseconds
    bool operator==(const Mark &) const = default;
};

using Marks = QHash<QString, Mark>;

QString marksFolder();
Marks readMarks(const QString &file);
// The icon to put on a file. None if it isn't listed or changed since it was scanned
QStringList iconsFor(const Marks &marks, const QString &path);
