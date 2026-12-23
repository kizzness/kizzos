#pragma once

#include "runner.h"

#include <QObject>
#include <QVariantMap>

class Backend : public QObject
{
    Q_OBJECT
    Q_PROPERTY(QVariantMap s READ state NOTIFY stateChanged)
    Q_PROPERTY(QString message READ message NOTIFY messageChanged)
    Q_PROPERTY(QString launchOption READ launchOption CONSTANT)

public:
    explicit Backend(bool demo, QObject *parent = nullptr);

    QVariantMap state() const { return m_state; }
    QString message() const { return m_message; }
    QString launchOption() const;

    // Reads everything again. There is no timer, so the open window costs nothing while a game runs
    Q_INVOKABLE void refresh();
    Q_INVOKABLE void setProfile(const QString &id);
    Q_INVOKABLE void openRecorder();
    Q_INVOKABLE void setReplay(bool on);
    Q_INVOKABLE void saveReplay();
    Q_INVOKABLE void setHud(bool on);
    Q_INVOKABLE void setCap(int fps);
    Q_INVOKABLE void copyLaunchOption();

Q_SIGNALS:
    void stateChanged();
    void messageChanged();

private:
    void put(const QString &key, const QVariant &value);
    void say(const QString &message);
    void readPower();
    void readHud();
    void readClips();
    void changeHud(const QByteArray &key, const QByteArray &value);
    void fillDemo();

    bool m_demo;
    bool m_readingFlatpaks = false, m_starting = false;
    Runner m_runner;
    QVariantMap m_state;
    QString m_message;
};
