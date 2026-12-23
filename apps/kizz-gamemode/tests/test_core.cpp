#include "clips.h"
#include "hud.h"
#include "power.h"

#include <QTest>

using namespace Qt::StringLiterals;

class TestCore : public QObject
{
    Q_OBJECT

private Q_SLOTS:
    void profiles()
    {
        const QByteArray json = R"({"type":"aa{sv}","data":[)"
                                R"({"Profile":{"type":"s","data":"performance"},"Driver":{"type":"s","data":"tuned"}},)"
                                R"({"Profile":{"type":"s","data":"power-saver"},"Driver":{"type":"s","data":"tuned"}}]})";
        // Only what the computer reports, slowest first
        QCOMPARE(kizz::parseProfiles(json), (QStringList{u"power-saver"_s, u"performance"_s}));
        QVERIFY(kizz::parseProfiles("").isEmpty());
        QVERIFY(kizz::parseProfiles("nonsense").isEmpty());
        QCOMPARE(kizz::parseActiveProfile(R"({"type":"s","data":"balanced"})"), u"balanced"_s);
        QVERIFY(kizz::parseActiveProfile("").isEmpty());
        QCOMPARE(kizz::profileName(u"something-new"_s), u"something-new"_s);
        QCOMPARE(kizz::setPowerArgs(u"balanced"_s).last(), u"balanced"_s);
    }

    void powerNote()
    {
        const QString all = kizz::powerNote({u"power-saver"_s, u"balanced"_s, u"performance"_s});
        QVERIFY(all.contains(u"more heat"_s) && !all.contains(u"doesn't offer"_s));
        const QString two = kizz::powerNote({u"power-saver"_s, u"balanced"_s});
        QVERIFY(two.contains(u"doesn't offer Full speed"_s) && !two.contains(u"more heat"_s));
        QVERIFY(kizz::powerNote({}).contains(u"no power settings"_s));
    }

    void clipState()
    {
        const auto idle = kizz::parseClipState(0, "idle\n");
        QVERIFY(idle.running && !idle.replay && !idle.record);
        const auto both = kizz::parseClipState(0, "replay record\n");
        QVERIFY(both.running && both.replay && both.record);
        QVERIFY(!kizz::parseClipState(1, "not running\n").running);
        QVERIFY(!kizz::parseClipState(-1, "").running);
    }

    void clipProblems()
    {
        QVERIFY(kizz::clipProblem(0, {true, true, false}).isEmpty());
        QVERIFY(!kizz::clipProblem(1, {true, true, false}).isEmpty());
        // The request can be accepted while replay is off. Nothing was saved then
        QVERIFY(kizz::clipProblem(0, {true, false, true}).contains(u"off"_s));
        QVERIFY(kizz::clipProblem(0, {}).contains(u"running"_s));
    }

    void flatpaks()
    {
        const QByteArray list = "com.valvesoftware.Steam\norg.freedesktop.Platform.VulkanLayer.MangoHud\n";
        QVERIFY(kizz::hasFlatpak(list, kizz::kSteam));
        QVERIFY(kizz::hasFlatpak(list, kizz::kFlatpakHud));
        QVERIFY(!kizz::hasFlatpak(list, kizz::kRecorder));
        QVERIFY(!kizz::hasFlatpak("com.valvesoftware.Steam.Utility.x\n", kizz::kSteam));
        QCOMPARE(kizz::recorderArgs(u"replay-save"_s),
                 (QStringList{u"run"_s, u"--command=gsr-ui-cli"_s, u"com.dec05eba.gpu_screen_recorder"_s, u"replay-save"_s}));
    }

    void notification()
    {
        const QStringList args = kizz::notifyArgs(u"Title"_s, u"Text; $(not a command)"_s);
        // After the signature: 3 texts and a number, then title, text, two empty lists and the time
        QCOMPARE(args.size() - args.indexOf(u"susssasa{sv}i"_s) - 1, 8);
        QVERIFY(args.contains(u"Text; $(not a command)"_s));
    }

    void readsLikeMangoHud()
    {
        QVERIFY(!kizz::hudOption("# fps_limit=30\n", "fps_limit"));
        QCOMPARE(*kizz::hudOption("fps_limit = 60 # laptop\n", "fps_limit"), QByteArray("60"));
        QCOMPARE(*kizz::hudOption("fps_limit=60\nfps_limit=30", "fps_limit"), QByteArray("30"));
        QVERIFY(!kizz::hudOption("fps_limit_method=early\n", "fps_limit"));

        QVERIFY(kizz::hudShown(""));
        QVERIFY(!kizz::hudShown("no_display\n"));
        QVERIFY(!kizz::hudShown("no_display=1\n"));
        QVERIFY(kizz::hudShown("no_display=0\n"));

        QCOMPARE(kizz::frameCap(""), 0);
        QCOMPARE(kizz::frameCap("fps_limit=60,30,0\n"), 60);
        QCOMPARE(kizz::frameCap("fps_limit=59.94\n"), 60);
        QCOMPARE(kizz::frameCap("fps_limit=oops\n"), 0);
    }

    void keepsYourLines()
    {
        const QByteArray mine = "# my file\nposition=top-right\nfps_limit=30 # quiet\ncustom_text=\xff caf\xe9";
        const QByteArray capped = kizz::withHudOption(mine, "fps_limit", "60");
        QCOMPARE(capped, QByteArray("# my file\nposition=top-right\nfps_limit=60\ncustom_text=\xff caf\xe9"));
        const QByteArray hidden = kizz::withHudOption(capped, "no_display", "1");
        QCOMPARE(hidden, capped + "\nno_display=1\n");
        // The last one wins in MangoHud, so that is the one to change
        QCOMPARE(kizz::withHudOption("fps_limit=1\nfps_limit=2\n", "fps_limit", "3"), QByteArray("fps_limit=1\nfps_limit=3\n"));
        QCOMPARE(kizz::withHudOption("", "fps_limit", "60"), QByteArray("fps_limit=60\n"));
    }

    void newFile()
    {
        const QByteArray fresh = kizz::newHudConfig();
        QVERIFY(kizz::hudShown(fresh));
        QCOMPARE(kizz::frameCap(fresh), 0);
        QVERIFY(kizz::hudOption(fresh, "cpu_temp") && kizz::hudOption(fresh, "gpu_temp"));
        QVERIFY(!kizz::hudShown(kizz::withHudOption(fresh, "no_display", "1")));
    }

    void caps()
    {
        QVERIFY(kizz::isKnownCap(0) && kizz::isKnownCap(60));
        QVERIFY(!kizz::isKnownCap(-1) && !kizz::isKnownCap(1));
    }
};

QTEST_GUILESS_MAIN(TestCore)
#include "test_core.moc"
