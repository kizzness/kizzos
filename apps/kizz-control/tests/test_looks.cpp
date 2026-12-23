// Changing the look, with a pretend kizz-style that notes what it was asked
#include "backend.h"

#include <QFile>
#include <QTemporaryDir>
#include <QTest>
#include <memory>

using namespace Qt::StringLiterals;

class TestLooks : public QObject
{
    Q_OBJECT

    QTemporaryDir m_dir;

    void fake(const QByteArray &change)
    {
        const QString path = m_dir.path() + u"/kizz-style"_s;
        QFile f(path);
        QVERIFY(f.open(QIODevice::WriteOnly | QIODevice::Truncate));
        f.write("#!/bin/sh\nif [ \"$1\" = list ]; then echo '{\"current\":\"mix\",\"name\":\"Your mix\",\"looks\":[{\"id\":\"mix\"},{\"id\":\"aqua\"}]}'; exit 0; fi\n"
                "echo \"$*\" >> \"${0%/*}/log\"\n" + change + '\n');
        f.close();
        QVERIFY(f.setPermissions(QFile::ReadOwner | QFile::WriteOwner | QFile::ExeOwner));
    }
    QByteArray log()
    {
        QFile f(m_dir.path() + u"/log"_s);
        return f.open(QIODevice::ReadOnly) ? f.readAll() : QByteArray();
    }
    static bool ready(const Backend &b) { return b.state()[u"looks"_s].toMap()[u"known"_s].toBool(); }

private Q_SLOTS:
    void initTestCase() { qputenv("PATH", m_dir.path().toUtf8() + ":/usr/bin:/bin"); }
    void init() { QFile::remove(m_dir.path() + u"/log"_s); }

    void messages_data()
    {
        QTest::addColumn<QByteArray>("change");
        QTest::addColumn<QString>("said");
        QTest::newRow("worked") << QByteArray("echo 'Aqua is on.'") << u"Aqua is on."_s;
        QTest::newRow("went back") << QByteArray("echo 'It failed. Your old look is back.' >&2; exit 1") << u"It failed. Your old look is back."_s;
        QTest::newRow("half done") << QByteArray("echo 'Use undo to try again.' >&2; exit 3") << u"Use undo to try again."_s;
        QTest::newRow("wrong use") << QByteArray("echo 'usage: kizz-style' >&2; exit 2") << u"The look couldn't be changed."_s;
        QTest::newRow("no text") << QByteArray("exit 1") << u"The look couldn't be changed."_s;
    }
    void messages()
    {
        QFETCH(QByteArray, change);
        QFETCH(QString, said);
        fake(change);
        Backend b(false);
        QTRY_VERIFY(ready(b));
        b.setLook(u"aqua"_s, false);
        QVERIFY(!b.busy().isEmpty());
        QTRY_VERIFY(b.busy().isEmpty());
        QCOMPARE(b.message(), said);
        QCOMPARE(log(), QByteArray("set aqua\n"));
    }
    void onlyKnownLooksAndOneAtATime()
    {
        fake("sleep 1");
        Backend b(false);
        QTRY_VERIFY(ready(b));
        b.setLook(u"--help"_s, false);
        b.setLook(u"goo"_s, false);
        QVERIFY(b.busy().isEmpty());
        b.setLook(u"aqua"_s, true);
        b.setLightEffects(true);
        QTRY_VERIFY_WITH_TIMEOUT(b.busy().isEmpty(), 8000);
        QCOMPARE(log(), QByteArray("set aqua --wallpaper\n"));
        b.undoLook();
        QTRY_COMPARE(log(), QByteArray("set aqua --wallpaper\nundo\n"));
    }
    void closingTheWindowDoesNotCutItOff()
    {
        fake("sleep 1; echo finished >> \"${0%/*}/log\"");
        auto b = std::make_unique<Backend>(false);
        QTRY_VERIFY(ready(*b));
        b->setLook(u"aqua"_s, false);
        QTRY_COMPARE(log(), QByteArray("set aqua\n"));
        b.reset();
        QTRY_COMPARE_WITH_TIMEOUT(log(), QByteArray("set aqua\nfinished\n"), 8000);
    }
};

QTEST_GUILESS_MAIN(TestLooks)
#include "test_looks.moc"
