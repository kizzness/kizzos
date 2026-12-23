// The "Storage and health" card, with a pretend kizz-care that notes what it was asked.
// No raw strings in here: Qt's moc then skips the whole file without an error
#include "backend.h"
#include "care.h"

#include <QFile>
#include <QTemporaryDir>
#include <QTest>
#include <memory>

using namespace Qt::StringLiterals;

class TestCare : public QObject
{
    Q_OBJECT

    QTemporaryDir m_dir;

    void fake(const QByteArray &storage, const QByteArray &health, const QByteArray &cleaning)
    {
        const auto write = [this](const QString &name, const QByteArray &data) {
            QFile f(m_dir.path() + u'/' + name);
            QVERIFY(f.open(QIODevice::WriteOnly | QIODevice::Truncate));
            f.write(data);
            f.close();
            QVERIFY(f.setPermissions(QFile::ReadOwner | QFile::WriteOwner | QFile::ExeOwner));
        };
        write(u"storage"_s, storage);
        write(u"health"_s, health);
        write(u"kizz-care"_s, "#!/bin/sh\nd=\"${0%/*}\"\ncase \"$1\" in storage|health) cat \"$d/$1\"; exit 0;; esac\necho \"$*\" >> \"$d/log\"\n" + cleaning + '\n');
    }
    QByteArray log()
    {
        QFile f(m_dir.path() + u"/log"_s);
        return f.open(QIODevice::ReadOnly) ? f.readAll() : QByteArray();
    }

private Q_SLOTS:
    void initTestCase() { qputenv("PATH", m_dir.path().toUtf8() + ":/usr/bin:/bin"); }
    void init() { QFile::remove(m_dir.path() + u"/log"_s); }

    void storage()
    {
        const auto s = kizz::parseStorage(kizz::demoStorage());
        QVERIFY(s[u"known"_s].toBool());
        QCOMPARE(s[u"space"_s].toString(), u"71.0 GB of 119.0 GB is free."_s);
        QVERIFY(!s.contains(u"history"_s));
        QCOMPARE(s[u"downloads"_s].toStringList().size(), 2);
        const auto items = s[u"items"_s].toList();
        QCOMPARE(items.size(), 5);
        QCOMPARE(items[0].toMap()[u"size"_s].toString(), u"1.4 GB"_s);
        QVERIFY(!items[0].toMap()[u"empty"_s].toBool());
        // The reason takes the place of the note, and it can't be ticked
        QCOMPARE(items[2].toMap()[u"note"_s].toString(), u"Close Brave first, then measure again."_s);
        QVERIFY(items[2].toMap()[u"empty"_s].toBool() && items[2].toMap()[u"size"_s].toString().isEmpty());
        QVERIFY(items[3].toMap()[u"empty"_s].toBool());
        QCOMPARE(items[4].toMap()[u"size"_s].toString(), u"Size unknown"_s);
        QCOMPARE(kizz::parseStorage("{\"history\": 2000000000, \"items\": []}")[u"history"_s].toString(), u"Earlier versions of your files use 2.0 GB."_s);
        for (const char *bad : {"", "nonsense", "[]", "{\"items\": {}}", "{\"items\": [5, {\"id\": \"--json\"}]}"})
            QVERIFY(!kizz::parseStorage(bad)[u"known"_s].toBool());
    }

    void health()
    {
        const auto h = kizz::parseHealth(kizz::demoHealth());
        const auto lines = h[u"lines"_s].toList();
        QCOMPARE(lines.size(), 3);
        QVERIFY(h[u"calm"_s].toString().isEmpty());
        QVERIFY(lines[0].toMap()[u"problem"_s].toBool() && !lines[0].toMap()[u"resume"_s].toBool());
        QVERIFY(lines[0].toMap()[u"detail"_s].toString().isEmpty());
        QCOMPARE(lines[2].toMap()[u"detail"_s].toString(), u"bluetooth.service: Bluetooth service"_s);
        QVERIFY(!lines[1].toMap()[u"problem"_s].toBool() && lines[1].toMap()[u"resume"_s].toBool());
        // Fine: one calm line, also when something couldn't be checked
        const auto calm = kizz::parseHealth("{\"summary\": \"No problems found. Couldn't check: drive.\", \"checks\": [{\"id\": \"drive\", \"status\": \"unknown\", \"text\": \"x\"}]}");
        QCOMPARE(calm[u"calm"_s].toString(), u"No problems found. Couldn't check: drive."_s);
        QVERIFY(calm[u"lines"_s].toList().isEmpty());
        // No answer never looks fine
        for (const char *bad : {"", "nonsense", "[]", "{\"summary\": \"No problems found.\"}"})
            QCOMPARE(kizz::parseHealth(bad)[u"calm"_s].toString(), u"Couldn't check the computer's health."_s);
    }

    void cleaning()
    {
        fake(kizz::demoStorage(), kizz::demoHealth(), "echo '{\"text\": \"Deleted 1.4 GB. 1 thing stayed.\"}'; exit 1");
        Backend b(false);
        QTRY_COMPARE(b.state()[u"health"_s].toMap()[u"lines"_s].toList().size(), 3);
        b.clean({u"trash"_s}); // nothing was measured yet
        QVERIFY(b.busy().isEmpty());
        b.measureStorage();
        QTRY_COMPARE(b.storage().size(), 5);
        QTRY_VERIFY(b.busy().isEmpty());
        b.clean({u"--help"_s, u"browser"_s, u"apps"_s}); // unknown, not ready, empty
        QVERIFY(b.busy().isEmpty());
        b.clean({u"trash"_s, u"--help"_s, u"runtimes"_s});
        QVERIFY(!b.busy().isEmpty());
        QTRY_COMPARE(b.message(), u"Deleted 1.4 GB. 1 thing stayed."_s);
        QCOMPARE(log(), QByteArray("clean --json --measured-at 1.000000 trash runtimes\n"));
        QTRY_VERIFY(b.busy().isEmpty());
    }

    void noAnswer()
    {
        fake("", "", "exit 2");
        Backend b(false);
        QTRY_COMPARE(b.state()[u"health"_s].toMap()[u"calm"_s].toString(), u"Couldn't check the computer's health."_s);
        b.measureStorage();
        QTRY_COMPARE(b.message(), u"The storage couldn't be measured."_s);
        QVERIFY(b.busy().isEmpty() && b.storage().isEmpty());
    }

    void closingTheWindowDoesNotCutItOff()
    {
        fake(kizz::demoStorage(), kizz::demoHealth(), "sleep 1; echo finished >> \"$d/log\"");
        auto b = std::make_unique<Backend>(false);
        b->measureStorage();
        QTRY_VERIFY(!b->storage().isEmpty() && b->busy().isEmpty());
        b->clean({u"trash"_s});
        QTRY_VERIFY(log().startsWith("clean"));
        b.reset();
        QTRY_VERIFY_WITH_TIMEOUT(log().endsWith("finished\n"), 8000);
    }
};

QTEST_GUILESS_MAIN(TestCare)
#include "test_care.moc"
