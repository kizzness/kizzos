#include "care.h"

#include "parse.h"

#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QRegularExpression>

using namespace Qt::StringLiterals;

namespace kizz {

QVariantMap parseStorage(const QByteArray &json)
{
    static const QRegularExpression plain(u"^[a-z]{1,20}$"_s);
    const QJsonObject all = QJsonDocument::fromJson(json).object();
    QVariantList items;
    const QJsonArray found = all.value("items"_L1).toArray();
    for (const QJsonValue &v : found) {
        const QJsonObject o = v.toObject();
        const QString id = o.value("id"_L1).toString(), why = o.value("why"_L1).toString();
        if (!plain.match(id).hasMatch())
            continue;
        const QJsonValue bytes = o.value("bytes"_L1);
        const QString size = bytes.isDouble() ? sizeText(bytes.toInteger()) : why.isEmpty() ? u"Size unknown"_s : QString();
        items << QVariantMap{{u"id"_s, id},
                             {u"name"_s, o.value("name"_L1).toString()},
                             {u"note"_s, why.isEmpty() ? o.value("note"_L1).toString() : why},
                             {u"size"_s, size},
                             {u"empty"_s, !o.value("ready"_L1).toBool()}};
    }
    QStringList downloads;
    const QJsonArray files = all.value("downloads"_L1).toObject().value("files"_L1).toArray();
    for (const QJsonValue &v : files)
        downloads << v.toObject().value("name"_L1).toString() + u"  \u00b7  "_s + sizeText(v.toObject().value("bytes"_L1).toInteger());
    const QJsonValue free = all.value("free"_L1), total = all.value("total"_L1), history = all.value("history"_L1);
    QVariantMap out{{u"known"_s, !items.isEmpty()}, {u"measuredAt"_s, all.value("measuredAt"_L1).toDouble()}, {u"downloads"_s, downloads}, {u"items"_s, items}};
    if (!items.isEmpty())
        out.insert(u"space"_s, free.isDouble() && total.isDouble() ? u"%1 of %2 is free."_s.arg(sizeText(free.toInteger()), sizeText(total.toInteger()))
                                                                  : u"Couldn't check the free space."_s);
    if (history.isDouble())
        out.insert(u"history"_s, u"Earlier versions of your files use %1."_s.arg(sizeText(history.toInteger())));
    return out;
}

QVariantMap parseHealth(const QByteArray &json)
{
    const QJsonObject all = QJsonDocument::fromJson(json).object();
    const QJsonArray checks = all.value("checks"_L1).toArray();
    if (checks.isEmpty())
        return {{u"known"_s, false}, {u"calm"_s, u"Couldn't check the computer's health."_s}, {u"lines"_s, QVariantList()}};
    QVariantList lines;
    QString space;
    for (const QJsonValue &v : checks) {
        const QJsonObject o = v.toObject();
        const QString status = o.value("status"_L1).toString(), text = o.value("text"_L1).toString();
        if (status == "notice"_L1 || status == "problem"_L1)
            lines << QVariantMap{{u"text"_s, text}, {u"detail"_s, o.value("detail"_L1).toString()}, {u"problem"_s, status == "problem"_L1}, {u"resume"_s, o.value("action"_L1).toString() == "resume"_L1}};
        else if (o.value("id"_L1).toString() == "space"_L1)
            space = text;
    }
    return {{u"known"_s, true}, {u"calm"_s, lines.isEmpty() ? all.value("summary"_L1).toString() : QString()}, {u"space"_s, space}, {u"lines"_s, lines}};
}

QString parseCleaned(const QByteArray &json)
{
    return QJsonDocument::fromJson(json).object().value("text"_L1).toString();
}

QByteArray demoStorage()
{
    return R"({"measuredAt": 1, "free": 71000000000, "total": 119000000000, "history": null, "items": [)"
           R"({"id": "trash", "name": "Bin", "note": "Files you deleted. They can't be brought back after this.", "bytes": 1400000000, "ready": true, "why": ""},)"
           R"({"id": "thumbnails", "name": "Picture previews", "note": "Small copies of pictures and screenshots. Made again when you open a folder.", "bytes": 86000000, "ready": true, "why": ""},)"
           R"({"id": "browser", "name": "Browser cache", "note": "", "bytes": null, "ready": false, "why": "Close Brave first, then measure again."},)"
           R"({"id": "apps", "name": "App caches", "note": "Temporary files that apps make again by themselves.", "bytes": 0, "ready": false, "why": ""},)"
           R"({"id": "runtimes", "name": "Unused app parts", "note": "Shared parts that no installed app needs anymore. They download again if an app needs them.", "bytes": null, "ready": true, "why": ""}],)"
           R"("downloads": {"folder": "/home/me/Downloads", "files": [{"name": "holiday video.mp4", "bytes": 2100000000}, {"name": "setup.iso", "bytes": 900000000}]}})";
}

QByteArray demoHealth()
{
    return R"({"status": "notice", "summary": "3 things to look at.", "checks": [)"
           R"({"id": "space", "status": "ok", "text": "71.0 GB of 119.0 GB is free.", "detail": "", "action": ""},)"
           R"({"id": "drive", "status": "problem", "text": "The drive SAMPLE says it is failing. Copy your files somewhere else now, then have it replaced.", "detail": "", "action": ""},)"
           R"({"id": "version", "status": "notice", "text": "The last update didn't start, so kizzOS went back on 22 Dec. Your files are fine. Updates are paused until you turn them on again.", "detail": "", "action": "resume"},)"
           R"({"id": "services", "status": "notice", "text": "Bluetooth stopped working, so headphones, mice and controllers may not connect. Restart the computer.", "detail": "bluetooth.service: Bluetooth service", "action": ""}]})";
}

} // namespace kizz
