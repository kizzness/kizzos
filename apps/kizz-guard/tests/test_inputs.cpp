// Everything that comes from outside: names, files, window reports and sound lists. Broken input must never lead to closing.
#include "facts.h"
#include "limits.h"
#include "peek.h"
#include "store.h"
#include "watcher.h"

#include <QDir>
#include <QFile>
#include <QJsonDocument>
#include <QTemporaryDir>
#include <QTest>
#include <algorithm>

using namespace Qt::StringLiterals;
using namespace kizz::guard;

namespace {

void write(const QString &path, const QByteArray &data)
{
    QFile f(path);
    QVERIFY(f.open(QIODevice::WriteOnly));
    QCOMPARE(f.write(data), qint64(data.size()));
}

} // namespace

class TestInputs : public QObject
{
    Q_OBJECT

private Q_SLOTS:
    void hostileKeys()
    {
        for (const char *good : {"com.discordapp.Discord", "app:com.discordapp.discord", "brave-origin", "org.example.a_b"})
            QVERIFY2(!keyFrom(good).empty(), good);
        for (const char *bad : {"", "app:", "../../etc/passwd", "a b", "a;reboot", "a$(reboot)", "-rf", ".hidden", "a\nb", "a..b", "steam-game:1/2", "\xc3\xa9", "a\x1b[2J"})
            QVERIFY2(keyFrom(bad).empty(), bad);
        QVERIFY(keyFrom(std::string(300, 'a')).empty());
        QCOMPARE(QString::fromStdString(keyFrom("com.discordapp.Discord")), u"app:com.discordapp.discord"_s);
        QVERIFY(!validKey("system"));
        QVERIFY(!validKey("app:Upper"));
    }
    void hostileUnits()
    {
        for (const char *good : {"app-com.discordapp.Discord@0123abc.service", "app-flatpak-com.spotify.Client-123.scope", "app-brave\\x2dorigin-99.scope",
                                 "app-org.kde.kate@autostart.service"})
            QVERIFY2(validUnit(good), good);
        for (const char *bad : {"", "app-.slice", "plasma-kwin_wayland.service", "app-a@1@2.service", "app-a@1.scope", "app-a/b.scope", "app-a b.scope",
                                "app-a;b.scope", "app-a\nb.scope", "app-$(x).scope", "app-\xc3\xa9.scope", "app-a.scope/../plasma.service"})
            QVERIFY2(!validUnit(bad), bad);
        QVERIFY(!validUnit("app-" + std::string(300, 'a') + ".scope"));
    }
    void places()
    {
        const std::string root = "/user.slice/user-1000.slice/user@1000.service/";
        const Place app = placeOf(root + "app.slice/app-a@1.service", 1000);
        QVERIFY(app.user);
        QCOMPARE(app.slice, std::string("app.slice"));
        QCOMPARE(app.unit, std::string("app-a@1.service"));
        QCOMPARE(placeOf(root + "app.slice/app-x.slice/app-a@1.service/inner/app-b@1.service", 1000).unit, std::string("app-a@1.service"));
        QVERIFY(!placeOf(root + "app.slice/app-a@1.service", 1001).user);
        QVERIFY(!placeOf(root + "app.slice/../session.slice/app-a@1.service", 1000).user);
        QVERIFY(!placeOf("/system.slice/app-a@1.service", 1000).user);
        QVERIFY(!placeOf("", 1000).user);
        QVERIFY(!validInvocation(""));
        QVERIFY(!validInvocation(std::string(32, '0')));
        QVERIFY(validInvocation("0123456789abcdef0123456789abcdef"));
    }
    void labels()
    {
        QCOMPARE(cleanLabel(u"a\u202eb\u2066c\n\td\u0007"_s), u"abc d"_s);
        QVERIFY(cleanLabel(QString(500, u'x')).size() <= 80);
    }

    void brokenRules_data()
    {
        QTest::addColumn<QByteArray>("file");
        QTest::newRow("empty") << QByteArray("");
        QTest::newRow("cut off") << QByteArray(R"({"version":1,"apps":{"app:a":"close")");
        QTest::newRow("a list") << QByteArray("[]");
        QTest::newRow("no version") << QByteArray(R"({"apps":{"app:a":"close"}})");
        QTest::newRow("newer version") << QByteArray(R"({"version":2,"apps":{"app:a":"close"}})");
        QTest::newRow("no apps") << QByteArray(R"({"version":1})");
        QTest::newRow("unknown rule") << QByteArray(R"({"version":1,"apps":{"app:a":"close","app:b":"kill"}})");
        QTest::newRow("rule isn't text") << QByteArray(R"({"version":1,"apps":{"app:a":"close","app:b":true}})");
        QTest::newRow("odd name") << QByteArray(R"({"version":1,"apps":{"app:a":"close","app:*":"close"}})");
        QTest::newRow("no wait") << QByteArray(R"({"version":1,"graceSeconds":0,"apps":{"app:a":"close"}})");
        QTest::newRow("wait isn't a number") << QByteArray(R"({"version":1,"graceSeconds":"60","apps":{"app:a":"close"}})");
    }
    void brokenRules()
    {
        QFETCH(QByteArray, file);
        const Rules r = parseRules(file);
        QVERIFY(!r.ok);
        QVERIFY(!r.problem.isEmpty());
        QVERIFY(r.of("app:a") == Rule::None); // one bad line and none of them count
        QVERIFY(r.apps.empty());
    }
    void rulesFile()
    {
        QTemporaryDir dir;
        const QString path = dir.path() + u"/new/rules.json"_s;
        const Store store(path);
        QVERIFY(store.read().ok);
        QVERIFY(store.read().apps.empty()); // fresh install: only report
        QCOMPARE(store.read().graceSeconds, 60);
        QString error;
        QVERIFY2(store.set("app:a", Rule::Close, &error), qPrintable(error));
        QVERIFY(store.set("app:b", Rule::Ask, &error));
        QVERIFY(store.set("app:a", Rule::Allow, &error));
        QVERIFY(store.read().of("app:a") == Rule::Allow);
        QVERIFY(store.set("app:a", Rule::None, &error));
        QVERIFY(store.read().of("app:a") == Rule::None);
        QVERIFY(store.read().of("app:b") == Rule::Ask);
        QVERIFY(!store.set("app:../x", Rule::Close, &error));

        write(path, "{oops");
        QVERIFY(!store.set("app:a", Rule::Close, &error));
        QFile f(path);
        QVERIFY(f.open(QIODevice::ReadOnly));
        QCOMPARE(f.readAll(), QByteArray("{oops")); // the user's file is left as it was
        QVERIFY(store.reset(&error));
        QVERIFY(store.read().ok);
        QCOMPARE(QDir(dir.path() + u"/new"_s).entryList({u"*.old"_s}, QDir::Files).size(), 1);
    }

    void windowReports()
    {
        const WindowReport r = parseWindowReport(R"({"version":1,"windows":[{"pid":5,"desktop":"a","class":"b","normal":true,"unsaved":false}],
            "closed":{"pid":6,"desktop":"c","class":"d","normal":false,"unsaved":true}})");
        QVERIFY(r.ok);
        QCOMPARE(r.open.size(), size_t(1));
        QCOMPARE(r.open[0].pid, 5);
        QCOMPARE(r.closed->klass, std::string("d"));
        QVERIFY(r.closed->unsaved);
        QVERIFY(parseWindowReport(R"({"version":1,"windows":[],"closed":null})").ok);
        for (const char *bad : {"", "[]", "{}", R"({"version":2,"windows":[]})", R"({"version":1,"windows":{}})", R"({"version":1,"windows":[{}]})",
                                R"({"version":1,"windows":[{"pid":"5","desktop":"a","class":"b","normal":true,"unsaved":false}]})",
                                R"({"version":1,"windows":[],"closed":{"pid":1}})"})
            QVERIFY2(!parseWindowReport(bad).ok, bad);
    }

    void soundLists()
    {
        // The app called "7" and the broken character are on purpose
        const Sounds s = parseSounds(R"([
          {"id":0,"type":"PipeWire:Interface:Core","info":{}},
          {"id":40,"type":"PipeWire:Interface:Client","info":{"props":{"pipewire.sec.pid":900,"pipewire.access.portal.app_id":"com.spotify.Client","application.name":7}}},
          {"id":41,"type":"PipeWire:Interface:Client","info":{"props":{"pipewire.sec.pid":901,"application.process.id":"55"}}},
          {"id":50,"type":"PipeWire:Interface:Node","info":{"state":"running","props":{"media.class":"Stream/Output/Audio","client.id":40,"application.process.binary":"sp)" "\xff" R"("}}},
          {"id":51,"type":"PipeWire:Interface:Node","info":{"state":"suspended","props":{"media.class":"Stream/Input/Audio","client.id":41}}},
          {"id":52,"type":"PipeWire:Interface:Node","info":{"state":"idle","props":{"media.class":"Stream/Output/Audio","client.id":41,"pipewire.access.portal.app_id":"org.fake.App"}}},
          {"id":53,"type":"PipeWire:Interface:Node","info":{"state":"running","props":{"media.class":"Audio/Sink"}}}])");
        QVERIFY(s.ok);
        QCOMPARE(s.streams.size(), size_t(3));
        QVERIFY(s.streams[0].active && !s.streams[0].recording);
        QCOMPARE(s.streams[0].pid, 900);
        QCOMPARE(s.streams[0].portalApp, std::string("com.spotify.Client"));
        QVERIFY(std::find(s.streams[0].names.begin(), s.streams[0].names.end(), "7") != s.streams[0].names.end());
        QVERIFY(s.streams[1].active && s.streams[1].recording); // paused, but still a recording
        QCOMPARE(s.streams[1].claimedPid, 55);
        QVERIFY(!s.streams[2].active);
        QVERIFY(s.streams[2].portalApp.empty()); // an app can write this into its own stream, so it isn't believed
        for (const char *bad : {"", "[]", "{}", "can't connect"})
            QVERIFY2(!parseSounds(bad).ok, bad);
    }

    void openFiles()
    {
        QTemporaryDir dir;
        const auto make = [&](int pid, int terminal, const QStringList &files) {
            const QString p = dir.path() + u'/' + QString::number(pid);
            QVERIFY(QDir().mkpath(p + u"/fd"_s));
            write(p + u"/stat"_s, "1 (a) b (c) S 1 1 1 " + QByteArray::number(terminal) + " 0 0 0");
            for (int i = 0; i < files.size(); ++i)
                QVERIFY(QFile::link(files[i], p + u"/fd/"_s + QString::number(i)));
        };
        const std::filesystem::path proc = dir.path().toStdString();
        make(1, 0, {u"/dev/null"_s, u"socket:[1]"_s});
        make(2, 34816, {});
        make(3, 0, {u"/home/me/Downloads/Movie.mkv.crdownload"_s});
        make(4, 0, {u"/dev/video0"_s});
        make(5, 0, {u"/dev/snd/pcmC0D0p"_s});
        make(6, 0, {u"/dev/snd/pcmC0D0c"_s});
        const Peek calm = peekAt(1, proc);
        QVERIFY(calm.seen && !calm.terminal && !calm.downloading && !calm.recording && !calm.playing);
        QVERIFY(peekAt(2, proc).terminal);
        QVERIFY(peekAt(3, proc).downloading);
        QVERIFY(peekAt(4, proc).recording);
        QVERIFY(peekAt(5, proc).playing && !peekAt(5, proc).recording);
        QVERIFY(peekAt(6, proc).recording);
        QVERIFY(!peekAt(7, proc).seen);
    }

    void statusWithoutTheWatcher()
    {
        Rules rules;
        rules.apps["app:a"] = Rule::Close;
        const QJsonObject o = fullStatus({}, rules);
        QCOMPARE(o["watching"_L1].toBool(true), false);
        QCOMPARE(o["rules"_L1]["app:a"_L1].toString(), u"close"_s);
        QVERIFY(o["apps"_L1].isArray());
    }
    void everyReasonHasASentence()
    {
        for (const char *code : {"system", "studio", "roblox", "steam", "game", "terminal", "work", "files", "recorder", "sound-tool", "vpn", "downloading",
                                 "playing", "recording", "awake", "sound-unknown", "unknown", "windows-unknown", "unclear", "mixed", "unknown-app", "no-rule",
                                 "next-time", "allowed", "rules-broken", "kept", "never-had-window", "asked", "still-running", "not-closed"})
            QVERIFY2(why(code).text.endsWith(u'.'), code);
    }
};

QTEST_GUILESS_MAIN(TestInputs)
#include "test_inputs.moc"
