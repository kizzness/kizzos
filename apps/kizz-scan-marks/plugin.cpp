// Shows Kizz Scan's results as small marks on files in Dolphin.
#include "marks.h"

#include <KOverlayIconPlugin>

#include <QDir>
#include <QFileSystemWatcher>
#include <QTimer>
#include <QUrl>

using namespace Qt::StringLiterals;

class KizzScanMarks : public KOverlayIconPlugin
{
    Q_PLUGIN_METADATA(IID "org.kizzos.scanmarks")
    Q_OBJECT

public:
    KizzScanMarks()
        : m_folder(marksFolder())
        , m_marks(readMarks(m_folder + u"/list"_s))
    {
        QDir().mkpath(m_folder);
        m_wait.setSingleShot(true);
        m_wait.setInterval(300);
        connect(&m_wait, &QTimer::timeout, this, &KizzScanMarks::reload);
        connect(&m_watcher, &QFileSystemWatcher::directoryChanged, &m_wait, qOverload<>(&QTimer::start));
        m_watcher.addPath(m_folder);
    }

    QStringList getOverlays(const QUrl &url) override
    {
        return url.isLocalFile() ? iconsFor(m_marks, url.toLocalFile()) : QStringList();
    }

private:
    void reload()
    {
        const Marks old = m_marks;
        m_marks = readMarks(m_folder + u"/list"_s);
        for (auto it = m_marks.cbegin(); it != m_marks.cend(); ++it)
            if (old.value(it.key()) != it.value())
                Q_EMIT overlaysChanged(QUrl::fromLocalFile(it.key()), iconsFor(m_marks, it.key()));
        for (auto it = old.cbegin(); it != old.cend(); ++it)
            if (!m_marks.contains(it.key()))
                Q_EMIT overlaysChanged(QUrl::fromLocalFile(it.key()), {});
    }

    QString m_folder;
    Marks m_marks;
    QFileSystemWatcher m_watcher;
    QTimer m_wait;
};

#include "plugin.moc"
