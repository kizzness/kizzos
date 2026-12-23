// Fixed rules that turn numbers into one plain sentence. No guessing: when a
// cause is worked out rather than measured, the text says "probably".
#pragma once

#include "types.h"

namespace kizz {

enum class Severity { Unknown, Good, Notice, Problem };
enum class FixKind { None, CloseApp, CloseLeftovers, LowerPriority };

struct Fix {
    FixKind kind = FixKind::None;
    std::string app; // key
    std::string label;
};

struct Verdict {
    std::string rule; // which rule spoke, for tests and debugging
    Severity severity = Severity::Unknown;
    std::string headline;
    std::string reason;
    Fix fix;
};

Verdict judge(const Frame &frame);

// The three answers in the detail panel.
struct Explanation {
    std::string doing;
    std::string why;
    std::string lose;
    std::string unseen; // what the numbers leave out
};
Explanation explain(const App &app, const SystemSample &sys);

// Background Guard, watch only: what it would do if it were switched on.
struct GuardNote {
    std::string app; // key
    std::string name;
    std::string icon;
    std::string text;
    std::string would;
};
std::vector<GuardNote> guardNotes(const Frame &frame);

bool canAct(const App &app);

} // namespace kizz
