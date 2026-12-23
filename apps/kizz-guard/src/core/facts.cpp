#include "facts.h"

#include <QHash>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QVariant>
#include <algorithm>

using namespace Qt::StringLiterals;

namespace kizz::guard {

namespace {

// pw-dump writes any value that looks like a number or true/false as one, even the name of an app called "7"
std::string text(const QJsonValue &v)
{
    return v.toVariant().toString().toStdString();
}

int number(const QJsonValue &v)
{
    bool ok = false;
    const int n = v.toVariant().toInt(&ok);
    return ok ? n : -1;
}

std::optional<Window> window(const QJsonValue &v)
{
    const QJsonObject o = v.toObject();
    if (!o.value("pid"_L1).isDouble() || !o.value("desktop"_L1).isString() || !o.value("class"_L1).isString()
        || !o.value("normal"_L1).isBool() || !o.value("unsaved"_L1).isBool())
        return std::nullopt;
    Window w;
    w.pid = o.value("pid"_L1).toInt();
    w.desktop = o.value("desktop"_L1).toString().toStdString();
    w.klass = o.value("class"_L1).toString().toStdString();
    w.normal = o.value("normal"_L1).toBool();
    w.unsaved = o.value("unsaved"_L1).toBool();
    return w;
}

} // namespace

WindowReport parseWindowReport(const QByteArray &json)
{
    if (json.size() > 1024 * 1024)
        return {};
    const QJsonObject o = QJsonDocument::fromJson(json).object();
    if (o.value("version"_L1).toInt() != 1 || !o.value("windows"_L1).isArray())
        return {};
    WindowReport out;
    const QJsonArray all = o.value("windows"_L1).toArray();
    for (const QJsonValue v : all) {
        const std::optional<Window> w = window(v);
        if (!w)
            return {}; // one unreadable window could be the one that matters
        out.open.push_back(*w);
    }
    const QJsonValue closed = o.value("closed"_L1);
    if (closed.isObject()) {
        out.closed = window(closed);
        if (!out.closed)
            return {};
    }
    out.ok = true;
    return out;
}

Sounds parseSounds(const QByteArray &pwDump)
{
    // Broken characters in one app's name must not hide the others, so they are replaced first
    const QJsonArray all = QJsonDocument::fromJson(QString::fromUtf8(pwDump).toUtf8()).array();
    Sounds out;
    QHash<int, QJsonObject> clients;
    for (const QJsonValue v : all) {
        const QJsonObject o = v.toObject();
        const QString type = o.value("type"_L1).toString();
        if (type == "PipeWire:Interface:Core"_L1)
            out.ok = true; // a real answer always has this one
        else if (type == "PipeWire:Interface:Client"_L1)
            clients.insert(number(o.value("id"_L1)), o.value("info"_L1).toObject().value("props"_L1).toObject());
    }

    for (const QJsonValue v : all) {
        const QJsonObject o = v.toObject();
        if (o.value("type"_L1).toString() != "PipeWire:Interface:Node"_L1)
            continue;
        const QJsonObject info = o.value("info"_L1).toObject();
        const QJsonObject node = info.value("props"_L1).toObject();
        const QJsonObject client = clients.value(number(node.value("client.id"_L1)));
        const std::string kind = text(node.value("media.class"_L1));
        const bool records = kind == "Stream/Input/Audio" || kind == "Stream/Input/Video";
        const bool jack = text(node.value("client.api"_L1)) == "jack" || text(client.value("client.api"_L1)) == "jack";
        if (!records && !jack && kind != "Stream/Output/Audio")
            continue;

        Stream s;
        s.recording = records;
        // A paused recording is still a recording. A paused player isn't playing. An unknown state counts as busy
        const QString state = info.value("state"_L1).toString();
        s.active = records || (state != "idle"_L1 && state != "suspended"_L1);
        s.pid = number(client.value("pipewire.sec.pid"_L1));
        const auto either = [&](QLatin1StringView key) { return node.contains(key) ? node.value(key) : client.value(key); };
        s.claimedPid = number(either("application.process.id"_L1));
        s.binary = text(either("application.process.binary"_L1));
        // Only from the client: PipeWire checks it there, while the node's own list is written by the app
        s.portalApp = text(client.value("pipewire.access.portal.app_id"_L1));
        if (s.portalApp.empty())
            s.portalApp = text(client.value("pipewire.sec.app-id"_L1));
        const auto add = [&](const std::string &name) {
            if (!name.empty() && std::find(s.names.begin(), s.names.end(), name) == s.names.end())
                s.names.push_back(name);
        };
        for (const QLatin1StringView key : {"application.name"_L1, "application.id"_L1, "node.name"_L1}) {
            add(text(node.value(key)));
            add(text(client.value(key)));
        }
        add(s.binary);
        out.streams.push_back(std::move(s));
    }
    return out;
}

} // namespace kizz::guard
