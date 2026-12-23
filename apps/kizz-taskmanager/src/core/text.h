// Small text helpers and the only place where numbers become words.
#pragma once

#include "types.h"

#include <string_view>

namespace kizz {

inline constexpr const char *kUnknown = "\u2014"; // a dash

std::string lower(std::string_view s);
std::string baseName(std::string_view path);
bool contains(std::string_view s, std::string_view part);

std::string formatBytes(std::optional<double> bytes);
std::string formatPercent(std::optional<double> percent);
// 8:52 PM or 20:52, as the region in Settings has it
bool twelveHours();
std::string formatRate(std::optional<double> bytesPerSecond);
std::string plural(int n, const std::string &one, const std::string &many);

} // namespace kizz
