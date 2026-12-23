#include "backend.h"

#include "clips.h"
#include "hud.h"
#include "power.h"

#include <QClipboard>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QGuiApplication>
#include <QProcess>
#include <QSaveFile>
#include <QStandardPaths>
#include <QTimer>
#include <optional>

using namespace Qt::StringLiterals;

namespace {

// Time for the recorder to start, or to act on a request, before we look again
constexpr int kSettleMs = 3000;

QString hudPath()
{
    return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + u"/MangoHud/MangoHud.conf"_s;
}

// Nothing if the file is missing or can't be read. changeHud tells the two apart, so it never writes over yours
std::optional<QByteArray> readFile(const QString &path)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly))
        return std::nullopt;
    return file.readAll();
}

QVariantList profileButtons(const QStringList &ids)
{
    QVariantList list;
    for (const QString &id : ids)
        list << QVariantMap{{u"id"_s, id}, {u"name"_s, kizz::profileName(id)}};
    return list;
}

} // namespace

Backend::Backend(bool demo, QObject *parent)
    : QObject(parent)
    , m_demo(demo)
{
    if (m_demo)
        fillDemo();
    else
        refresh();
}

QString Backend::launchOption() const
{
    return u"mangohud %command%"_s;
}

void Backend::put(const QString &key, const QVariant &value)
{
    if (m_state.contains(key) && m_state.value(key) == value)
        return;
    m_state.insert(key, value);
    Q_EMIT stateChanged();
}

void Backend::say(const QString &message)
{
    if (m_message == message)
        return;
    m_message = message;
    Q_EMIT messageChanged();
}

void Backend::refresh()
{
    if (m_demo)
        return;
    readPower();
    readHud();
    readClips();
}

void Backend::readPower()
{
    m_runner.run(u"busctl"_s, kizz::getPowerArgs(u"Profiles"_s), [this](int, const QByteArray &out) {
        const QStringList profiles = kizz::parseProfiles(out);
        put(u"profiles"_s, profileButtons(profiles));
        put(u"powerNote"_s, kizz::powerNote(profiles));
    });
    m_runner.run(u"busctl"_s, kizz::getPowerArgs(u"ActiveProfile"_s), [this](int, const QByteArray &out) {
        put(u"profile"_s, kizz::parseActiveProfile(out));
    });
}

void Backend::setProfile(const QString &id)
{
    if (m_demo)
        return;
    bool offered = false;
    const QVariantList profiles = m_state.value(u"profiles"_s).toList();
    for (const QVariant &p : profiles)
        offered = offered || p.toMap().value(u"id"_s).toString() == id;
    if (!offered)
        return;
    m_runner.run(u"busctl"_s, kizz::setPowerArgs(id), [this](int code, const QByteArray &) {
        say(code == 0 ? QString() : u"The power setting couldn't be changed."_s);
        readPower();
    });
}

void Backend::readHud()
{
    put(u"hudNative"_s, !QStandardPaths::findExecutable(u"mangohud"_s).isEmpty());
    const auto text = readFile(hudPath());
    put(u"hudReady"_s, text.has_value());
    put(u"hud"_s, text && kizz::hudShown(*text));
    put(u"cap"_s, text ? kizz::frameCap(*text) : 0);
}

void Backend::changeHud(const QByteArray &key, const QByteArray &value)
{
    const QString path = hudPath();
    const bool isNew = !QFileInfo::exists(path);
    std::optional<QByteArray> text = readFile(path);
    if (isNew)
        // Someone who only picks a frame cap didn't ask for the overlay
        text = kizz::withHudOption(kizz::newHudConfig(), "no_display", "1");

    bool saved = false;
    if (text && QDir().mkpath(QFileInfo(path).path())) {
        // Replaces the file in one step, so a running game never reads half of it
        QSaveFile file(path);
        const QByteArray out = kizz::withHudOption(*text, key, value);
        saved = file.open(QIODevice::WriteOnly) && file.write(out) == out.size() && file.commit();
    }
    if (!saved)
        say(u"The overlay settings couldn't be saved."_s);
    else
        say(isNew ? u"Saved. Close and reopen Steam and your game once, so they find the new settings."_s : QString());
    readHud();
}

void Backend::setHud(bool on)
{
    if (!m_demo)
        changeHud("no_display", on ? "0" : "1");
}

void Backend::setCap(int fps)
{
    if (!m_demo && kizz::isKnownCap(fps))
        changeHud("fps_limit", QByteArray::number(fps));
}

void Backend::copyLaunchOption()
{
    if (m_demo)
        return;
    QGuiApplication::clipboard()->setText(launchOption());
    say(u"Copied. In Steam: right-click the game, Properties, Launch Options, paste."_s);
}

void Backend::readClips()
{
    if (m_readingFlatpaks)
        return;
    m_readingFlatpaks = true;
    m_runner.run(u"flatpak"_s, kizz::listFlatpaksArgs(), [this](int, const QByteArray &list) {
        put(u"hudFlatpak"_s, kizz::hasFlatpak(list, kizz::kFlatpakHud));
        put(u"steamFlatpak"_s, kizz::hasFlatpak(list, kizz::kSteam));
        const bool recorder = kizz::hasFlatpak(list, kizz::kRecorder);
        put(u"clips"_s, recorder);
        put(u"checked"_s, true);
        if (!recorder) {
            m_readingFlatpaks = false;
            return;
        }
        m_runner.run(u"flatpak"_s, kizz::recorderArgs(u"recording-status"_s), [this](int code, const QByteArray &out) {
            m_readingFlatpaks = false;
            const kizz::ClipState state = kizz::parseClipState(code, out);
            put(u"clipsRunning"_s, state.running);
            put(u"replay"_s, state.replay);
            put(u"record"_s, state.record);
        });
    });
}

void Backend::openRecorder()
{
    if (m_demo || m_starting)
        return;
    const auto show = [this] {
        m_runner.run(u"flatpak"_s, kizz::recorderArgs(u"toggle-show"_s), [this](int code, const QByteArray &) {
            m_starting = false;
            say(code == 0 ? QString() : u"The recorder isn't answering yet. Wait a moment and press Open again."_s);
            readClips();
        });
    };
    m_starting = true;
    if (m_state.value(u"clipsRunning"_s).toBool()) {
        show();
        return;
    }
    // The first start only puts it in the background, so its window has to be asked for afterwards
    if (!QProcess::startDetached(u"flatpak"_s, kizz::startRecorderArgs())) {
        m_starting = false;
        say(u"The recorder couldn't be started."_s);
        return;
    }
    say(u"Starting the recorder."_s);
    QTimer::singleShot(kSettleMs, this, show);
}

void Backend::setReplay(bool on)
{
    if (m_demo)
        return;
    m_runner.run(u"flatpak"_s, kizz::recorderArgs(on ? u"start-replay"_s : u"stop-replay"_s), [this, on](int code, const QByteArray &) {
        if (code != 0)
            say(u"The recorder didn't accept the request."_s);
        else
            say(on ? u"Asked the recorder to start. It may ask for your password first."_s : QString());
        // The answer only means the request arrived, so look at the real state a little later
        QTimer::singleShot(kSettleMs, this, &Backend::readClips);
    });
}

void Backend::saveReplay()
{
    if (m_demo)
        return;
    m_runner.run(u"flatpak"_s, kizz::recorderArgs(u"replay-save"_s), [this](int code, const QByteArray &) {
        say(code == 0 ? u"Asked the recorder to save. It shows its own message when the clip is ready."_s
                      : u"The recorder didn't accept the request."_s);
        readClips();
    });
}

void Backend::fillDemo()
{
    const QStringList profiles{u"power-saver"_s, u"balanced"_s, u"performance"_s};
    m_state = {
        {u"profiles"_s, profileButtons(profiles)}, {u"powerNote"_s, kizz::powerNote(profiles)},
        {u"profile"_s, u"performance"_s}, {u"checked"_s, true}, {u"clips"_s, true}, {u"clipsRunning"_s, true},
        {u"replay"_s, true}, {u"record"_s, false}, {u"hudNative"_s, true}, {u"hudFlatpak"_s, true}, {u"steamFlatpak"_s, true},
        {u"hudReady"_s, true}, {u"hud"_s, true}, {u"cap"_s, 60},
    };
}
