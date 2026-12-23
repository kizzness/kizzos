// The layer between the collector and the window.
#include "backend.h"

#include <QAbstractItemModelTester>
#include <QRandomGenerator>
#include <QSignalSpy>
#include <QTest>
#include <QWindow>

#include <algorithm>

class TestBackend : public QObject
{
    Q_OBJECT
private Q_SLOTS:
    // The list must end up right whatever moves, appears or goes away.
    void rowsFollowAnyChange()
    {
        RowModel model;
        QAbstractItemModelTester tester(&model, QAbstractItemModelTester::FailureReportingMode::QtTest);
        QRandomGenerator random(7);
        for (int round = 0; round < 300; ++round) {
            QList<Row> want;
            for (int i = 0; i < 12; ++i) {
                if (random.bounded(3) == 0)
                    continue;
                Row r;
                r.key = QString::number(i);
                r.cpu = QString::number(random.bounded(4));
                want.insert(random.bounded(want.size() + 1), r);
            }
            model.sync(want);
            QCOMPARE(model.rows(), want);
        }
    }
    void unchangedRowsStayQuiet()
    {
        RowModel model;
        Row r;
        r.key = QStringLiteral("a");
        model.sync({r});
        QSignalSpy changed(&model, &QAbstractItemModel::dataChanged), moved(&model, &QAbstractItemModel::rowsMoved);
        model.sync({r});
        QCOMPARE(changed.count() + moved.count(), 0);
        r.cpu = QStringLiteral("5%");
        model.sync({r});
        QCOMPARE(changed.count(), 1);
    }

    void measuresOnlyWhileVisible()
    {
        Backend backend(false);
        QWindow window;
        backend.watch(&window);
        QVERIFY(!backend.running());
        QSignalSpy frames(&backend, &Backend::frameChanged);
        window.show();
        QTRY_VERIFY(backend.running());
        QTRY_VERIFY_WITH_TIMEOUT(frames.count() >= 3, 8000);

        window.showMinimized();
        QTRY_VERIFY(!backend.running());
        QTest::qWait(500); // one that was already on its way may still land
        const auto before = frames.count();
        QTest::qWait(Backend::kRefreshMs * 2);
        QCOMPARE(frames.count(), before);

        window.showNormal();
        QTRY_VERIFY(backend.running());
        QTRY_VERIFY(frames.count() > before);
        window.hide();
        QTRY_VERIFY(!backend.running());
    }

    void demoNeverTouchesAnything()
    {
        Backend backend(true, QStringLiteral("busy"));
        QSignalSpy notices(&backend, &Backend::notice);
        const QString app = backend.selected();
        QVERIFY(!app.isEmpty());
        backend.closeApp(app);
        backend.pauseApp(app);
        backend.lowerApp(app);
        backend.setGuardRule(app, QStringLiteral("close"));
        backend.answerGuard(QStringLiteral("1"), true);
        QCOMPARE(notices.count(), 5);
        for (const auto &n : notices)
            QVERIFY(n.at(0).toString().contains(QStringLiteral("sample data")));
    }

    void systemAndSelfHaveNoActions()
    {
        Backend backend(true, QStringLiteral("busy"));
        for (const char *key : {"system", "self"}) {
            backend.select(QString::fromLatin1(key));
            QCOMPARE(backend.selected(), QString::fromLatin1(key));
            QCOMPARE(backend.detail().value(QStringLiteral("canAct")).toBool(), false);
            QSignalSpy notices(&backend, &Backend::notice);
            backend.closeApp(backend.selected());
            backend.pauseApp(backend.selected());
            QCOMPARE(notices.count(), 0);
        }
    }

    // Hidden numbers must reach the window as a dash.
    void hiddenNumbersAreDashes()
    {
        Backend backend(true, QStringLiteral("busy"));
        const auto &rows = backend.rows()->rows();
        const auto tab = std::find_if(rows.begin(), rows.end(), [](const Row &r) { return r.name == QStringLiteral("Tab or page"); });
        QVERIFY(tab != rows.end());
        QCOMPARE(tab->gpu, QString(QChar(0x2014)));
        QCOMPARE(tab->disk, QString(QChar(0x2014)));
        QVERIFY(tab->spoken.contains(QStringLiteral("graphics unknown")));
    }

    void showsWhatBackgroundGuardSays()
    {
        Backend backend(true, QStringLiteral("busy"));
        const auto before = backend.guard();
        QVERIFY(!backend.guardOn());
        backend.acceptGuard(R"({"version":1,"watching":true,"rulesOk":true,"rulesProblem":"","apps":[
            {"key":"app:b","name":"B","rule":"none","protected":true,"protectedReason":"Never.","state":"background","text":"x","ask":null},
            {"key":"app:a","name":"A","rule":"ask","protected":false,"protectedReason":"","state":"asking","text":"Still running.","ask":"7"}]})");
        QVERIFY(backend.guardOn());
        QCOMPARE(backend.guard().size(), 2);
        const QVariantMap first = backend.guard().at(0).toMap(), second = backend.guard().at(1).toMap();
        QCOMPARE(first[QStringLiteral("key")].toString(), QStringLiteral("app:a"));
        QCOMPARE(first[QStringLiteral("ask")].toString(), QStringLiteral("7"));
        QCOMPARE(second[QStringLiteral("text")].toString(), QStringLiteral("Never."));
        QVERIFY(second[QStringLiteral("locked")].toBool());
        // Without an answer the page goes back to our own guesses
        for (const char *none : {"", "{}", R"({"version":2,"watching":true})", R"({"version":1,"watching":false})"}) {
            backend.acceptGuard(none);
            QVERIFY(!backend.guardOn());
            QCOMPARE(backend.guard(), before);
        }
    }

    void memoryBarAddsUp()
    {
        for (const char *scene : {"busy", "calm"}) {
            Backend backend(true, QString::fromLatin1(scene));
            double sum = 0;
            for (const QVariant &s : backend.segments())
                sum += s.toMap().value(QStringLiteral("share")).toDouble();
            QVERIFY(qAbs(sum - 1.0) < 0.001);
        }
    }
};

QTEST_MAIN(TestBackend)
#include "test_backend.moc"
