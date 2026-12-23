import QtQuick
import QtQuick.Layouts

Item {
    width: 400; height: 300
    ColumnLayout {
        width: 400
        GridLayout {
            visible: false
            columns: 2
            uniformCellWidths: true
            Layout.fillWidth: true
            Repeater { model: 0; delegate: Rectangle { Layout.fillWidth: true; implicitHeight: 10 } }
        }
    }
    Timer { interval: 500; running: true; onTriggered: Qt.quit() }
}
