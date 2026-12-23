// The user's rules, one per app. A file that isn't completely right counts as having no rules at all.
#pragma once

#include <QByteArray>
#include <QString>
#include <map>
#include <optional>
#include <string>

namespace kizz::guard {

enum class Rule {
    None,  // only report
    Allow, // may stay in the background
    Ask,   // ask when its last window closes
    Close  // close when its last window closes
};

inline constexpr int kGraceDefault = 60, kGraceLeast = 15, kGraceMost = 3600; // seconds

struct Rules {
    bool ok = true;
    QString problem;
    int graceSeconds = kGraceDefault;
    std::map<std::string, Rule> apps; // by the task manager's key

    Rule of(const std::string &key) const
    {
        const auto it = apps.find(key);
        return !ok || it == apps.end() ? Rule::None : it->second;
    }
};

QString ruleName(Rule rule);                        // "none", "allow", "ask", "close"
std::optional<Rule> ruleFrom(const QString &name); // never "none"

Rules parseRules(const QByteArray &file);
QByteArray writeRules(const Rules &rules);

} // namespace kizz::guard
