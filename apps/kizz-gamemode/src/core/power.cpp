#include "power.h"

#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <algorithm>

using namespace Qt::StringLiterals;

namespace kizz {

namespace {

// The bus name of power-profiles-daemon. tuned-ppd answers to it too. The interface has the same name
const QString kPower = u"org.freedesktop.UPower.PowerProfiles"_s;
const QString kPowerPath = u"/org/freedesktop/UPower/PowerProfiles"_s;

const QStringList kOrder = {u"power-saver"_s, u"balanced"_s, u"performance"_s};

} // namespace

QStringList parseProfiles(const QByteArray &json)
{
    QStringList found;
    const QJsonArray all = QJsonDocument::fromJson(json).object().value("data"_L1).toArray();
    for (const QJsonValue &one : all) {
        const QString id = one.toObject().value("Profile"_L1).toObject().value("data"_L1).toString();
        if (!id.isEmpty() && !found.contains(id))
            found.append(id);
    }
    const auto place = [](const QString &id) {
        const qsizetype i = kOrder.indexOf(id);
        return i < 0 ? kOrder.size() : i;
    };
    std::stable_sort(found.begin(), found.end(), [&place](const QString &a, const QString &b) { return place(a) < place(b); });
    return found;
}

QString parseActiveProfile(const QByteArray &json)
{
    return QJsonDocument::fromJson(json).object().value("data"_L1).toString();
}

QString profileName(const QString &id)
{
    if (id == "power-saver"_L1)
        return u"Save power"_s;
    if (id == "balanced"_L1)
        return u"Balanced"_s;
    if (id == "performance"_L1)
        return u"Full speed"_s;
    return id;
}

QString powerNote(const QStringList &profiles)
{
    if (profiles.isEmpty())
        return u"This computer reports no power settings."_s;
    if (!profiles.contains(u"performance"_s))
        return u"Stays like this until you change it. This computer doesn't offer Full speed."_s;
    return u"Stays like this until you change it. Full speed uses more battery and makes more heat."_s;
}

QStringList getPowerArgs(const QString &property)
{
    return {u"--system"_s, u"--json=short"_s, u"get-property"_s, kPower, kPowerPath, kPower, property};
}

QStringList setPowerArgs(const QString &profile)
{
    return {u"--system"_s, u"set-property"_s, kPower, kPowerPath, kPower, u"ActiveProfile"_s, u"s"_s, profile};
}

} // namespace kizz
