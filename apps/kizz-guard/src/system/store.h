// The rules file: ~/.config/kizz-guard/rules.json
#pragma once

#include "rules.h"

namespace kizz::guard {

class Store
{
public:
    explicit Store(QString path = defaultPath());
    static QString defaultPath();
    const QString &path() const { return m_path; }

    Rules read() const; // no file: no rules
    // Rule::None removes the rule. False, with a sentence in error, if nothing was changed.
    // A file that can't be understood is never written over
    bool set(const std::string &key, Rule rule, QString *error) const;
    // Puts a broken file aside so the user can start again
    bool reset(QString *error) const;

private:
    QString m_path;
};

} // namespace kizz::guard
