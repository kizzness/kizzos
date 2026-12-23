#pragma once

#include <QAbstractListModel>

// One line of the app list: an app, or one of its parts when unfolded.
struct Row {
    QString key;
    QString app; // key of the app it belongs to
    bool isApp = true;
    QString name;
    QString sub;
    QString icon;
    QString cpu, mem, gpu, disk;
    bool cpuHeavy = false, memHeavy = false, gpuHeavy = false;
    bool expandable = false;
    bool expanded = false;
    bool leftover = false;
    QString spoken; // for screen readers
    bool operator==(const Row &) const = default;
};

// Changes only what changed, so the list keeps its scroll position and focus
// while numbers and order move every two seconds.
class RowModel : public QAbstractListModel
{
    Q_OBJECT
public:
    using QAbstractListModel::QAbstractListModel;

    int rowCount(const QModelIndex &parent = {}) const override;
    QVariant data(const QModelIndex &index, int role) const override;
    QHash<int, QByteArray> roleNames() const override;

    void sync(const QList<Row> &wanted);
    const QList<Row> &rows() const { return m_rows; }

private:
    QList<Row> m_rows;
};
