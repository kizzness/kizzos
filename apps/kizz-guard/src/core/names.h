// Checks on names. App names, unit names and paths are untrusted text: anything unusual is refused, never guessed.
// What an app *is* comes from the task manager's grouper.cpp, not from here.
#pragma once

#include <QString>
#include <string>

namespace kizz::guard {

// Rules are kept under the task manager's own key for an app: "app:com.discordapp.discord"
bool validKey(const std::string &key);
// Accepts a key, or a plain app ID like "com.discordapp.Discord". Empty if it's neither
std::string keyFrom(const std::string &typed);
// The part after "app:"
std::string idOf(const std::string &key);

// An app unit with only the characters and the length systemd allows
bool validUnit(const std::string &unit);

// Where a process lives: which unit of this user's own service manager it belongs to
struct Place {
    bool user = false;
    std::string slice; // "app.slice", "session.slice" or "background.slice"
    std::string unit;
    bool operator==(const Place &) const = default;
};
Place placeOf(const std::string &cgroup, unsigned uid);

// systemd's ID for one start of a unit, as 32 hex digits. A restarted unit gets a new one
bool validInvocation(const std::string &id);

// For showing: one line, no control or direction-changing characters, not endless
QString cleanLabel(const QString &raw);

} // namespace kizz::guard
