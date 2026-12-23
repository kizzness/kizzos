#pragma once

#include <QObject>
#include <QVariantMap>
#include <functional>

// Asks kizz-history and shows its answers. Every sentence comes from there
class Backend : public QObject
{
    Q_OBJECT
    Q_PROPERTY(QVariantMap page READ page NOTIFY pageChanged)
    Q_PROPERTY(QString working READ working NOTIFY workingChanged) // "", "list", "open" or "restore"
    Q_PROPERTY(QString message READ message NOTIFY messageChanged)
    Q_PROPERTY(bool trouble READ trouble NOTIFY messageChanged)

public:
    // what: "earlier" or "deleted". path: percent-encoded, only passed on
    Backend(const QString &what, const QString &path, bool demo, QObject *parent = nullptr);

    QVariantMap page() const { return m_page; }
    QString working() const { return m_working; }
    QString message() const { return m_message; }
    bool trouble() const { return m_trouble; }

    Q_INVOKABLE void load();
    Q_INVOKABLE void openCopy(const QString &file, const QString &id);
    Q_INVOKABLE void restore(const QString &file, const QString &id);
    Q_INVOKABLE void leave();

Q_SIGNALS:
    void pageChanged();
    void workingChanged();
    void messageChanged();
    void restored(bool trouble);

private:
    void ask(const QString &what, const QStringList &args, std::function<void(const QVariantMap &)> done);
    void say(const QString &message, bool trouble);
    void setWorking(const QString &working);

    QString m_what, m_path, m_working, m_message;
    QVariantMap m_page;
    bool m_trouble = false;
    bool m_demo;
};
