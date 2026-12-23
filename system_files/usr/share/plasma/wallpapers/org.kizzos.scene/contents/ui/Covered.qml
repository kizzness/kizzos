import QtQuick
import org.kde.taskmanager as TaskManager

// True while a maximized or full-screen window hides the wallpaper
Item {
    id: root

    property bool covered: false

    function check() {
        const roles = TaskManager.AbstractTasksModel;
        for (let i = 0; i < tasks.count; i++) {
            const at = tasks.index(i, 0);
            if (tasks.data(at, roles.IsWindow) && !tasks.data(at, roles.IsMinimized)
                    && (tasks.data(at, roles.IsMaximized) || tasks.data(at, roles.IsFullScreen))) {
                covered = true;
                return;
            }
        }
        covered = false;
    }

    TaskManager.VirtualDesktopInfo { id: desks }
    TaskManager.ActivityInfo { id: activities }
    TaskManager.TasksModel {
        id: tasks
        groupMode: TaskManager.TasksModel.GroupDisabled
        filterByVirtualDesktop: true
        virtualDesktop: desks.currentDesktop
        filterByActivity: true
        activity: activities.currentActivity
        onDataChanged: Qt.callLater(root.check)
        onCountChanged: Qt.callLater(root.check)
    }
}
