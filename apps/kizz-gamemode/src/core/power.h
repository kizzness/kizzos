// Power profiles, read from busctl --json=short. No side effects.
#pragma once

#include <QByteArray>
#include <QString>
#include <QStringList>

namespace kizz {

// Profiles: {"type":"aa{sv}","data":[{"Profile":{"type":"s","data":"balanced"},..},..]}, slowest first
QStringList parseProfiles(const QByteArray &json);

// ActiveProfile: {"type":"s","data":"balanced"}
QString parseActiveProfile(const QByteArray &json);

// What the button says. Names we don't know are shown as they are
QString profileName(const QString &id);

// The sentence below the buttons. Not every computer offers "performance"
QString powerNote(const QStringList &profiles);

QStringList getPowerArgs(const QString &property);
QStringList setPowerArgs(const QString &profile);

} // namespace kizz
