#include "sound.h"

#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QTest>

using namespace Qt::StringLiterals;

class TestSound : public QObject
{
    Q_OBJECT

    kizz::Sound m_sound;

private Q_SLOTS:
    void initTestCase()
    {
        QFile f(QStringLiteral(SAMPLE));
        QVERIFY(f.open(QIODevice::ReadOnly));
        m_sound = kizz::parseSound(f.readAll());
        QVERIFY(m_sound.works);
    }

    void devices()
    {
        // The camera and the internal node are not outputs
        QCOMPARE(m_sound.outputs.size(), 2);
        const auto &headset = m_sound.outputs[0], &hdmi = m_sound.outputs[1];
        QCOMPARE(headset.id, 50);
        QCOMPARE(headset.label, u"Realtek® Kopfhörer"_s);
        QVERIFY(headset.chosen);
        // The card's route counts, not the node's own 100% and mute. The loudest side is shown
        QCOMPARE(headset.volume, 50);
        QVERIFY(!headset.muted);
        // No description and no volume
        QCOMPARE(hdmi.label, u"alsa_output.hdmi"_s);
        QCOMPARE(hdmi.volume, kizz::kNoVolume);
        QVERIFY(!hdmi.chosen);

        QCOMPARE(m_sound.inputs.size(), 1);
        QCOMPARE(m_sound.inputs[0].volume, 80);
        QVERIFY(m_sound.inputs[0].muted && m_sound.inputs[0].chosen);
    }

    void apps()
    {
        // Two Brave sounds are one row. The meter and the loopback's inner end are no apps
        QCOMPARE(m_sound.playing.size(), 4);
        const auto &brave = m_sound.playing[0];
        QCOMPARE(brave.label, u"Brave"_s);
        QCOMPARE(brave.ids, (QList<int>{70, 72}));
        QCOMPARE(brave.volume, 60);
        QVERIFY(!brave.muted); // one of the two can still be heard
        QVERIFY(brave.active);

        QCOMPARE(m_sound.recording.size(), 1);
        QCOMPARE(m_sound.recording[0].ids, QList<int>{82});
        QCOMPARE(m_sound.recording[0].volume, 90);
    }

    void oddNames()
    {
        QCOMPARE(m_sound.playing[1].label, u"7"_s); // pw-dump writes it as a number
        QVERIFY(!m_sound.playing[1].active);
        QCOMPARE(m_sound.playing[2].label, u"<b>\"Zoé\" $HOME;</b> txt"_s);
        QCOMPARE(m_sound.playing[2].volume, 150);
        QCOMPARE(m_sound.playing[3].label, u"Named by its client"_s);

        QCOMPARE(kizz::cleanLabel(u" \t\n"_s), QString());
        const QString longName = kizz::cleanLabel(QString(500, u'x'));
        QCOMPARE(longName.size(), 80);
        // Never half an emoji at the cut
        const QString emoji = kizz::cleanLabel(QString(78, u'x') + u"\U0001F3A7\U0001F3A7"_s);
        QCOMPARE(emoji, QString(78, u'x') + u'\u2026');
    }

    void brokenCharactersHideNothing()
    {
        const QByteArray dump = "[{\"id\":5,\"type\":\"PipeWire:Interface:Node\",\"info\":{\"props\":"
                                "{\"media.class\":\"Stream/Output/Audio\",\"application.name\":\"Caf\xe9 game\"}}}]";
        const auto sound = kizz::parseSound(dump);
        QCOMPARE(sound.playing.size(), 1);
        QCOMPARE(sound.playing[0].label, u"Caf\ufffd game"_s);
    }

    void nothingThere()
    {
        QVERIFY(!kizz::parseSound("").works);
        QVERIFY(!kizz::parseSound("can't connect: Host is down").works);
        QVERIFY(!kizz::parseSound("{}").works);
        // PipeWire runs, but there is only its pretend output
        const auto sound = kizz::parseSound("[{\"id\":0,\"type\":\"PipeWire:Interface:Core\"},{\"id\":30,\"type\":\"PipeWire:Interface:Node\","
                                            "\"info\":{\"props\":{\"media.class\":\"Audio/Sink\",\"node.name\":\"auto_null\"}}}]");
        QVERIFY(sound.works);
        QVERIFY(sound.outputs.isEmpty() && sound.inputs.isEmpty() && sound.playing.isEmpty());
    }

    void channels()
    {
        const auto sound = kizz::parseSound("[{\"id\":90,\"type\":\"PipeWire:Interface:Node\",\"info\":{\"props\":"
                                            "{\"media.class\":\"Audio/Sink\",\"node.name\":\"kizz-audio-game\",\"node.description\":\"Game\"}}}]");
        QVERIFY(sound.game && !sound.chat);
        QVERIFY(sound.outputs.isEmpty()); // so it can't be picked as its own target

        const QString target = u"odd \"name\" $HOME } {"_s;
        const QStringList args = kizz::channelArgs(u"kizz-audio-chat"_s, u"Chat"_s, target);
        const QString prefix = u"--playback-props="_s;
        QVERIFY(args.constLast().startsWith(prefix));
        const auto props = QJsonDocument::fromJson(args.constLast().mid(prefix.size()).toUtf8()).object();
        QCOMPARE(props.value("target.object"_L1).toString(), target);
        QVERIFY(args.contains(u"--expand-environment=no"_s));
    }
};

QTEST_GUILESS_MAIN(TestSound)
#include "test_sound.moc"
