#include "sound.h"

#include <QHash>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QVariant>
#include <algorithm>
#include <cmath>

using namespace Qt::StringLiterals;

namespace kizz {

namespace {

struct Loudness {
    int volume = kNoVolume;
    bool muted = false;
};

// pw-dump writes any value that looks like a number or true/false as one, even the name of an app called "7"
QString text(const QJsonValue &v)
{
    return v.toVariant().toString();
}

int number(const QJsonValue &v)
{
    bool ok = false;
    const int n = v.toVariant().toInt(&ok);
    return ok ? n : -1;
}

bool flag(const QJsonValue &v)
{
    return v.toVariant().toBool();
}

QString firstOf(const QStringList &names, const QString &otherwise)
{
    for (const QString &name : names) {
        const QString label = cleanLabel(name);
        if (!label.isEmpty())
            return label;
    }
    return otherwise;
}

// PipeWire keeps linear values. People see the cube root of that, like in wpctl
std::optional<Loudness> loudness(const QJsonObject &props)
{
    const QJsonArray channels = props.value("channelVolumes"_L1).toArray();
    if (channels.isEmpty())
        return std::nullopt;
    double most = 0;
    for (const QJsonValue v : channels)
        most = std::max(most, v.toDouble());
    return Loudness{qRound(std::cbrt(most) * 100), flag(props.value("mute"_L1))};
}

// The same order as WirePlumber: the sound card's active route first, then the node itself
Loudness nodeLoudness(const QJsonObject &info, const QHash<int, QJsonArray> &routes)
{
    const QJsonObject props = info.value("props"_L1).toObject();
    const int part = number(props.value("card.profile.device"_L1));
    if (part >= 0) {
        const QJsonArray list = routes.value(number(props.value("device.id"_L1)));
        for (const QJsonValue v : list) {
            const QJsonObject route = v.toObject();
            if (number(route.value("device"_L1)) != part)
                continue;
            if (const auto found = loudness(route.value("props"_L1).toObject()))
                return *found;
        }
    }
    const QJsonArray own = info.value("params"_L1).toObject().value("Props"_L1).toArray();
    for (const QJsonValue v : own)
        if (const auto found = loudness(v.toObject()))
            return *found;
    return {};
}

void addStream(QList<App> &apps, const QString &key, const QString &label, int id, Loudness loud, bool active)
{
    for (App &app : apps) {
        if (app.key != key)
            continue;
        app.ids << id;
        app.volume = std::max(app.volume, loud.volume);
        app.muted = app.muted && loud.muted;
        app.active = app.active || active;
        return;
    }
    apps << App{key, label, {id}, loud.volume, loud.muted, active};
}

} // namespace

QString cleanLabel(const QString &raw)
{
    QString out;
    for (const QChar c : raw) {
        const char16_t u = c.unicode();
        const bool turnsText = u == 0x200E || u == 0x200F || u == 0x061C || (u >= 0x202A && u <= 0x202E) || (u >= 0x2066 && u <= 0x2069);
        if (c.isSpace())
            out += u' ';
        else if (c.category() != QChar::Other_Control && !turnsText)
            out += c;
    }
    out = out.simplified();
    if (out.size() > 80) {
        out.truncate(79);
        if (out.back().isHighSurrogate())
            out.chop(1);
        out += u'\u2026';
    }
    return out;
}

Sound parseSound(const QByteArray &dump)
{
    // One badly written app name must not hide every other app, so broken characters are replaced first
    const QJsonArray all = QJsonDocument::fromJson(QString::fromUtf8(dump).toUtf8()).array();
    Sound sound;
    sound.works = !all.isEmpty();

    QHash<int, QJsonArray> routes;
    QHash<int, QString> clientNames;
    QString output, input;
    for (const QJsonValue v : all) {
        const QJsonObject o = v.toObject();
        const QString type = o.value("type"_L1).toString();
        const QJsonObject info = o.value("info"_L1).toObject();
        const int id = number(o.value("id"_L1));
        if (type == "PipeWire:Interface:Device"_L1) {
            routes.insert(id, info.value("params"_L1).toObject().value("Route"_L1).toArray());
        } else if (type == "PipeWire:Interface:Client"_L1) {
            clientNames.insert(id, text(info.value("props"_L1).toObject().value("application.name"_L1)));
        } else if (type == "PipeWire:Interface:Metadata"_L1
                   && text(o.value("props"_L1).toObject().value("metadata.name"_L1)) == "default"_L1) {
            const QJsonArray entries = o.value("metadata"_L1).toArray();
            for (const QJsonValue e : entries) {
                const QString key = e.toObject().value("key"_L1).toString();
                const QString name = text(e.toObject().value("value"_L1).toObject().value("name"_L1));
                if (key == "default.audio.sink"_L1)
                    output = name;
                else if (key == "default.audio.source"_L1)
                    input = name;
            }
        }
    }

    for (const QJsonValue v : all) {
        const QJsonObject o = v.toObject();
        if (o.value("type"_L1).toString() != "PipeWire:Interface:Node"_L1)
            continue;
        const QJsonObject info = o.value("info"_L1).toObject();
        const QJsonObject props = info.value("props"_L1).toObject();
        const QString kind = text(props.value("media.class"_L1));
        const QString name = text(props.value("node.name"_L1));
        const QString description = text(props.value("node.description"_L1));
        const int id = number(o.value("id"_L1));
        if (id <= 0)
            continue;

        const bool sink = kind.startsWith("Audio/Sink"_L1), source = kind.startsWith("Audio/Source"_L1);
        if (sink || source) {
            // "auto_null" is the pretend output PipeWire makes when there is no real one
            if (kind.endsWith("/Internal"_L1) || name == "auto_null"_L1)
                continue;
            const Loudness loud = nodeLoudness(info, routes);
            const Device device{id, name, firstOf({description, text(props.value("node.nick"_L1)), name}, u"Unknown device"_s),
                                loud.volume, loud.muted, !name.isEmpty() && name == (sink ? output : input)};
            if (name == QLatin1StringView(kGameNode))
                sound.game = device;
            else if (name == QLatin1StringView(kChatNode))
                sound.chat = device;
            else
                (sink ? sound.outputs : sound.inputs) << device;
            continue;
        }

        const bool plays = kind == "Stream/Output/Audio"_L1, records = kind == "Stream/Input/Audio"_L1;
        // Not apps: level meters, and the inner ends of filters and virtual devices
        if ((!plays && !records) || flag(props.value("stream.monitor"_L1)) || props.contains("node.link-group"_L1))
            continue;
        const QString app = text(props.value("application.name"_L1));
        const QString program = text(props.value("application.process.binary"_L1));
        const QString label = firstOf({app, clientNames.value(number(props.value("client.id"_L1))), description, name, program}, u"Unknown app"_s);
        addStream(plays ? sound.playing : sound.recording, program + u'\n' + label, label, id, nodeLoudness(info, routes),
                  info.value("state"_L1).toString() == "running"_L1);
    }
    return sound;
}

QStringList channelArgs(const QString &node, const QString &label, const QString &target)
{
    const auto json = [](const QJsonObject &o) { return QString::fromUtf8(QJsonDocument(o).toJson(QJsonDocument::Compact)); };
    // PartOf: goes away with PipeWire. Without expand-environment=no, systemd would replace a "$" inside a device name
    return {u"--user"_s,
            u"--quiet"_s,
            u"--collect"_s,
            u"--expand-environment=no"_s,
            u"--property=PartOf=pipewire.service"_s,
            u"--unit="_s + node,
            u"/usr/bin/pw-loopback"_s,
            u"--name="_s + node,
            u"--capture-props="_s + json({{u"media.class"_s, u"Audio/Sink"_s}, {u"node.name"_s, node}, {u"node.description"_s, label}}),
            u"--playback-props="_s
                + json({{u"node.name"_s, node + u"-out"_s}, {u"node.description"_s, label}, {u"node.passive"_s, true}, {u"target.object"_s, target}})};
}

} // namespace kizz
