// Storage cleanup. Only the fixed places listed here can ever be emptied, all inside the user's own folder.
#pragma once

#include <QList>
#include <QString>
#include <QStringList>

namespace kizz {

struct CleanItem {
    QString id, name, note;
    QStringList folders; // emptied, not removed
};

QList<CleanItem> cleanItems(const QString &home);
qint64 folderSize(const QString &folder);
// Returns how many things couldn't be removed. Links are removed, never followed
int emptyFolder(const QString &folder);

} // namespace kizz
