// Runs the real backend against pretend programs that write down how they were called
#include "backend.h"

#include <QDir>
#include <QFile>
#include <QTemporaryDir>
#include <QTest>

using namespace Qt::StringLiterals;

class TestBackend : public QObject
{
    Q_OBJECT

    QTemporaryDir m_tmp;

    void program(const QString &name, const QByteArray &body)
    {
        QFile f(m_tmp.filePath(name));
        QVERIFY(f.open(QIODevice::WriteOnly | QIODevice::Truncate));
        f.write("#!/usr/bin/env bash\ndir=$(dirname \"$0\")\n" + body);
        f.close();
        QVERIFY(f.setPermissions(QFile::ReadOwner | QFile::WriteOwner | QFile::ExeOwner));
    }

    void dump(const QByteArray &json)
    {
        QFile f(m_tmp.filePath(u"dump"_s));
        QVERIFY(f.open(QIODevice::WriteOnly | QIODevice::Truncate));
        f.write(json);
    }

    QStringList calls() const
    {
        QFile f(m_tmp.filePath(u"log"_s));
        if (!f.open(QIODevice::ReadOnly))
            return {};
        return QString::fromUtf8(f.readAll()).split(u'\n', Qt::SkipEmptyParts);
    }

private Q_SLOTS:
    void initTestCase()
    {
        QVERIFY(m_tmp.isValid());
        const QByteArray write = "echo \"$(basename \"$0\") $*\" >> \"$dir/log\"\n[ ! -e \"$dir/fail-$(basename \"$0\")\" ]\n";
        program(u"pw-dump"_s, "cat \"$dir/dump\"\n");
        program(u"wpctl"_s, write);
        program(u"systemctl"_s, write);
        program(u"systemd-run"_s, write);
        QVERIFY(qputenv("PATH", m_tmp.path().toUtf8() + ':' + qgetenv("PATH")));
    }

    void init()
    {
        QFile::remove(m_tmp.filePath(u"log"_s));
        QFile::remove(m_tmp.filePath(u"fail-wpctl"_s));
        QFile sample(QStringLiteral(SAMPLE));
        QVERIFY(sample.open(QIODevice::ReadOnly));
        dump(sample.readAll());
    }

    void everySoundOfAnApp()
    {
        Backend b(false);
        QTRY_COMPARE(b.playing().size(), 4);
        const QString brave = b.playing().constFirst();
        QCOMPARE(b.items().value(brave).toMap().value(u"count"_s).toInt(), 2);

        b.setMuted(brave, true);
        QTRY_COMPARE(calls().size(), 2);
        QVERIFY(calls().contains(u"wpctl set-mute 70 1"_s) && calls().contains(u"wpctl set-mute 72 1"_s));
    }

    void newestVolumeWins()
    {
        Backend b(false);
        QTRY_VERIFY(!b.output().isEmpty());
        for (int v : {10, 20, 30, 400})
            b.setVolume(b.output(), v);
        QTRY_VERIFY(calls().contains(u"wpctl set-volume 50 100%"_s));
        // The ones in between are skipped
        QCOMPARE(calls(), (QStringList{u"wpctl set-volume 50 10%"_s, u"wpctl set-volume 50 100%"_s}));
    }

    void unknownKeysDoNothing()
    {
        Backend b(false);
        QTRY_VERIFY(b.works());
        b.choose(u"50; id"_s);
        b.choose(b.playing().constFirst());
        b.setVolume(u"device:999"_s, 50);
        b.setMuted(u""_s, true);
        QTest::qWait(300);
        QVERIFY(calls().isEmpty());
        b.choose(b.outputs().constLast());
        QTRY_COMPARE(calls(), QStringList{u"wpctl set-default 52"_s});
    }

    void failureIsSaid()
    {
        QFile fail(m_tmp.filePath(u"fail-wpctl"_s));
        QVERIFY(fail.open(QIODevice::WriteOnly));
        Backend b(false);
        QTRY_VERIFY(!b.output().isEmpty());
        b.setMuted(b.output(), true);
        QTRY_VERIFY(!b.message().isEmpty());
    }

    void resetGetsSoundBack()
    {
        // Muted and at 10%, the most common reason for "no sound"
        dump("[{\"id\":40,\"type\":\"PipeWire:Interface:Metadata\",\"props\":{\"metadata.name\":\"default\"},"
             "\"metadata\":[{\"subject\":0,\"key\":\"default.audio.sink\",\"type\":\"Spa:String:JSON\",\"value\":{\"name\":\"out\"}}]},"
             "{\"id\":55,\"type\":\"PipeWire:Interface:Node\",\"info\":{\"state\":\"idle\",\"props\":{\"media.class\":\"Audio/Sink\",\"node.name\":\"out\"},"
             "\"params\":{\"Props\":[{\"mute\":true,\"channelVolumes\":[0.001]}]}}}]");
        Backend b(false);
        QTRY_VERIFY(!b.output().isEmpty());
        b.reset();
        QVERIFY(!b.busy().isEmpty());
        QTRY_VERIFY(b.busy().isEmpty());
        QVERIFY(b.message().startsWith(u"Sound is back"_s));
        const QStringList all = calls();
        QCOMPARE(all.size(), 5);
        QVERIFY(all[0].startsWith(u"systemctl --user stop "_s));
        QVERIFY(all[1].startsWith(u"systemctl --user reset-failed "_s));
        QCOMPARE(all[2], u"systemctl --user restart pipewire.service wireplumber.service pipewire-pulse.service"_s);
        QVERIFY(all.contains(u"wpctl set-mute 55 0"_s) && all.contains(u"wpctl set-volume 55 30%"_s));
    }

    void channelsPlayOnTheOutput()
    {
        Backend b(false);
        QTRY_VERIFY(!b.output().isEmpty());
        QVERIFY(!b.channels());
        b.setChannels(true);
        QTRY_COMPARE(calls().size(), 2);
        const QStringList all = calls();
        for (const QString &call : all)
            QVERIFY(call.startsWith(u"systemd-run --user "_s) && call.contains(u"\"target.object\":\"alsa_output.headset\""_s));
        QTRY_VERIFY(b.busy().isEmpty());
        b.setChannels(false);
        QTRY_VERIFY(calls().contains(u"systemctl --user stop kizz-audio-game.service kizz-audio-chat.service"_s));
    }

    void demoTouchesNothing()
    {
        Backend b(true);
        QVERIFY(b.works() && b.playing().size() == 3);
        b.setMuted(b.output(), true);
        b.setVolume(b.output(), 1);
        b.choose(b.outputs().constFirst());
        b.setChannels(true);
        b.reset();
        QTest::qWait(300);
        QVERIFY(calls().isEmpty());
    }
};

QTEST_GUILESS_MAIN(TestBackend)
#include "test_backend.moc"
