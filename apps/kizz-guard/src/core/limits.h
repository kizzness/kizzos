// What Guard never closes, whatever the rules say. This comes on top of the task manager's protect.cpp:
// what that file protects ends up in the "System" app and is refused before anything here is asked.
#pragma once

#include "facts.h"

namespace kizz::guard {

// A reason in two forms: a fixed word for programs and a sentence for people
struct Why {
    std::string code;
    QString text;
    explicit operator bool() const { return !code.empty(); }
};
Why why(const char *code);

// From what the app is. Doesn't change while it runs, so a "close" rule for it makes no sense
Why protectedApp(const std::string &key, const DesktopEntry *entry);

// From what is running inside right now
Why protectedProcess(const Proc &proc, const Peek &peek);

} // namespace kizz::guard
