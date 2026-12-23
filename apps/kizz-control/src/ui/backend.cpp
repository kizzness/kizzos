#include "backend.h"

#include "care.h"
#include "parse.h"

#include <QFileInfo>
#include <QHash>
#include <QProcess>
#include <QProcessEnvironment>
#include <algorithm>
#include <memory>
#include <utility>

using namespace Qt::StringLiterals;

namespace {

const QString kPaused = u"/var/lib/kizzos/updates-paused"_s;
const QString kBrightService = u"org.kde.ScreenBrightness"_s;
const QString kBrightPath = u"/org/kde/ScreenBrightness"_s;

QStringList getProperty(const QString &service, const QString &path, const QString &interface, const QString &name)
{
    return {u"--user"_s, u"--json=short"_s, u"get-property"_s, service, path, interface, name};
}

} // namespace

Backend::Backend(bool demo, QObject *parent)
    : QObject(parent)
    , m_demo(demo)
{
    if (m_demo) {
        fillDemo();
        return;
    }
    connect(&m_timer, &QTimer::timeout, this, &Backend::refreshQuick);
    m_timer.start(5000);
    refreshQuick();
    refreshSystem();
}

void Backend::put(const QString &key, const QVariant &value)
{
    if (m_state.value(key) == value && m_state.contains(key))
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

void Backend::setBusy(const QString &busy)
{
    if (m_busy == busy)
        return;
    m_busy = busy;
    Q_EMIT busyChanged();
}

void Backend::run(const QString &program, const QStringList &args, Done done, int timeoutMs)
{
    // Admin jobs have no time limit. They aren't ours to stop, so closing the window lets them finish on their own
    const bool admin = timeoutMs <= 0;
    auto *p = new QProcess(admin ? nullptr : this);
    if (admin)
        p->setStandardOutputFile(QProcess::nullDevice());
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
    if (!admin)
        QTimer::singleShot(timeoutMs, p, &QProcess::kill);
    p->start(program, args);
}

void Backend::change(const QString &program, const QStringList &args, const QString &failed)
{
    if (m_demo)
        return;
    run(program, args, [this, failed](int code, const QByteArray &) {
        say(code == 0 ? QString() : failed);
        refreshQuick();
    });
}

void Backend::refreshQuick()
{
    run(u"nmcli"_s, {u"-t"_s, u"-f"_s, u"TYPE,STATE,CONNECTION"_s, u"device"_s}, [this](int, const QByteArray &out) {
        const QVariantMap wifi = kizz::parseWifi(QString::fromUtf8(out));
        put(u"wifiPresent"_s, wifi.value(u"present"_s));
        put(u"network"_s, wifi.value(u"network"_s));
    });
    run(u"nmcli"_s, {u"-t"_s, u"-f"_s, u"WIFI"_s, u"radio"_s}, [this](int, const QByteArray &out) {
        put(u"wifi"_s, out.trimmed() == "enabled");
    });
    run(u"nmcli"_s, {u"-t"_s, u"-f"_s, u"NAME,TYPE"_s, u"connection"_s, u"show"_s, u"--active"_s}, [this](int, const QByteArray &out) {
        put(u"vpn"_s, kizz::parseVpn(QString::fromUtf8(out)));
    });
    run(u"bluetoothctl"_s, {u"show"_s}, [this](int code, const QByteArray &out) {
        put(u"bluetoothPresent"_s, code == 0 && out.contains("Powered:"));
        put(u"bluetooth"_s, out.contains("Powered: yes"));
    }, 3000);
    run(u"wpctl"_s, {u"get-volume"_s, u"@DEFAULT_AUDIO_SINK@"_s}, [this](int, const QByteArray &out) {
        const auto v = kizz::parseVolume(QString::fromUtf8(out));
        put(u"soundPresent"_s, v.has_value());
        if (v) {
            put(u"volume"_s, std::min(v->percent, 100));
            put(u"muted"_s, v->muted);
        }
    });
    run(u"busctl"_s, getProperty(u"org.kde.KWin"_s, u"/org/kde/KWin/NightLight"_s, u"org.kde.KWin.NightLight"_s, u"enabled"_s),
        [this](int code, const QByteArray &out) {
            put(u"nightPresent"_s, code == 0);
            put(u"night"_s, kizz::parseBusValue(out).toBool());
        });
    run(u"busctl"_s, getProperty(kBrightService, kBrightPath, kBrightService, u"DisplaysDBusNames"_s),
        [this](int, const QByteArray &out) {
            const QStringList displays = kizz::parseBusValue(out).toStringList();
            put(u"brightPresent"_s, !displays.isEmpty());
            if (displays.isEmpty())
                return;
            m_display = displays.constFirst();
            const QString path = kBrightPath + u'/' + m_display, face = kBrightService + u".Display"_s;
            run(u"busctl"_s, getProperty(kBrightService, path, face, u"MaxBrightness"_s), [this, path, face](int, const QByteArray &most) {
                m_maxBrightness = kizz::parseBusValue(most).toInt();
                if (m_maxBrightness <= 0)
                    return;
                run(u"busctl"_s, getProperty(kBrightService, path, face, u"Brightness"_s), [this](int code, const QByteArray &now) {
                    if (code == 0)
                        put(u"brightness"_s, qRound(100.0 * kizz::parseBusValue(now).toInt() / m_maxBrightness));
                });
            });
        });
}

void Backend::refreshSystem()
{
    if (m_demo)
        return;
    put(u"paused"_s, QFileInfo::exists(kPaused));
    run(u"rpm-ostree"_s, {u"status"_s, u"--json"_s}, [this](int, const QByteArray &out) {
        put(u"system"_s, kizz::parseSystem(out));
    }, 20000);
    run(u"systemctl"_s, {u"show"_s, u"kizzos-update.service"_s, u"--value"_s, u"-p"_s, u"ExecMainExitTimestamp"_s},
        [this](int, const QByteArray &out) {
            put(u"checked"_s, QString::fromUtf8(out.trimmed()));
        });
    run(u"kizz-scan"_s, {u"status"_s, u"--short"_s}, [this](int code, const QByteArray &out) {
        put(u"scan"_s, code == 0 ? QString::fromUtf8(out.trimmed()) : u"Kizz Scan isn't available."_s);
    });
    refreshLooks();
    refreshHealth();
}

void Backend::refreshHealth()
{
    if (m_checking) {
        m_checkAgain = true; // something changed after this check began
        return;
    }
    m_checking = true;
    run(u"kizz-care"_s, {u"health"_s, u"--json"_s}, [this](int, const QByteArray &out) {
        put(u"health"_s, kizz::parseHealth(out));
        m_checking = false;
        if (std::exchange(m_checkAgain, false))
            refreshHealth();
    }, 180000); // it gives every program it asks up to 20 seconds
}

void Backend::refreshLooks()
{
    if (m_demo || m_styling)
        return;
    run(u"kizz-style"_s, {u"list"_s, u"--json"_s}, [this](int, const QByteArray &out) {
        if (!m_styling) // otherwise this is already out of date
            put(u"looks"_s, kizz::parseLooks(out));
    }, 45000); // it waits up to 40 seconds for a busy desktop
}

void Backend::style(const QStringList &args, const QString &busy)
{
    if (m_demo || !m_busy.isEmpty())
        return;
    if (m_styling) {
        say(u"The last change is still running. Try again in a moment."_s);
        return;
    }
    m_styling = true;
    say({});
    setBusy(busy);
    // Never stopped by us, also when the window closes: half a switch looks broken. So it has no parent, like the admin jobs
    auto *p = new QProcess;
    p->setStandardInputFile(QProcess::nullDevice());
    auto waiting = std::make_shared<bool>(true);
    const auto finish = [this, p, waiting](int code) {
        const QString good = QString::fromUtf8(p->readAllStandardOutput()).trimmed(), bad = QString::fromUtf8(p->readAllStandardError()).trimmed();
        p->deleteLater();
        // 1: the old look is back. 3: going back failed too. Both come with a sentence for the user
        const QString text = code == 0 ? good : (code == 1 || code == 3) && !bad.isEmpty() ? bad.section(u'\n', -1) : u"The look couldn't be changed."_s;
        if (*waiting)
            setBusy({});
        *waiting = false;
        if (m_busy.isEmpty())
            say(text);
        m_styling = false;
        refreshLooks();
    };
    connect(p, &QProcess::finished, this, [finish](int code, QProcess::ExitStatus status) {
        finish(status == QProcess::NormalExit ? code : -1);
    });
    connect(p, &QProcess::errorOccurred, this, [finish](QProcess::ProcessError e) {
        if (e == QProcess::FailedToStart)
            finish(-1);
    });
    QTimer::singleShot(60000, this, [this, waiting] {
        if (!*waiting)
            return;
        *waiting = false;
        setBusy({});
        say(u"The look is taking longer than usual. It carries on by itself."_s);
    });
    p->start(u"kizz-style"_s, args);
}

void Backend::setLook(const QString &look, bool withWallpaper)
{
    const QVariantList looks = m_state.value(u"looks"_s).toMap().value(u"looks"_s).toList();
    const bool known = std::any_of(looks.begin(), looks.end(), [&](const QVariant &v) { return v.toMap().value(u"id"_s).toString() == look; });
    if (known)
        style(withWallpaper ? QStringList{u"set"_s, look, u"--wallpaper"_s} : QStringList{u"set"_s, look}, u"Changing the look."_s);
}

void Backend::setLightEffects(bool on)
{
    style({u"effects"_s, on ? u"light"_s : u"full"_s}, u"Changing the effects."_s);
}

void Backend::undoLook()
{
    style({u"undo"_s}, u"Going back to the look before."_s);
}

void Backend::setWifi(bool on)
{
    change(u"nmcli"_s, {u"radio"_s, u"wifi"_s, on ? u"on"_s : u"off"_s}, u"Wi-Fi couldn't be changed."_s);
}

void Backend::setBluetooth(bool on)
{
    change(u"bluetoothctl"_s, {u"power"_s, on ? u"on"_s : u"off"_s}, u"Bluetooth couldn't be changed."_s);
}

void Backend::setNightLight(bool on)
{
    change(u"kwriteconfig6"_s,
           {u"--notify"_s, u"--file"_s, u"kwinrc"_s, u"--group"_s, u"NightColor"_s, u"--key"_s, u"Active"_s, u"--type"_s, u"bool"_s,
            on ? u"true"_s : u"false"_s},
           u"Night light couldn't be changed."_s);
}

void Backend::setVolume(int percent)
{
    percent = std::clamp(percent, 0, 100);
    change(u"wpctl"_s, {u"set-volume"_s, u"@DEFAULT_AUDIO_SINK@"_s, QString::number(percent) + u'%'}, u"The volume couldn't be changed."_s);
}

void Backend::setMuted(bool muted)
{
    change(u"wpctl"_s, {u"set-mute"_s, u"@DEFAULT_AUDIO_SINK@"_s, muted ? u"1"_s : u"0"_s}, u"The sound couldn't be changed."_s);
}

void Backend::setBrightness(int percent)
{
    if (m_display.isEmpty() || m_maxBrightness <= 0)
        return;
    // Never fully dark: the user has to be able to find the slider again
    const int value = std::max(1, qRound(m_maxBrightness * std::clamp(percent, 5, 100) / 100.0));
    change(u"busctl"_s,
           {u"--user"_s, u"call"_s, kBrightService, kBrightPath + u'/' + m_display, kBrightService + u".Display"_s, u"SetBrightness"_s,
            u"iu"_s, QString::number(value), u"0"_s},
           u"The brightness couldn't be changed."_s);
}

void Backend::open(const QString &what)
{
    static const QHash<QString, QStringList> known = {
        {u"wifi"_s, {u"systemsettings"_s, u"kcm_networkmanagement"_s}},
        {u"bluetooth"_s, {u"systemsettings"_s, u"kcm_bluetooth"_s}},
        {u"sound"_s, {u"systemsettings"_s, u"kcm_pulseaudio"_s}},
        {u"night"_s, {u"systemsettings"_s, u"kcm_nightlight"_s}},
        {u"settings"_s, {u"systemsettings"_s}},
        {u"vpn"_s, {u"protonvpn-app"_s}},
        {u"startup"_s, {u"kizz-taskmanager"_s, u"--tab"_s, u"startup"_s}},
        {u"scan"_s, {u"kizz-scan"_s, u"window"_s}},
        {u"bios"_s, {u"kizz-bios"_s}},
        {u"downloads"_s, {u"kizz-care"_s, u"open-downloads"_s}},
    };
    const QStringList cmd = known.value(what);
    if (m_demo || cmd.isEmpty())
        return;
    const bool ok = QProcess::startDetached(cmd.constFirst(), cmd.mid(1));
    say(ok ? QString() : u"That app isn't installed."_s);
}

void Backend::helper(const QString &action, const QString &busy, const QString &done, const QString &failed)
{
    if (m_demo || !m_busy.isEmpty())
        return;
    say({});
    setBusy(busy);
    run(u"pkexec"_s, {u"/usr/libexec/kizz-control-helper"_s, action}, [this, done, failed](int code, const QByteArray &) {
        setBusy({});
        // 126: the user closed the password window
        say(code == 0 ? done : code == 126 ? u"Cancelled. Nothing was changed."_s : failed);
        refreshSystem();
    }, 0);
}

void Backend::checkUpdates()
{
    helper(u"check"_s, u"Looking for updates. This can take a while."_s, u"Finished checking."_s,
           u"The check didn't work. Are you online?"_s);
}

void Backend::undoUpdate()
{
    if (m_demo || !m_busy.isEmpty())
        return;
    setBusy(u"Going back to the previous version."_s);
    // An update may have finished downloading since we last looked. Undo would then throw that away instead
    run(u"rpm-ostree"_s, {u"status"_s, u"--json"_s}, [this](int, const QByteArray &out) {
        setBusy({});
        const QVariantMap now = kizz::parseSystem(out);
        const bool same = m_state.value(u"system"_s).toMap() == now;
        put(u"system"_s, now);
        if (!same || !now.value(u"canUndo"_s).toBool()) {
            say(u"The updates changed in the meantime. Nothing was undone. Check the version above."_s);
            return;
        }
        helper(u"undo"_s, u"Going back to the previous version."_s,
               u"Done. Restart to use the previous version. Updates are paused until you turn them on again."_s,
               u"Going back didn't work."_s);
    }, 20000);
}

void Backend::resumeUpdates()
{
    helper(u"resume"_s, u"Turning updates on."_s, u"Updates are on again."_s, u"Updates couldn't be turned on."_s);
}

void Backend::restart()
{
    // Plasma's own restart, so open apps can ask about unsaved work
    change(u"busctl"_s, {u"--user"_s, u"call"_s, u"org.kde.Shutdown"_s, u"/Shutdown"_s, u"org.kde.Shutdown"_s, u"logoutAndReboot"_s},
           u"The restart didn't start."_s);
}

void Backend::measureStorage()
{
    if (m_demo || !m_busy.isEmpty())
        return;
    setBusy(u"Measuring."_s);
    run(u"kizz-care"_s, {u"storage"_s, u"--json"_s}, [this](int, const QByteArray &out) {
        const QVariantMap info = kizz::parseStorage(out);
        m_storage = info.value(u"items"_s).toList();
        put(u"storageInfo"_s, info);
        Q_EMIT storageChanged();
        setBusy({});
        if (m_storage.isEmpty())
            say(u"The storage couldn't be measured."_s);
    }, 300000);
}

void Backend::clean(const QStringList &ids)
{
    if (m_demo || !m_busy.isEmpty())
        return;
    // Only what was measured and can be cleaned. Things that went into the bin after measuring stay
    const QString moment = QString::number(m_state.value(u"storageInfo"_s).toMap().value(u"measuredAt"_s).toDouble(), 'f', 6);
    QStringList args = {u"clean"_s, u"--json"_s, u"--measured-at"_s, moment};
    const qsizetype none = args.size();
    for (const QVariant &v : std::as_const(m_storage)) {
        const QVariantMap item = v.toMap();
        if (!item.value(u"empty"_s).toBool() && ids.contains(item.value(u"id"_s).toString()))
            args << item.value(u"id"_s).toString();
    }
    if (args.size() == none)
        return;
    say({});
    setBusy(u"Cleaning up."_s);
    // No parent and no time limit, like changing the look: it finishes on its own when the window closes
    auto *p = new QProcess;
    p->setStandardInputFile(QProcess::nullDevice());
    p->setStandardErrorFile(QProcess::nullDevice());
    const auto finish = [this, p] {
        const QString text = kizz::parseCleaned(p->readAllStandardOutput());
        p->deleteLater();
        setBusy({});
        say(text.isEmpty() ? u"The cleanup didn't work."_s : text);
        measureStorage();
        refreshHealth();
    };
    connect(p, &QProcess::finished, this, finish);
    connect(p, &QProcess::errorOccurred, this, [finish](QProcess::ProcessError e) {
        if (e == QProcess::FailedToStart)
            finish();
    });
    p->start(u"kizz-care"_s, args);
}

void Backend::fillDemo()
{
    m_state = {
        {u"wifiPresent"_s, true}, {u"wifi"_s, true}, {u"network"_s, u"Home Wi-Fi"_s}, {u"bluetoothPresent"_s, true},
        {u"bluetooth"_s, false}, {u"vpn"_s, QString()}, {u"nightPresent"_s, true}, {u"night"_s, true}, {u"soundPresent"_s, true},
        {u"volume"_s, 62}, {u"muted"_s, false}, {u"brightPresent"_s, true}, {u"brightness"_s, 80}, {u"paused"_s, false},
        {u"checked"_s, u"Today 18:20"_s}, {u"scan"_s, u"Nothing bad was found\nLast scan: 22 Dec 17:05. Looks clean. Nothing bad found in 1204 files.\nThreat list: updated today."_s},
        {u"system"_s, QVariantMap{{u"known"_s, true}, {u"version"_s, u"0.2"_s}, {u"restart"_s, false}, {u"canUndo"_s, true}, {u"undoTo"_s, u"0.1"_s}}},
    };
    QVariantList looks;
    const QStringList names = {u"mix"_s, u"Your mix"_s, u"Dark and satin with red waves"_s, u"bare"_s, u"Bare"_s, u"Flat and plain. The lightest one"_s,
                               u"aqua"_s, u"Aqua"_s, u"Sky, water and shiny buttons"_s};
    for (qsizetype i = 0; i < names.size(); i += 3)
        looks << QVariantMap{{u"id"_s, names[i]}, {u"name"_s, names[i + 1]}, {u"note"_s, names[i + 2]}, {u"dark"_s, i < 6}, {u"preview"_s, QString()}, {u"current"_s, i == 0}};
    m_state.insert(u"looks"_s, QVariantMap{{u"known"_s, true}, {u"current"_s, u"mix"_s}, {u"name"_s, u"Your mix"_s}, {u"effects"_s, u"full"_s},
                                           {u"wallpaper"_s, u"own"_s}, {u"canUndo"_s, true}, {u"unfinished"_s, false}, {u"looks"_s, looks}});
    const QVariantMap info = kizz::parseStorage(kizz::demoStorage());
    m_storage = info.value(u"items"_s).toList();
    m_state.insert(u"storageInfo"_s, info);
    m_state.insert(u"health"_s, kizz::parseHealth(kizz::demoHealth()));
}
