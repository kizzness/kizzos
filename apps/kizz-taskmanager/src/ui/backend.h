// Connects the collector to the window. Everything the QML shows comes from
// here as ready-made text, so wording lives in one language.
#pragma once

#include "actions.h"
#include "history.h"
#include "monitor.h"
#include "rowmodel.h"
#include "startup.h"
#include "verdict.h"

#include <QObject>
#include <QSet>
#include <QTimer>
#include <QVariant>
#include <QWindow>

#include <memory>

class Backend : public QObject
{
    Q_OBJECT
    Q_PROPERTY(bool demo READ demo CONSTANT)
    Q_PROPERTY(bool ready READ ready NOTIFY frameChanged)
    Q_PROPERTY(QVariantMap verdict READ verdict NOTIFY frameChanged)
    Q_PROPERTY(QVariantList meters READ meters NOTIFY frameChanged)
    Q_PROPERTY(QVariantList segments READ segments NOTIFY frameChanged)
    Q_PROPERTY(QVariantMap detail READ detail NOTIFY frameChanged)
    Q_PROPERTY(QVariantList guard READ guard NOTIFY frameChanged)
    Q_PROPERTY(QVariantList startup READ startup NOTIFY startupChanged)
    Q_PROPERTY(QVariantList history READ history NOTIFY historyChanged)
    Q_PROPERTY(RowModel *rows READ rows CONSTANT)
    Q_PROPERTY(QString sortKey READ sortKey NOTIFY frameChanged)
    Q_PROPERTY(QString selected READ selected NOTIFY frameChanged)

public:
    static constexpr int kRefreshMs = 2000;
    static constexpr int kForceOfferMs = 5000;

    explicit Backend(bool demo, const QString &demoScene = {}, QObject *parent = nullptr);
    ~Backend() override;

    // Starts measuring while the window can be seen and stops when it can't.
    void watch(QWindow *window);
    bool running() const { return m_timer.isActive(); }

    bool demo() const { return m_demo; }
    bool ready() const { return m_frame != nullptr; }
    QVariantMap verdict() const;
    QVariantList meters() const;
    QVariantList segments() const;
    QVariantMap detail() const;
    QVariantList guard() const;
    QVariantList startup() const { return m_startupItems; }
    QVariantList history() const;
    RowModel *rows() { return &m_rows; }
    QString sortKey() const { return m_sort; }
    QString selected() const { return m_selected; }

    Q_INVOKABLE void select(const QString &app);
    Q_INVOKABLE void selectNext(int step);
    Q_INVOKABLE int rowOf(const QString &app) const;
    Q_INVOKABLE void toggle(const QString &app);
    Q_INVOKABLE void setExpanded(const QString &app, bool expanded);
    Q_INVOKABLE void sortBy(const QString &key);

    Q_INVOKABLE void closeApp(const QString &app);
    Q_INVOKABLE void closeLeftovers(const QString &app);
    Q_INVOKABLE void forceClose();
    Q_INVOKABLE void pauseApp(const QString &app);
    Q_INVOKABLE void resumeApp(const QString &app);
    Q_INVOKABLE void lowerApp(const QString &app);

    Q_INVOKABLE void reloadStartup();
    Q_INVOKABLE void setStartup(const QString &id, bool enabled);

    Q_INVOKABLE QString nameOf(const QString &app) const;

Q_SIGNALS:
    void frameChanged();
    void startupChanged();
    void historyChanged();
    // A short result, shown at the bottom of the window.
    void notice(const QString &text);
    // It didn't close by itself. Ask before doing it the hard way.
    void forceOffered(const QString &name);

protected:
    bool eventFilter(QObject *object, QEvent *event) override;

private:
    void setRunning(bool running);
    void refresh();
    void accept(std::shared_ptr<const kizz::Frame> frame);
    void rebuildRows();
    void askToClose(const QString &name, const std::vector<kizz::ProcId> &ask, const std::vector<kizz::ProcId> &all);
    const kizz::App *app(const QString &key) const;
    QString icon(const std::string &name) const;
    bool blockedByDemo();

    const bool m_demo;
    kizz::ProcReader m_reader;
    kizz::KernelSignalPort m_port;
    kizz::Actions m_actions;
    kizz::Startup m_startup;
    std::unique_ptr<kizz::Monitor> m_monitor; // used by one background job at a time
    std::shared_ptr<const kizz::Frame> m_frame;
    kizz::Verdict m_verdict;
    kizz::History m_history;
    RowModel m_rows;
    QTimer m_timer;
    QWindow *m_window = nullptr;
    bool m_measuring = false;

    QString m_sort = QStringLiteral("mem");
    QString m_selected;
    QSet<QString> m_expanded;
    QVariantList m_startupItems;
    mutable QHash<QString, bool> m_iconKnown;

    int m_closing = 0; // counts close requests, so an old timer stays silent
    QString m_closingName;
    std::vector<kizz::ProcId> m_closingTargets;
};
