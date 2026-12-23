#include "marks.h"

#include <QDateTime>
#include <QFile>
#include <QFileInfo>
#include <QTemporaryDir>
#include <QTest>

using namespace Qt::StringLiterals;

class TestMarks : public QObject
{
    Q_OBJECT

private Q_SLOTS:
    void marks()
    {
        QTemporaryDir tmp;
        const QString path = tmp.filePath(u"my file.txt"_s), list = tmp.filePath(u"list"_s);
        QFile f(path);
        QVERIFY(f.open(QIODevice::WriteOnly));
        f.write("hello");
        f.close();
        const QByteArray time = QByteArray::number(QFileInfo(path).lastModified().toMSecsSinceEpoch());
        const auto save = [&](const QByteArray &result) {
            QFile l(list);
            if (l.open(QIODevice::WriteOnly))
                l.write("broken line\n" + result + " 5 " + time + ' ' + QFile::encodeName(path).toPercentEncoding("/") + '\n');
        };
        save("danger");
        QCOMPARE(readMarks(list).size(), 1);
        QCOMPARE(iconsFor(readMarks(list), path), QStringList{u"emblem-error"_s});
        save("clean");
        const Marks clean = readMarks(list);
        QCOMPARE(iconsFor(clean, path), QStringList{u"emblem-success"_s});
        QVERIFY(iconsFor(clean, tmp.filePath(u"other"_s)).isEmpty());
        // A changed file loses its mark until the next scan
        QVERIFY(f.open(QIODevice::Append));
        f.write("!");
        f.close();
        QVERIFY(iconsFor(clean, path).isEmpty());
        QVERIFY(readMarks(tmp.filePath(u"missing"_s)).isEmpty());
    }
};

QTEST_GUILESS_MAIN(TestMarks)
#include "test_marks.moc"
