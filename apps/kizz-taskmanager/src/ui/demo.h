// Sample data for screenshots and for looking around without real apps.
#pragma once

#include "history.h"
#include "startup.h"

namespace demo {

// scene: "busy" (memory nearly full) or "calm"
kizz::Frame frame(const std::string &scene);
kizz::History history(const kizz::Frame &now, int64_t unixSeconds);
std::vector<kizz::StartupItem> startup();

} // namespace demo
