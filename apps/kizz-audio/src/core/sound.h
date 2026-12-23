// Turns "pw-dump" output into the few things the window shows. No side effects, so it can all be tested.
#pragma once

#include <QByteArray>
#include <QList>
#include <QString>
#include <QStringList>
#include <optional>

namespace kizz {

inline constexpr int kNoVolume = -1;

struct Device {
    int id = 0;       // PipeWire's number for it, only valid while it is in the list
    QString name;     // the system's own name, never shown
    QString label;    // plain text for people
    int volume = kNoVolume; // percent, on the same scale as wpctl and Plasma
    bool muted = false;
    bool chosen = false; // the one in use
};

// One app, however many sounds it plays at once
struct App {
    QString key;
    QString label;
    QList<int> ids;
    int volume = kNoVolume; // the loudest of its sounds
    bool muted = false;     // only when all of them are
    bool active = false;    // at least one is running, not paused
};

struct Sound {
    bool works = false; // false when there was no readable answer
    QList<Device> outputs, inputs;
    QList<App> playing, recording;
    std::optional<Device> game, chat; // our own two headset channels, when they are on
};

Sound parseSound(const QByteArray &dump);

// Names come from apps and devices: one line, no control or direction-changing characters, not endless
QString cleanLabel(const QString &raw);

// Arguments for systemd-run: one extra output that plays on the device called target
QStringList channelArgs(const QString &node, const QString &label, const QString &target);

inline constexpr char kGameNode[] = "kizz-audio-game";
inline constexpr char kChatNode[] = "kizz-audio-chat";

} // namespace kizz
