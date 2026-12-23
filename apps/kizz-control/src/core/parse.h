// Turns the output of the system's own tools into values. No side effects, so it can all be tested.
#pragma once

#include <QByteArray>
#include <QString>
#include <QStringList>
#include <QVariantMap>
#include <optional>

namespace kizz {

struct Volume {
    int percent = 0;
    bool muted = false;
};

// wpctl get-volume: "Volume: 0.45 [MUTED]"
std::optional<Volume> parseVolume(const QString &out);

// One line of nmcli -t, where ":" and "\" inside a value have a "\" in front
QStringList splitTerse(const QString &line);

// nmcli -t -f TYPE,STATE,CONNECTION device: {present, network}
QVariantMap parseWifi(const QString &out);

// nmcli -t -f NAME,TYPE connection show --active: the VPN's name, or empty
QString parseVpn(const QString &out);

// busctl --json=short get-property: the value inside {"type":..,"data":..}
QVariant parseBusValue(const QByteArray &out);

// rpm-ostree status --json: {known, version, restart, canUndo, undoTo}
QVariantMap parseSystem(const QByteArray &json);

// kizz-style list --json: {known, current, name, effects, wallpaper, canUndo, unfinished, looks: [{id, name, note, dark, preview, current}]}
QVariantMap parseLooks(const QByteArray &json);

QString sizeText(qint64 bytes);

} // namespace kizz
