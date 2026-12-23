import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    property alias cfg_Animate: animate.checked

    QQC2.CheckBox {
        id: animate
        Kirigami.FormData.label: "Movement:"
        text: "Move the waves and bubbles"
    }
}
