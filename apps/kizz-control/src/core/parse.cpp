#include "parse.h"

#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QRegularExpression>
#include <QUrl>

using namespace Qt::StringLiterals;

namespace kizz {

std::optional<Volume> parseVolume(const QString &out)
{
    static const QRegularExpression re(u"Volume:\\s*([0-9]+(?:\\.[0-9]+)?)"_s);
    const auto m = re.match(out);
    if (!m.hasMatch())
        return std::nullopt;
    return Volume{qRound(m.captured(1).toDouble() * 100), out.contains("[MUTED]"_L1)};
}

QStringList splitTerse(const QString &line)
{
    QStringList parts{QString()};
    for (qsizetype i = 0; i < line.size(); ++i) {
        if (line[i] == u'\\' && i + 1 < line.size())
            parts.last() += line[++i];
        else if (line[i] == u':')
            parts.append(QString());
        else
            parts.last() += line[i];
    }
    return parts;
}

QVariantMap parseWifi(const QString &out)
{
    bool present = false;
    QString network;
    const QStringList lines = out.split(u'\n', Qt::SkipEmptyParts);
    for (const QString &line : lines) {
        const QStringList f = splitTerse(line);
        if (f.size() < 3 || f[0] != "wifi"_L1)
            continue;
        present = true;
        if (f[1].startsWith("connected"_L1))
            network = f[2];
    }
    return {{u"present"_s, present}, {u"network"_s, network}};
}

QString parseVpn(const QString &out)
{
    const QStringList lines = out.split(u'\n', Qt::SkipEmptyParts);
    for (const QString &line : lines) {
        const QStringList f = splitTerse(line);
        if (f.size() < 2)
            continue;
        // Proton also adds "pvpn-" helper connections, for example for its kill switch
        const bool helper = f[0].startsWith("pvpn-"_L1);
        if (!helper && (f[1] == "vpn"_L1 || f[1] == "wireguard"_L1 || f[0].startsWith("ProtonVPN"_L1)))
            return f[0];
    }
    return {};
}

QVariant parseBusValue(const QByteArray &out)
{
    return QJsonDocument::fromJson(out).object().value("data"_L1).toVariant();
}

QVariantMap parseSystem(const QByteArray &json)
{
    const QJsonArray all = QJsonDocument::fromJson(json).object().value("deployments"_L1).toArray();
    qsizetype booted = -1;
    for (qsizetype i = 0; i < all.size(); ++i)
        if (all[i].toObject().value("booted"_L1).toBool())
            booted = i;
    if (booted < 0)
        return {{u"known"_s, false}};
    const auto version = [&](qsizetype i) {
        const QString v = all[i].toObject().value("version"_L1).toString();
        return v.isEmpty() ? u"unknown version"_s : v;
    };
    // The list is in start order: what comes before the running one is used at the next start
    const bool undo = booted + 1 < all.size();
    return {{u"known"_s, true},
            {u"version"_s, version(booted)},
            {u"restart"_s, booted > 0},
            {u"canUndo"_s, undo && booted == 0},
            {u"undoTo"_s, undo ? version(booted + 1) : QString()}};
}

QVariantMap parseLooks(const QByteArray &json)
{
    static const QRegularExpression plain(u"^[a-z]{1,20}$"_s);
    const QJsonObject all = QJsonDocument::fromJson(json).object();
    QVariantList looks;
    const QJsonArray found = all.value("looks"_L1).toArray();
    for (const QJsonValue &v : found) {
        const QJsonObject o = v.toObject();
        const QString id = o.value("id"_L1).toString(), picture = o.value("preview"_L1).toString();
        if (!plain.match(id).hasMatch())
            continue;
        looks << QVariantMap{{u"id"_s, id},
                             {u"name"_s, o.value("name"_L1).toString()},
                             {u"note"_s, o.value("note"_L1).toString()},
                             {u"dark"_s, o.value("dark"_L1).toBool()},
                             {u"preview"_s, picture.startsWith(u'/') ? QUrl::fromLocalFile(picture).toString() : QString()},
                             {u"current"_s, o.value("current"_L1).toBool()}};
    }
    return {{u"known"_s, !looks.isEmpty()},
            {u"current"_s, all.value("current"_L1).toString()},
            {u"name"_s, all.value("name"_L1).toString()},
            {u"effects"_s, all.value("effects"_L1).toString()},
            {u"wallpaper"_s, all.value("wallpaper"_L1).toString()},
            {u"canUndo"_s, all.value("canUndo"_L1).toBool()},
            {u"unfinished"_s, all.value("unfinished"_L1).toBool()},
            {u"looks"_s, looks}};
}

QString sizeText(qint64 bytes)
{
    if (bytes < 1'000'000)
        return bytes <= 0 ? u"Empty"_s : u"Less than 1 MB"_s;
    if (bytes < 1'000'000'000)
        return u"%1 MB"_s.arg(bytes / 1'000'000);
    return u"%1 GB"_s.arg(double(bytes) / 1e9, 0, 'f', 1);
}

} // namespace kizz
