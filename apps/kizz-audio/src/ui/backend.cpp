#include "backend.h"

#include <QProcess>
#include <QProcessEnvironment>
#include <algorithm>
#include <memory>

using namespace Qt::StringLiterals;

namespace {

const QString kGame = QString::fromLatin1(kizz::kGameNode);
const QString kChat = QString::fromLatin1(kizz::kChatNode);

// After a reset the output is at least this loud
constexpr int kHeard = 30;

template<typename T>
bool update(T &field, const T &value)
{
    if (field == value)
        return false;
    field = value;
    return true;
}

kizz::Sound demoSound()
{
    using kizz::App;
    using kizz::Device;
    kizz::Sound s;
    s.works = true;
    s.outputs = {Device{50, u"speakers"_s, u"Built-in speakers"_s, 62, false, false},
                 Device{51, u"headset"_s, u"USB headset"_s, 45, false, true}};
    s.inputs = {Device{52, u"mic"_s, u"USB headset microphone"_s, 80, false, true}};
    s.playing = {App{u"brave"_s, u"Brave"_s, {60, 61}, 70, false, true}, App{u"game"_s, u"Roblox"_s, {62}, 100, false, true},
                 App{u"music"_s, u"Music player"_s, {63}, 35, true, false}};
    s.recording = {App{u"discord"_s, u"Discord"_s, {64}, 100, false, true}};
    return s;
}

} // namespace

Backend::Backend(bool demo, QObject *parent)
    : QObject(parent)
    , m_demo(demo)
{
    if (m_demo) {
        show(demoSound());
        return;
    }
    connect(&m_timer, &QTimer::timeout, this, &Backend::refresh);
    m_timer.start(2000);
    refresh();
}

void Backend::say(const QString &message)
{
    if (update(m_message, message))
        Q_EMIT messageChanged();
}

void Backend::setBusy(const QString &busy)
{
    if (update(m_busy, busy))
        Q_EMIT busyChanged();
}

void Backend::run(const QString &program, const QStringList &args, Done done, int timeoutMs)
{
    auto *p = new QProcess(this);
    auto env = QProcessEnvironment::systemEnvironment();
    env.insert(u"LC_ALL"_s, u"C.UTF-8"_s); // the output is read by us, not by people
    p->setProcessEnvironment(env);
    p->setStandardErrorFile(QProcess::nullDevice());
    p->setStandardInputFile(QProcess::nullDevice());
    auto told = std::make_shared<bool>(false);
    const auto finish = [p, done = std::move(done), told](int code) {
        if (*told)
            return;
        *told = true;
        const QByteArray out = code == 0 ? p->readAllStandardOutput() : QByteArray();
        p->deleteLater();
        done(code, out);
    };
    connect(p, &QProcess::finished, this, [finish](int code, QProcess::ExitStatus status) {
        finish(status == QProcess::NormalExit ? code : -1);
    });
    connect(p, &QProcess::errorOccurred, this, [finish](QProcess::ProcessError e) {
        if (e == QProcess::FailedToStart)
            finish(-1);
    });
    QTimer::singleShot(timeoutMs, p, &QProcess::kill);
    p->start(program, args);
}

void Backend::runAll(const QString &program, const QList<QStringList> &all, std::function<void(bool ok)> done)
{
    auto left = std::make_shared<qsizetype>(all.size());
    auto ok = std::make_shared<bool>(true);
    for (const QStringList &args : all) {
        run(program, args, [left, ok, done](int code, const QByteArray &) {
            *ok = *ok && code == 0;
            if (--*left == 0)
                done(*ok);
        });
    }
}

void Backend::refresh()
{
    if (m_reading) {
        m_again = true;
        return;
    }
    m_reading = true;
    run(u"pw-dump"_s, {u"--no-colors"_s}, [this](int, const QByteArray &out) {
        m_reading = false;
        show(kizz::parseSound(out));
        if (m_again) {
            m_again = false;
            refresh();
        }
    });
}

void Backend::show(const kizz::Sound &sound)
{
    QVariantMap items;
    QHash<QString, QList<int>> ids;
    QString output, input, outputName;

    const auto device = [&](const QString &key, const kizz::Device &d) {
        items.insert(key, QVariantMap{{u"label"_s, d.label}, {u"volume"_s, d.volume}, {u"muted"_s, d.muted}, {u"active"_s, true}, {u"count"_s, 1}});
        ids.insert(key, {d.id});
    };
    const auto devices = [&](const QList<kizz::Device> &list, QString &chosen) {
        QStringList keys;
        for (const kizz::Device &d : list) {
            const QString key = u"device:"_s + QString::number(d.id);
            keys << key;
            device(key, d);
            if (d.chosen)
                chosen = key;
        }
        return keys;
    };
    const auto apps = [&](const QList<kizz::App> &list, const QString &kind) {
        QStringList keys;
        for (const kizz::App &a : list) {
            const QString key = kind + a.key;
            keys << key;
            items.insert(key, QVariantMap{{u"label"_s, a.label}, {u"volume"_s, a.volume}, {u"muted"_s, a.muted}, {u"active"_s, a.active},
                                          {u"count"_s, int(a.ids.size())}});
            ids.insert(key, a.ids);
        }
        return keys;
    };

    const QStringList outputs = devices(sound.outputs, output);
    const QStringList inputs = devices(sound.inputs, input);
    const QStringList playing = apps(sound.playing, u"playing:"_s);
    const QStringList recording = apps(sound.recording, u"recording:"_s);
    const bool channels = sound.game && sound.chat;
    if (channels) {
        device(u"game"_s, *sound.game);
        device(u"chat"_s, *sound.chat);
    }
    for (const kizz::Device &d : sound.outputs)
        if (d.chosen)
            outputName = d.name;

    m_ids = ids;
    m_outputName = outputName;
    const bool first = !m_ready;
    m_ready = true;
    if (update(m_works, sound.works) || first)
        Q_EMIT worksChanged();
    // Items first: a new row looks its item up straight away
    if (update(m_items, items))
        Q_EMIT itemsChanged();
    if (update(m_outputs, outputs))
        Q_EMIT outputsChanged();
    if (update(m_inputs, inputs))
        Q_EMIT inputsChanged();
    if (update(m_playing, playing))
        Q_EMIT playingChanged();
    if (update(m_recording, recording))
        Q_EMIT recordingChanged();
    if (update(m_output, output))
        Q_EMIT outputChanged();
    if (update(m_input, input))
        Q_EMIT inputChanged();
    if (update(m_channels, channels))
        Q_EMIT channelsChanged();
}

void Backend::choose(const QString &key)
{
    if (m_demo || (!m_outputs.contains(key) && !m_inputs.contains(key)))
        return;
    run(u"wpctl"_s, {u"set-default"_s, QString::number(m_ids.value(key).constFirst())}, [this](int code, const QByteArray &) {
        say(code == 0 ? QString() : u"That device couldn't be chosen."_s);
        refresh();
    });
}

void Backend::setVolume(const QString &key, int percent)
{
    if (m_demo || !m_ids.contains(key))
        return;
    m_wanted.insert(key, std::clamp(percent, 0, 100));
    sendVolume(key);
}

// One change at a time per row, always ending on the newest value. Otherwise a slow old one could arrive last
void Backend::sendVolume(const QString &key)
{
    if (m_sending.contains(key) || !m_wanted.contains(key))
        return;
    const QString volume = QString::number(m_wanted.take(key)) + u'%';
    QList<QStringList> all;
    const QList<int> ids = m_ids.value(key);
    for (int id : ids)
        all << QStringList{u"set-volume"_s, QString::number(id), volume};
    if (all.isEmpty())
        return;
    m_sending.insert(key);
    runAll(u"wpctl"_s, all, [this, key](bool ok) {
        m_sending.remove(key);
        say(ok ? QString() : u"The volume couldn't be changed."_s);
        if (m_wanted.contains(key))
            sendVolume(key);
        else
            refresh();
    });
}

void Backend::setMuted(const QString &key, bool muted)
{
    if (m_demo || !m_ids.contains(key))
        return;
    QList<QStringList> all;
    const QList<int> ids = m_ids.value(key);
    for (int id : ids)
        all << QStringList{u"set-mute"_s, QString::number(id), muted ? u"1"_s : u"0"_s};
    runAll(u"wpctl"_s, all, [this](bool ok) {
        say(ok ? QString() : u"The sound couldn't be changed."_s);
        refresh();
    });
}

void Backend::setChannels(bool on)
{
    if (m_demo || !m_busy.isEmpty())
        return;
    say({});
    if (!on) {
        setBusy(u"Turning the channels off."_s);
        run(u"systemctl"_s, {u"--user"_s, u"stop"_s, kGame + u".service"_s, kChat + u".service"_s}, [this](int code, const QByteArray &) {
            setBusy({});
            say(code == 0 ? QString() : u"The channels couldn't be turned off."_s);
            refresh();
        });
        return;
    }
    if (m_outputName.isEmpty())
        return;
    setBusy(u"Turning the channels on."_s);
    runAll(u"systemd-run"_s, {kizz::channelArgs(kGame, u"Game"_s, m_outputName), kizz::channelArgs(kChat, u"Chat"_s, m_outputName)}, [this](bool ok) {
        setBusy({});
        say(ok ? QString() : u"The channels couldn't be turned on."_s);
        // They need a moment to appear
        QTimer::singleShot(500, this, &Backend::refresh);
    });
}

void Backend::reset()
{
    if (m_demo || !m_busy.isEmpty())
        return;
    say({});
    setBusy(u"Restarting sound."_s);
    // The first two may fail, for example when there is nothing to stop. Only the restart has to work
    run(u"systemctl"_s, {u"--user"_s, u"stop"_s, kGame + u".service"_s, kChat + u".service"_s}, [this](int, const QByteArray &) {
        // After several crashes systemd refuses to start something again until this is cleared
        run(u"systemctl"_s,
            {u"--user"_s, u"reset-failed"_s, u"pipewire.socket"_s, u"pipewire-pulse.socket"_s, u"pipewire.service"_s, u"wireplumber.service"_s,
             u"pipewire-pulse.service"_s},
            [this](int, const QByteArray &) {
                run(u"systemctl"_s,
                    {u"--user"_s, u"restart"_s, u"pipewire.service"_s, u"wireplumber.service"_s, u"pipewire-pulse.service"_s},
                    [this](int code, const QByteArray &) {
                        if (code == 0) {
                            waitForSound(20);
                            return;
                        }
                        setBusy({});
                        say(u"Sound couldn't be restarted. Restart the computer to try again."_s);
                        refresh();
                    },
                    30000);
            });
    });
}

// The restart returns before the devices are back, so look until there is an output in use
void Backend::waitForSound(int tries)
{
    run(u"pw-dump"_s, {u"--no-colors"_s}, [this, tries](int, const QByteArray &out) {
        const kizz::Sound sound = kizz::parseSound(out);
        const auto found = std::find_if(sound.outputs.cbegin(), sound.outputs.cend(), [](const kizz::Device &d) { return d.chosen; });
        if (found == sound.outputs.cend()) {
            if (tries > 1) {
                QTimer::singleShot(500, this, [this, tries] { waitForSound(tries - 1); });
                return;
            }
            setBusy({});
            say(sound.works ? u"Sound restarted, but no speakers or headphones were found."_s : u"Sound didn't come back. Restart the computer to try again."_s);
            refresh();
            return;
        }
        const QString id = QString::number(found->id);
        QList<QStringList> all{{u"set-mute"_s, id, u"0"_s}};
        if (found->volume != kizz::kNoVolume && found->volume < kHeard)
            all << QStringList{u"set-volume"_s, id, QString::number(kHeard) + u'%'};
        runAll(u"wpctl"_s, all, [this](bool ok) {
            setBusy({});
            say(ok ? u"Sound is back. If an app is still silent, close it and open it again."_s
                   : u"Sound restarted, but the output couldn't be turned on. Check its volume above."_s);
            refresh();
        });
    });
}
