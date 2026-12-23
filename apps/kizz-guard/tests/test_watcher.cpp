// The background part on a private message bus, started by dbus-run-session. Never on the real one: it takes KWin's name.
#include "watcher.h"

#include <QDBusConnection>
#include <QDBusMessage>
#include <QJsonDocument>
#include <QTest>

using namespace Qt::StringLiterals;
using namespace kizz::guard;

class FakeKWin : public QObject
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.kde.kwin.Scripting")

public:
    QStringList calls;

public Q_SLOTS:
    Q_SCRIPTABLE bool isScriptLoaded(const QString &name) { return name == "kizzos-guard"_L1; }
    Q_SCRIPTABLE bool unloadScript(const QString &name)
    {
        calls << u"unload "_s + name;
        return true;
    }
    Q_SCRIPTABLE void start() { calls << u"start"_s; }
};

class TestWatcher : public QObject
{
    Q_OBJECT

private Q_SLOTS:
    void onlyKWinIsBelieved()
    {
        QDBusConnection bus = QDBusConnection::connectToBus(QDBusConnection::SessionBus, u"kwin"_s);
        QDBusConnection stranger = QDBusConnection::connectToBus(QDBusConnection::SessionBus, u"stranger"_s);
        QVERIFY(bus.isConnected() && stranger.isConnected());
        FakeKWin kwin;
        QVERIFY(bus.registerObject(u"/Scripting"_s, &kwin, QDBusConnection::ExportScriptableSlots));
        QVERIFY(bus.registerService(u"org.kde.KWin"_s));

        Watcher watcher;
        QString error;
        QVERIFY2(watcher.start(&error), qPrintable(error));
        Watcher second;
        QVERIFY(!second.start(&error));

        const auto known = [&] { return QJsonDocument::fromJson(watcher.Status().toUtf8())["windowsKnown"_L1].toBool(); };
        const auto send = [](QDBusConnection &from, const QString &report) {
            QDBusMessage call = QDBusMessage::createMethodCall(u"org.kizzos.Guard"_s, u"/Guard"_s, u"org.kizzos.Guard"_s, u"Windows"_s);
            call << report;
            from.call(call, QDBus::BlockWithGui, 5000);
        };
        const QString report = QString::fromLatin1(R"({"version":1,"windows":[],"closed":null})");
        QVERIFY(!known());
        send(stranger, report);
        QVERIFY(!known());
        QTRY_VERIFY(kwin.calls.contains(u"start"_s)); // it asked for a report by itself
        QCOMPARE(kwin.calls.first(), u"unload kizzos-guard"_s);
        send(bus, report);
        QVERIFY(known());
        send(stranger, u"nonsense"_s);
        QVERIFY(known());
        send(bus, u"nonsense"_s);
        QVERIFY(!known());

        send(bus, report);
        QVERIFY(known());
        QVERIFY(bus.unregisterService(u"org.kde.KWin"_s));
        QTRY_VERIFY(!known()); // KWin is gone, so nothing is known any more
        QVERIFY(!watcher.Answer(u"x"_s, true));
    }
};

QTEST_GUILESS_MAIN(TestWatcher)
#include "test_watcher.moc"
