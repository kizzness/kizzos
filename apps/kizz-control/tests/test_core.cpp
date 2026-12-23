#include "cleanup.h"
#include "parse.h"

#include <QDir>
#include <QFile>
#include <QTemporaryDir>
#include <QTest>
#include <QUrl>

using namespace Qt::StringLiterals;

class TestCore : public QObject
{
    Q_OBJECT

    static void write(const QString &path, const QByteArray &data)
    {
        QVERIFY(QDir().mkpath(QFileInfo(path).path()));
        QFile f(path);
        QVERIFY(f.open(QIODevice::WriteOnly));
        f.write(data);
    }

private Q_SLOTS:
    void volume()
    {
        QCOMPARE(kizz::parseVolume(u"Volume: 0.45\n"_s)->percent, 45);
        QVERIFY(!kizz::parseVolume(u"Volume: 0.45\n"_s)->muted);
        QVERIFY(kizz::parseVolume(u"Volume: 1.00 [MUTED]"_s)->muted);
        QVERIFY(!kizz::parseVolume(u""_s));
    }

    void wifi()
    {
        const auto on = kizz::parseWifi(u"ethernet:unavailable:\nwifi:connected:My\\:Net\nwifi-p2p:disconnected:\n"_s);
        QCOMPARE(on[u"network"_s].toString(), u"My:Net"_s);
        QVERIFY(on[u"present"_s].toBool());
        QVERIFY(kizz::parseWifi(u"wifi:disconnected:\n"_s)[u"network"_s].toString().isEmpty());
        QVERIFY(!kizz::parseWifi(u"ethernet:connected:Wired\n"_s)[u"present"_s].toBool());
    }

    void vpn()
    {
        QCOMPARE(kizz::parseVpn(u"Home:802-11-wireless\nProtonVPN NL#1:wireguard\n"_s), u"ProtonVPN NL#1"_s);
        QVERIFY(kizz::parseVpn(u"Home:802-11-wireless\npvpn-killswitch:dummy\n"_s).isEmpty());
    }

    void bus()
    {
        QCOMPARE(kizz::parseBusValue("{\"type\":\"b\",\"data\":true}").toBool(), true);
        QCOMPARE(kizz::parseBusValue("{\"type\":\"as\",\"data\":[\"display0\"]}").toStringList(), QStringList{u"display0"_s});
        QVERIFY(!kizz::parseBusValue("").isValid());
    }

    void system()
    {
        const auto normal = kizz::parseSystem(R"({"deployments":[{"booted":true,"version":"2"},{"booted":false,"version":"1"}]})");
        QVERIFY(normal[u"canUndo"_s].toBool() && !normal[u"restart"_s].toBool());
        QCOMPARE(normal[u"undoTo"_s].toString(), u"1"_s);
        // An update is waiting: undo would throw that away instead, so it isn't offered
        const auto waiting = kizz::parseSystem(R"({"deployments":[{"staged":true,"version":"3"},{"booted":true,"version":"2"},{"version":"1"}]})");
        QVERIFY(waiting[u"restart"_s].toBool() && !waiting[u"canUndo"_s].toBool());
        QVERIFY(!kizz::parseSystem("nonsense")[u"known"_s].toBool());
        QVERIFY(!kizz::parseSystem(R"({"deployments":[{"booted":true}]})")[u"canUndo"_s].toBool());
    }

    void looks()
    {
        // As kizz-style prints it. One string per line: moc lost the class with this as one long string
        const auto s = kizz::parseLooks(R"({"current": "bare", "name": "Bare", "effects": "light", "wallpaper": "own", "canUndo": true, "unfinished": false,)"
            R"("looks": [{"id": "mix", "name": "Your mix", "note": "Dark", "dark": true, "moves": true, "preview": "", "current": false},)"
            R"({"id": "bare", "name": "Bare", "note": "Flat", "dark": true, "moves": false, "preview": "/usr/share/a b#1.png", "current": true},)"
            R"({"id": "--help", "name": "Odd"}, 5]})");
        QVERIFY(s[u"known"_s].toBool() && s[u"canUndo"_s].toBool() && !s[u"unfinished"_s].toBool());
        QCOMPARE(s[u"effects"_s].toString(), u"light"_s);
        const auto list = s[u"looks"_s].toList();
        QCOMPARE(list.size(), 2);
        QCOMPARE(QUrl(list[1].toMap()[u"preview"_s].toString()).toLocalFile(), u"/usr/share/a b#1.png"_s);
        // Another theme: no current look, but the list still works
        QVERIFY(kizz::parseLooks(R"({"current": null, "looks": [{"id": "mix"}]})")[u"known"_s].toBool());
        for (const char *bad : {"", "nonsense", "[]", R"({"looks": {}})"})
            QVERIFY(!kizz::parseLooks(bad)[u"known"_s].toBool());
    }

    void sizes()
    {
        QCOMPARE(kizz::sizeText(0), u"Empty"_s);
        QCOMPARE(kizz::sizeText(5), u"Less than 1 MB"_s);
        QCOMPARE(kizz::sizeText(86'000'000), u"86 MB"_s);
        QCOMPARE(kizz::sizeText(1'400'000'000), u"1.4 GB"_s);
    }

    void cleaningStaysInside()
    {
        QTemporaryDir tmp;
        const QString home = tmp.path() + u"/home"_s, keep = tmp.path() + u"/keep"_s;
        write(keep + u"/project.rbxl"_s, "precious");
        write(home + u"/.local/share/Trash/files/a/b.txt"_s, "12345");
        write(home + u"/.local/share/Trash/files/.hidden"_s, "123");
        write(home + u"/Documents/notes.md"_s, "mine");
        QVERIFY(QFile::link(keep, home + u"/.local/share/Trash/files/link"_s));
        // A cache folder that is itself a link must not be emptied
        QVERIFY(QDir().mkpath(home + u"/.cache"_s));
        QVERIFY(QFile::link(keep, home + u"/.cache/thumbnails"_s));

        const auto items = kizz::cleanItems(home);
        QCOMPARE(kizz::folderSize(items[0].folders[0]), 8);
        QCOMPARE(kizz::emptyFolder(items[0].folders[0]), 0);
        QVERIFY(QDir(items[0].folders[0]).isEmpty(QDir::AllEntries | QDir::Hidden | QDir::System | QDir::NoDotAndDotDot));
        QCOMPARE(kizz::folderSize(items[1].folders[0]), 0);
        QCOMPARE(kizz::emptyFolder(items[1].folders[0]), 1);
        QVERIFY(QFile::exists(keep + u"/project.rbxl"_s));
        QVERIFY(QFile::exists(home + u"/Documents/notes.md"_s));
        for (const auto &item : items)
            for (const QString &folder : item.folders)
                QVERIFY(folder.startsWith(home + u"/."_s));
        QCOMPARE(kizz::emptyFolder(home + u"/missing"_s), 0);
    }
};

QTEST_GUILESS_MAIN(TestCore)
#include "test_core.moc"
