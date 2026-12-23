// Decides which processes must never be touched. Used by the grouper (they
// become "System") and again by the actions right before a signal is sent.
#pragma once

#include "types.h"

namespace kizz {

// Desktop, login, sound, message bus and similar. When in doubt: true.
bool isCritical(const RawProc &p);
// Same question for a program name alone, used for startup entries.
bool isCriticalProgram(const std::string &program);

} // namespace kizz
