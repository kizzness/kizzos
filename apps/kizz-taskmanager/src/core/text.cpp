#include "text.h"

#include <cmath>
#include <cstdio>

#include <langinfo.h>

namespace kizz {

std::string lower(std::string_view s)
{
    std::string out(s);
    for (char &c : out)
        if (c >= 'A' && c <= 'Z')
            c = static_cast<char>(c - 'A' + 'a');
    return out;
}

// Also splits on backslashes, because Windows programs report Windows paths.
std::string baseName(std::string_view path)
{
    const size_t at = path.find_last_of("/\\");
    return std::string(at == std::string_view::npos ? path : path.substr(at + 1));
}

bool contains(std::string_view s, std::string_view part)
{
    return s.find(part) != std::string_view::npos;
}

std::string formatBytes(std::optional<double> bytes)
{
    if (!bytes)
        return kUnknown;
    const double mb = *bytes / (1024.0 * 1024.0);
    char buf[32];
    if (mb >= 1000)
        std::snprintf(buf, sizeof buf, "%.1f GB", mb / 1024.0);
    else if (mb >= 1 || *bytes <= 0)
        std::snprintf(buf, sizeof buf, "%.0f MB", mb);
    else
        return "<1 MB";
    return buf;
}

std::string formatPercent(std::optional<double> percent)
{
    if (!percent)
        return kUnknown;
    if (*percent < 0.05)
        return "0%";
    if (*percent < 1)
        return "<1%";
    char buf[32];
    std::snprintf(buf, sizeof buf, "%.0f%%", *percent);
    return buf;
}

bool twelveHours()
{
    const std::string format = nl_langinfo(T_FMT);
    for (const char *part : {"%r", "%I", "%l", "%p"})
        if (format.find(part) != std::string::npos)
            return true;
    return false;
}
std::string formatRate(std::optional<double> bytesPerSecond)
{
    if (!bytesPerSecond)
        return kUnknown;
    const double mb = *bytesPerSecond / (1024.0 * 1024.0);
    if (*bytesPerSecond < 1)
        return "0 MB/s";
    if (mb < 0.1)
        return "<0.1 MB/s";
    char buf[32];
    if (mb >= 1000)
        std::snprintf(buf, sizeof buf, "%.1f GB/s", mb / 1024.0);
    else
        std::snprintf(buf, sizeof buf, mb < 10 ? "%.1f MB/s" : "%.0f MB/s", mb);
    return buf;
}

std::string plural(int n, const std::string &one, const std::string &many)
{
    return std::to_string(n) + " " + (n == 1 ? one : many);
}

} // namespace kizz
