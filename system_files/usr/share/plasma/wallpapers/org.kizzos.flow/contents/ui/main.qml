import QtQuick
import org.kde.plasma.plasmoid
import org.kde.taskmanager as TaskManager

WallpaperItem {
    id: root

    // One slow clock drives everything. When it stops, nothing is redrawn at all.
    property real t: 0
    property bool covered: false
    readonly property bool moving: root.configuration.Animate !== false && !covered

    function checkCovered() {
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
        onDataChanged: Qt.callLater(root.checkCovered)
        onCountChanged: Qt.callLater(root.checkCovered)
    }

    Timer {
        interval: 40 // 25 pictures a second is plenty for something this slow
        repeat: true
        running: root.moving
        onTriggered: root.t += 0.04
    }

    // The pictures only have the part of the drawing that isn't empty: 'high900' of its 900 lines, starting at 'top900'
    component Wave: Image {
        required property real top900
        required property real high900
        required property real drift
        width: root.width * 1.25
        height: root.height * 1.25 * high900 / 900
        y: drift + root.height * 1.25 * top900 / 900
    }

    Item {
        anchors.fill: parent
        clip: true

        Image {
            anchors.fill: parent
            source: "../images/back.png"
            fillMode: Image.PreserveAspectCrop
        }
        Wave {
            top900: 155
            high900: 685
            x: -parent.width * (0.125 + 0.055 * Math.sin(root.t * 0.21))
            drift: -parent.height * (0.125 + 0.03 * Math.cos(root.t * 0.17))
            source: "../images/wave1.png"
        }
        Wave {
            top900: 355
            high900: 345
            x: -parent.width * (0.125 - 0.05 * Math.sin(root.t * 0.16 + 1))
            drift: -parent.height * (0.125 + 0.035 * Math.sin(root.t * 0.19))
            source: "../images/wave2.png"
        }
        Repeater {
            // across, down, size (parts of the screen height), speed
            model: [[0.16, 0.71, 0.12, 0.5], [0.23, 0.58, 0.05, 0.8], [0.45, 0.19, 0.075, 0.62],
                    [0.83, 0.71, 0.155, 0.42], [0.74, 0.82, 0.058, 0.75], [0.61, 0.28, 0.04, 0.9]]
            Image {
                required property var modelData
                required property int index
                width: root.height * modelData[2]
                height: width
                x: root.width * modelData[0] - width / 2 + root.height * 0.008 * Math.cos(root.t * modelData[3] * 0.7 + index)
                y: root.height * modelData[1] - height / 2 + root.height * 0.025 * Math.sin(root.t * modelData[3] + index * 1.7)
                source: "../images/bubble.png"
                sourceSize: Qt.size(208, 208)
            }
        }
    }
}
