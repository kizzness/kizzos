#pragma once

#include <QObject>
#include <QStringList>
#include <QTimer>
#include <QVariantList>
#include <QVariantMap>
#include <functional>

class Backend : public QObject
{
    Q_OBJECT
    Q_PROPERTY(QVariantMap s READ state NOTIFY stateChanged)
    Q_PROPERTY(QVariantList storage READ storage NOTIFY storageChanged)
    Q_PROPERTY(QString message READ message NOTIFY messageChanged)
    Q_PROPERTY(QString busy READ busy NOTIFY busyChanged)

public:
    explicit Backend(bool demo, QObject *parent = nullptr);

    QVariantMap state() const { return m_state; }
    QVariantList storage() const { return m_storage; }
    QString message() const { return m_message; }
    QString busy() const { return m_busy; }

    Q_INVOKABLE void setWifi(bool on);
    Q_INVOKABLE void setBluetooth(bool on);
    Q_INVOKABLE void setNightLight(bool on);
    Q_INVOKABLE void setVolume(int percent);
    Q_INVOKABLE void setMuted(bool muted);
    Q_INVOKABLE void setBrightness(int percent);
    // One of a fixed list of names, see backend.cpp
    Q_INVOKABLE void open(const QString &what);
    Q_INVOKABLE void refreshSystem();
    // look: an id from the list that kizz-style gave us
    Q_INVOKABLE void setLook(const QString &look, bool withWallpaper);
    Q_INVOKABLE void setLightEffects(bool on);
    Q_INVOKABLE void undoLook();
    Q_INVOKABLE void checkUpdates();
    Q_INVOKABLE void undoUpdate();
    Q_INVOKABLE void resumeUpdates();
    Q_INVOKABLE void restart();
    Q_INVOKABLE void measureStorage();
    Q_INVOKABLE void clean(const QStringList &ids);

Q_SIGNALS:
    void stateChanged();
    void storageChanged();
    void messageChanged();
    void busyChanged();

private:
    using Done = std::function<void(int code, const QByteArray &out)>;
    void run(const QString &program, const QStringList &args, Done done, int timeoutMs = 8000);
    // Runs a change, then reads the real state again so the switch never shows a wish
    void change(const QString &program, const QStringList &args, const QString &failed);
    void helper(const QString &action, const QString &busy, const QString &done, const QString &failed);
    void put(const QString &key, const QVariant &value);
    void say(const QString &message);
    void setBusy(const QString &busy);
    void refreshQuick();
    void refreshLooks();
    void refreshHealth();
    void style(const QStringList &args, const QString &busy);
    void fillDemo();

    bool m_demo;
    QVariantMap m_state;
    QVariantList m_storage;
    QString m_message, m_busy, m_display;
    int m_maxBrightness = 0;
    bool m_styling = false; // kizz-style is changing something
    bool m_checking = false, m_checkAgain = false; // the health check is running, and once more after it
    QTimer m_timer;
};
