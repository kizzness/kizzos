#pragma once

#include <QObject>
#include <QVariantMap>
#include <functional>

class QProcess;

// Asks kizz-scan and shows its answers. Every sentence comes from there
class Backend : public QObject
{
    Q_OBJECT
    Q_PROPERTY(QVariantMap page READ page NOTIFY pageChanged)
    Q_PROPERTY(QString working READ working NOTIFY workingChanged) // "", "page", "scan", "restore", "delete" or "show"
    Q_PROPERTY(bool stopping READ stopping NOTIFY workingChanged)
    Q_PROPERTY(int done READ done NOTIFY progressChanged)
    Q_PROPERTY(int total READ total NOTIFY progressChanged) // 0 while the files are being counted
    Q_PROPERTY(QString message READ message NOTIFY messageChanged)
    Q_PROPERTY(bool trouble READ trouble NOTIFY messageChanged)

public:
    // paths: percent-encoded, only passed on. demo: "" or the name of a sample page
    Backend(const QStringList &paths, const QString &demo, QObject *parent = nullptr);

    QVariantMap page() const { return m_page; }
    QString working() const { return m_working; }
    bool stopping() const { return m_stopping; }
    int done() const { return m_done; }
    int total() const { return m_total; }
    QString message() const { return m_message; }
    bool trouble() const { return m_trouble; }

    // Once the window can be seen: looks at the last results, or scans what "Scan this" was used on
    void begin();
    Q_INVOKABLE void scan(const QString &what); // "downloads", "home" or "folder"
    Q_INVOKABLE void stop();
    Q_INVOKABLE void restore(const QString &id);
    Q_INVOKABLE void remove(const QString &id);
    Q_INVOKABLE void show(const QString &file);
    Q_INVOKABLE void leave();

Q_SIGNALS:
    void pageChanged();
    void workingChanged();
    void progressChanged();
    void messageChanged();
    void finished(const QString &what, bool trouble);

private:
    void load();
    void ask(const QString &what, const QStringList &args, std::function<void(const QVariantMap &)> done);
    void act(const QString &what, const QStringList &args);
    void read(const QByteArray &line);
    void setProgress(int done, int total);
    void say(const QString &message, bool trouble);

    QStringList m_paths;
    QString m_working, m_message;
    QVariantMap m_page, m_answer;
    QProcess *m_process = nullptr;
    int m_done = 0, m_total = 0;
    bool m_stopping = false, m_trouble = false, m_demo;
};
