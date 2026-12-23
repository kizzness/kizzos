#include "names.h"

#include "text.h"

#include <algorithm>
#include <sstream>

namespace kizz::guard {

namespace {

bool letterOrDigit(char c)
{
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9');
}

} // namespace

std::string idOf(const std::string &key)
{
    return key.starts_with("app:") ? key.substr(4) : std::string();
}

bool validKey(const std::string &key)
{
    // What systemd's page on desktop units allows for app IDs, in the grouper's lower case
    const std::string id = idOf(key);
    return !id.empty() && id.size() <= 200 && id == lower(id) && (letterOrDigit(id[0]) || id[0] == '_') && !contains(id, "..")
        && std::all_of(id.begin(), id.end(), [](char c) { return letterOrDigit(c) || c == '.' || c == '-' || c == '_'; });
}

std::string keyFrom(const std::string &typed)
{
    const std::string key = lower(typed.starts_with("app:") ? typed : "app:" + typed);
    return validKey(key) ? key : std::string();
}

bool validUnit(const std::string &unit)
{
    if (unit.size() > 255 || !unit.starts_with("app-") || !(unit.ends_with(".scope") || unit.ends_with(".service")))
        return false;
    if (std::count(unit.begin(), unit.end(), '@') > (unit.ends_with(".service") ? 1 : 0))
        return false;
    return std::all_of(unit.begin(), unit.end(), [](char c) {
        return letterOrDigit(c) || c == ':' || c == '-' || c == '_' || c == '.' || c == '\\' || c == '@';
    });
}

Place placeOf(const std::string &cgroup, unsigned uid)
{
    const std::string id = std::to_string(uid);
    const std::string own = "/user.slice/user-" + id + ".slice/user@" + id + ".service/";
    if (!cgroup.starts_with(own) || contains(cgroup + "/", "/../") || cgroup.ends_with(" (deleted)"))
        return {};
    Place out;
    out.user = true;
    // The unit is the first thing below the slices. Deeper folders belong to the app itself
    std::istringstream in(cgroup.substr(own.size()));
    for (std::string part; std::getline(in, part, '/');) {
        if (!part.ends_with(".slice")) {
            out.unit = part;
            break;
        }
        if (out.slice.empty())
            out.slice = part;
    }
    return out;
}

bool validInvocation(const std::string &id)
{
    return id.size() == 32 && id.find_first_not_of("0123456789abcdef") == std::string::npos
        && id.find_first_not_of('0') != std::string::npos;
}

QString cleanLabel(const QString &raw)
{
    QString out;
    for (const QChar c : raw) {
        const char16_t u = c.unicode();
        const bool turnsText = u == 0x200E || u == 0x200F || u == 0x061C || (u >= 0x202A && u <= 0x202E) || (u >= 0x2066 && u <= 0x2069);
        if (c.isSpace())
            out += u' ';
        else if (c.category() != QChar::Other_Control && !turnsText)
            out += c;
    }
    out = out.simplified();
    if (out.size() > 80) {
        out.truncate(79);
        if (out.back().isHighSurrogate())
            out.chop(1);
        out += u'\u2026';
    }
    return out;
}

} // namespace kizz::guard
