#pragma once

#include "sound.h"

#include <QHash>
#include <QObject>
#include <QSet>
#include <QStringList>
#include <QTimer>
#include <QVariantMap>
#include <functional>

class Backend : public QObject
{
    Q_OBJECT
    Q_PROPERTY(bool ready READ ready NOTIFY worksChanged)
    Q_PROPERTY(bool works READ works NOTIFY worksChanged)
    // Everything with a volume, by key: {label, volume, muted, active, count}
    Q_PROPERTY(QVariantMap items READ items NOTIFY itemsChanged)
    // Lists of keys. Apart from the items, so a moving volume doesn't rebuild the rows under someone's finger
    Q_PROPERTY(QStringList outputs READ outputs NOTIFY outputsChanged)
    Q_PROPERTY(QStringList inputs READ inputs NOTIFY inputsChanged)
    Q_PROPERTY(QStringList playing READ playing NOTIFY playingChanged)
    Q_PROPERTY(QStringList recording READ recording NOTIFY recordingChanged)
    Q_PROPERTY(QString output READ output NOTIFY outputChanged)
    Q_PROPERTY(QString input READ input NOTIFY inputChanged)
    Q_PROPERTY(bool channels READ channels NOTIFY channelsChanged)
    Q_PROPERTY(QString message READ message NOTIFY messageChanged)
    Q_PROPERTY(QString busy READ busy NOTIFY busyChanged)

public:
    explicit Backend(bool demo, QObject *parent = nullptr);

    bool ready() const { return m_ready; }
    bool works() const { return m_works; }
    QVariantMap items() const { return m_items; }
    QStringList outputs() const { return m_outputs; }
    QStringList inputs() const { return m_inputs; }
    QStringList playing() const { return m_playing; }
    QStringList recording() const { return m_recording; }
    QString output() const { return m_output; }
    QString input() const { return m_input; }
    bool channels() const { return m_channels; }
    QString message() const { return m_message; }
    QString busy() const { return m_busy; }

    // All keys come from the lists above. A key that isn't in them does nothing
    Q_INVOKABLE void choose(const QString &key);
    Q_INVOKABLE void setVolume(const QString &key, int percent);
    Q_INVOKABLE void setMuted(const QString &key, bool muted);
    Q_INVOKABLE void setChannels(bool on);
    Q_INVOKABLE void reset();

Q_SIGNALS:
    void worksChanged();
    void itemsChanged();
    void outputsChanged();
    void inputsChanged();
    void playingChanged();
    void recordingChanged();
    void outputChanged();
    void inputChanged();
    void channelsChanged();
    void messageChanged();
    void busyChanged();

private:
    using Done = std::function<void(int code, const QByteArray &out)>;
    void run(const QString &program, const QStringList &args, Done done, int timeoutMs = 8000);
    // Runs all of them, then tells whether every one worked
    void runAll(const QString &program, const QList<QStringList> &all, std::function<void(bool ok)> done);
    void refresh();
    void show(const kizz::Sound &sound);
    void sendVolume(const QString &key);
    void waitForSound(int tries);
    void say(const QString &message);
    void setBusy(const QString &busy);

    bool m_demo;
    bool m_ready = false, m_works = false, m_channels = false;
    bool m_reading = false, m_again = false;
    QVariantMap m_items;
    QStringList m_outputs, m_inputs, m_playing, m_recording;
    QString m_output, m_input, m_outputName, m_message, m_busy;
    QHash<QString, QList<int>> m_ids;
    QHash<QString, int> m_wanted;
    QSet<QString> m_sending;
    QTimer m_timer;
};
