// GPU Screen Recorder, controlled with its own gsr-ui-cli inside the Flatpak. No side effects.
#pragma once

#include <QByteArray>
#include <QString>
#include <QStringList>

namespace kizz {

inline constexpr QLatin1StringView kRecorder{"com.dec05eba.gpu_screen_recorder"};
inline constexpr QLatin1StringView kSteam{"com.valvesoftware.Steam"};
inline constexpr QLatin1StringView kFlatpakHud{"org.freedesktop.Platform.VulkanLayer.MangoHud"};

struct ClipState {
    bool running = false; // the recorder's background program
    bool replay = false;
    bool record = false;
};

// gsr-ui-cli recording-status: "idle", or words like "replay record". It exits with 1 when not running
ClipState parseClipState(int code, const QByteArray &out);

// Arguments for "flatpak"
QStringList startRecorderArgs();
QStringList recorderArgs(const QString &command);
QStringList listFlatpaksArgs();

// flatpak list --columns=application: one name per line
bool hasFlatpak(const QByteArray &list, QLatin1StringView id);

// Why a clip wasn't saved, or empty if it should have been
QString clipProblem(int saveCode, const ClipState &state);

// Arguments for "busctl" that show a desktop notification
QStringList notifyArgs(const QString &title, const QString &text);

} // namespace kizz
