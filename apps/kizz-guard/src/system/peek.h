// Looks at what a process has open. The task manager's ProcReader covers everything else.
#pragma once

#include "facts.h"

#include <filesystem>

namespace kizz::guard {

Peek peekAt(int pid, const std::filesystem::path &proc = "/proc");

} // namespace kizz::guard
