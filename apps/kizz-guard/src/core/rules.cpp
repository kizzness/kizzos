#include "rules.h"

#include "names.h"

#include <QJsonDocument>
#include <QJsonObject>

using namespace Qt::StringLiterals;

namespace kizz::guard {

QString ruleName(Rule rule)
{
    switch (rule) {
    case Rule::Allow:
        return u"allow"_s;
    case Rule::Ask:
        return u"ask"_s;
    case Rule::Close:
        return u"close"_s;
    case Rule::None:
        break;
    }
    return u"none"_s;
}

std::optional<Rule> ruleFrom(const QString &name)
{
    for (const Rule rule : {Rule::Allow, Rule::Ask, Rule::Close})
        if (name == ruleName(rule))
            return rule;
    return std::nullopt;
}

Rules parseRules(const QByteArray &file)
{
    const auto broken = [](const QString &why) {
        Rules r;
        r.ok = false;
        r.problem = why;
        return r;
    };
    if (file.size() > 1024 * 1024)
        return broken(u"The rules file is too big."_s);
    QJsonParseError error;
    const QJsonDocument doc = QJsonDocument::fromJson(file, &error);
    if (error.error != QJsonParseError::NoError || !doc.isObject())
        return broken(u"The rules file isn't readable JSON."_s);
    const QJsonObject o = doc.object();
    if (o.value("version"_L1).toInt() != 1)
        return broken(u"The rules file is from another version."_s);
    if (!o.value("apps"_L1).isObject())
        return broken(u"The rules file has no list of apps."_s);

    Rules out;
    if (o.contains("graceSeconds"_L1)) {
        out.graceSeconds = o.value("graceSeconds"_L1).toInt(-1);
        if (out.graceSeconds < kGraceLeast || out.graceSeconds > kGraceMost)
            return broken(u"The waiting time in the rules file must be between %1 and %2 seconds."_s.arg(kGraceLeast).arg(kGraceMost));
    }
    const QJsonObject apps = o.value("apps"_L1).toObject();
    for (auto it = apps.begin(); it != apps.end(); ++it) {
        const std::string key = it.key().toStdString();
        const std::optional<Rule> rule = ruleFrom(it.value().toString());
        if (!validKey(key) || !rule)
            return broken(u"The rules file has an entry that isn't valid."_s);
        out.apps[key] = *rule;
    }
    return out;
}

QByteArray writeRules(const Rules &rules)
{
    QJsonObject apps;
    for (const auto &[key, rule] : rules.apps)
        if (rule != Rule::None && validKey(key))
            apps.insert(QString::fromStdString(key), ruleName(rule));
    return QJsonDocument(QJsonObject{{u"version"_s, 1}, {u"graceSeconds"_s, rules.graceSeconds}, {u"apps"_s, apps}}).toJson();
}

} // namespace kizz::guard
