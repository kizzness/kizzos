#include "rowmodel.h"

#include <QSet>

namespace {
enum Role { Key = Qt::UserRole, App, IsApp, Name, Sub, Icon, Cpu, Mem, Gpu, Disk, CpuHeavy, MemHeavy, GpuHeavy, Expandable, Expanded, Leftover, Spoken };
}

int RowModel::rowCount(const QModelIndex &parent) const
{
    return parent.isValid() ? 0 : static_cast<int>(m_rows.size());
}

QVariant RowModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid() || index.row() < 0 || index.row() >= m_rows.size())
        return {};
    const Row &r = m_rows[index.row()];
    switch (role) {
    case Key: return r.key;
    case App: return r.app;
    case IsApp: return r.isApp;
    case Qt::DisplayRole:
    case Name: return r.name;
    case Sub: return r.sub;
    case Icon: return r.icon;
    case Cpu: return r.cpu;
    case Mem: return r.mem;
    case Gpu: return r.gpu;
    case Disk: return r.disk;
    case CpuHeavy: return r.cpuHeavy;
    case MemHeavy: return r.memHeavy;
    case GpuHeavy: return r.gpuHeavy;
    case Expandable: return r.expandable;
    case Expanded: return r.expanded;
    case Leftover: return r.leftover;
    case Spoken: return r.spoken;
    }
    return {};
}

QHash<int, QByteArray> RowModel::roleNames() const
{
    return {{Key, "key"}, {App, "app"}, {IsApp, "isApp"}, {Name, "name"}, {Sub, "sub"}, {Icon, "iconName"},
            {Cpu, "cpu"}, {Mem, "mem"}, {Gpu, "gpu"}, {Disk, "disk"}, {CpuHeavy, "cpuHeavy"}, {MemHeavy, "memHeavy"},
            {GpuHeavy, "gpuHeavy"}, {Expandable, "expandable"}, {Expanded, "expanded"}, {Leftover, "leftover"}, {Spoken, "spoken"}};
}

void RowModel::sync(const QList<Row> &wanted)
{
    QSet<QString> keep;
    for (const Row &r : wanted)
        keep.insert(r.key);
    for (int i = static_cast<int>(m_rows.size()) - 1; i >= 0; --i) {
        if (!keep.contains(m_rows[i].key)) {
            beginRemoveRows({}, i, i);
            m_rows.removeAt(i);
            endRemoveRows();
        }
    }
    for (int i = 0; i < wanted.size(); ++i) {
        int from = i;
        while (from < m_rows.size() && m_rows[from].key != wanted[i].key)
            ++from;
        if (from == m_rows.size()) {
            beginInsertRows({}, i, i);
            m_rows.insert(i, wanted[i]);
            endInsertRows();
            continue;
        }
        if (from != i) {
            beginMoveRows({}, from, from, {}, i);
            m_rows.move(from, i);
            endMoveRows();
        }
        if (m_rows[i] != wanted[i]) {
            m_rows[i] = wanted[i];
            Q_EMIT dataChanged(index(i), index(i));
        }
    }
}
