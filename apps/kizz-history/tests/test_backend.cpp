// The window's questions, with a pretend kizz-history that notes what it was asked.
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
        answer(u"kizz-history"_s, "#!/bin/sh\nd=\"${0%/*}\"\necho \"$*\" >> \"$d/log\"\ncat \"$d/$2\"\n");
        answer(u"earlier"_s, "{\"heading\": \"a.txt\", \"items\": [{\"file\": \"/a%FF\", \"id\": \"v1\"}]}");
    }

    void list()
    {
        Backend b(u"earlier"_s, u"/home/a%20b"_s, false);
        QCOMPARE(b.working(), u"list"_s);
        QTRY_COMPARE(b.working(), QString());
        QCOMPARE(b.page().value(u"heading"_s).toString(), u"a.txt"_s);
        QCOMPARE(log(), "for-window earlier /home/a%20b\n");
    }

    void restoreAndLookAgain()
    {
        answer(u"restore"_s, "{\"text\": \"It is back.\", \"trouble\": false}");
        Backend b(u"earlier"_s, u"/a"_s, false);
        QTRY_COMPARE(b.working(), QString());
        QSignalSpy done(&b, &Backend::restored);
        b.restore(u"/a%FF"_s, u"v1"_s);
        b.restore(u"/a%FF"_s, u"v1"_s); // a second click does nothing
        QTRY_COMPARE(done.size(), 1);
        QCOMPARE(done.first().first().toBool(), false);
        QTRY_COMPARE(b.working(), QString());
        QCOMPARE(b.message(), u"It is back."_s);
        QCOMPARE(log(), "for-window earlier /a\nfor-window restore /a%FF v1\nfor-window earlier /a\n");
    }

    void errors()
    {
        answer(u"restore"_s, "{\"error\": \"The drive is full.\"}");
        Backend b(u"earlier"_s, u"/a"_s, false);
        QTRY_COMPARE(b.working(), QString());
        b.restore(u"/a"_s, u"v1"_s);
        QTRY_COMPARE(b.message(), u"The drive is full."_s);
        QVERIFY(b.trouble());
        QCOMPARE(b.page().value(u"heading"_s).toString(), u"a.txt"_s);
        answer(u"open"_s, "nonsense");
        b.openCopy(u"/a"_s, u"v1"_s);
        QTRY_COMPARE(b.message(), u"File History stopped unexpectedly."_s);
    }

    void missingProgram()
    {
        QFile::remove(m_dir.path() + u"/kizz-history"_s);
        Backend b(u"earlier"_s, u"/a"_s, false);
        QTRY_COMPARE(b.working(), QString());
        QVERIFY(!b.page().value(u"error"_s).toString().isEmpty());
    }
};

QTEST_GUILESS_MAIN(TestBackend)
#include "test_backend.moc"
