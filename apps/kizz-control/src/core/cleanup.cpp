#include "cleanup.h"

#include <QDir>
#include <QDirIterator>
#include <QFile>
#include <QFileInfo>

using namespace Qt::StringLiterals;

namespace kizz {

QList<CleanItem> cleanItems(const QString &home)
{
    QStringList apps;
    const QDir sandbox(home + u"/.var/app"_s);
    const QStringList names = sandbox.entryList(QDir::Dirs | QDir::NoDotAndDotDot | QDir::NoSymLinks);
    for (const QString &name : names)
        apps << sandbox.filePath(name) + u"/cache"_s;
    return {
        {u"trash"_s, u"Bin"_s, u"Files you deleted. They can't be brought back after this."_s,
         {home + u"/.local/share/Trash/files"_s, home + u"/.local/share/Trash/info"_s}},
        {u"thumbnails"_s, u"Picture previews"_s, u"Made again when you open a folder."_s, {home + u"/.cache/thumbnails"_s}},
        {u"browser"_s, u"Browser cache"_s, u"Close the browser first. You stay signed in."_s, {home + u"/.cache/BraveSoftware"_s}},
        {u"apps"_s, u"App caches"_s, u"Temporary files of installed apps. Close them first."_s, apps},
    };
}

qint64 folderSize(const QString &folder)
{
    if (QFileInfo(folder).isSymLink())
        return 0;
    qint64 sum = 0;
    QDirIterator it(folder, QDir::Files | QDir::Hidden | QDir::System | QDir::NoSymLinks, QDirIterator::Subdirectories);
    while (it.hasNext()) {
        it.next();
        sum += it.fileInfo().size();
    }
    return sum;
}

int emptyFolder(const QString &folder)
{
    const QFileInfo top(folder);
    if (top.isSymLink())
        return 1;
    if (!top.isDir())
        return 0;
    int failed = 0;
    const QFileInfoList all = QDir(folder).entryInfoList(QDir::AllEntries | QDir::Hidden | QDir::System | QDir::NoDotAndDotDot);
    for (const QFileInfo &f : all) {
        const bool folderItself = f.isDir() && !f.isSymLink();
        if (!(folderItself ? QDir(f.filePath()).removeRecursively() : QFile::remove(f.filePath())))
            ++failed;
    }
    return failed;
}

} // namespace kizz
