// The window's questions, with a pretend kizz-scan that notes what it was asked.
// No raw strings in here: Qt's moc then skips the whole file without an error
#include "backend.h"

#include <QFile>
#include <QSignalSpy>
#include <QTemporaryDir>
#include <QTest>

using namespace Qt::StringLiterals;

class TestBackend : public QObject
{
    Q_OBJECT

    QTemporaryDir m_dir;

    void answer(const QString &name, const QByteArray &data)
    {
        QFile f(m_dir.path() + u'/' + name);
        QVERIFY(f.open(QIODevice::WriteOnly | QIODevice::Truncate));
        f.write(data);
        f.close();
        QVERIFY(f.setPermissions(QFile::ReadOwner | QFile::WriteOwner | QFile::ExeOwner));
    }
    QByteArray log()
    {
        QFile f(m_dir.path() + u"/log"_s);
        return f.open(QIODevice::ReadOnly) ? f.readAll() : QByteArray();
    }

private Q_SLOTS:
    void initTestCase() { qputenv("PATH", m_dir.path().toUtf8() + ":/usr/bin:/bin"); }
    void init()
    {
        QFile::remove(m_dir.path() + u"/log"_s);
        QFile::remove(m_dir.path() + u"/slow"_s);
        // With a file called "slow", a scan goes on until it is stopped
        answer(u"kizz-scan"_s, "#!/bin/sh\nd=\"${0%/*}\"\necho \"$*\" >> \"$d/log\"\n"
                               "if [ \"$2\" = scan ] && [ -e \"$d/slow\" ]; then\n"
                               "  trap 'cat \"$d/slow\"; exit 0' TERM\n"
                               "  echo '{\"done\": 0, \"total\": 9}'; echo '{\"done\": 4, \"total\": 9}'\n"
                               "  while :; do sleep 0.1; done\nfi\ncat \"$d/$2\"\n");
        answer(u"page"_s, "{\"heading\": \"Nothing bad was found\", \"items\": []}\n");
    }

    void lastResults()
    {
        Backend b({}, QString());
        QCOMPARE(log(), QByteArray()); // nothing before the window can be seen
        b.begin();
        QCOMPARE(b.working(), u"page"_s);
        QTRY_COMPARE(b.working(), QString());
        QCOMPARE(b.page().value(u"heading"_s).toString(), u"Nothing bad was found"_s);
        QCOMPARE(log(), "for-window page\n");
    }

    void scanThis()
    {
        answer(u"scan"_s, "{\"done\": 0, \"total\": 2}\n{\"done\": 2, \"total\": 2}\n{\"text\": \"\", \"trouble\": true}\n");
        Backend b({u"/a%20b"_s, u"/c%FF"_s}, QString());
        QSignalSpy done(&b, &Backend::finished);
        b.begin();
        QCOMPARE(b.working(), u"scan"_s);
        QTRY_COMPARE(done.size(), 1);
        QCOMPARE(done.first().at(0).toString(), u"scan"_s);
        QVERIFY(done.first().at(1).toBool());
        QTRY_COMPARE(b.working(), QString());
        QCOMPARE(b.page().value(u"heading"_s).toString(), u"Nothing bad was found"_s);
        QCOMPARE(log(), "for-window scan paths /a%20b /c%FF\nfor-window page\n");
    }

    void progressAndStop()
    {
        answer(u"slow"_s, "{\"text\": \"It was stopped.\"}\n");
        Backend b({}, QString());
        b.scan(u"home"_s);
        b.scan(u"home"_s); // a second click does nothing
        QTRY_COMPARE(b.done(), 4);
        QCOMPARE(b.total(), 9);
        b.stop();
        QVERIFY(b.stopping());
        QTRY_COMPARE(b.message(), u"It was stopped."_s);
        QTRY_COMPARE(b.working(), QString());
        QVERIFY(!b.stopping());
        QCOMPARE(log(), "for-window scan home\nfor-window page\n");
    }

    void stoppedWithoutAWord()
    {
        answer(u"slow"_s, "");
        Backend b({}, QString());
        b.scan(u"home"_s);
        QTRY_COMPARE(b.done(), 4);
        b.stop();
        QTRY_COMPARE(b.message(), u"The scan was stopped before it finished."_s);
    }

    void restoreAndDelete()
    {
        answer(u"restore"_s, "{\"error\": \"There is already a file.\"}\n");
        answer(u"delete"_s, "{\"text\": \"It is deleted.\"}\n");
        Backend b({}, QString());
        b.restore(u"0123abcd"_s);
        QTRY_COMPARE(b.message(), u"There is already a file."_s);
        QVERIFY(b.trouble());
        QTRY_COMPARE(b.working(), QString());
        b.remove(u"0123abcd"_s);
        QTRY_COMPARE(b.message(), u"It is deleted."_s);
        QVERIFY(!b.trouble());
        QTRY_COMPARE(b.working(), QString());
        QCOMPARE(log(), "for-window restore 0123abcd\nfor-window page\nfor-window delete 0123abcd\nfor-window page\n");
    }

    void brokenAnswers()
    {
        answer(u"show"_s, "nonsense");
        Backend b({}, QString());
        b.show(u"/a"_s);
        QTRY_COMPARE(b.message(), u"Kizz Scan stopped unexpectedly."_s);
        QFile::remove(m_dir.path() + u"/kizz-scan"_s);
        b.begin();
        QTRY_COMPARE(b.working(), QString());
        QVERIFY(!b.page().value(u"error"_s).toString().isEmpty());
    }
};

QTEST_GUILESS_MAIN(TestBackend)
#include "test_backend.moc"
