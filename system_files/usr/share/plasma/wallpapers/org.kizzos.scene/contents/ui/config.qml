import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    property string cfg_Scene
    property alias cfg_Animate: animate.checked

    QQC2.ComboBox {
        id: picture
        Kirigami.FormData.label: "Picture:"
        textRole: "text"
        valueRole: "value"
        model: [
            { text: "Bare", value: "bare" },
            { text: "Current", value: "current" },
            { text: "Gummy", value: "gummy" },
            { text: "Glass", value: "glass" },
            { text: "Aqua (moving)", value: "aqua" },
            { text: "Goo (moving)", value: "goo" }
        ]
        currentIndex: model.findIndex(item => item.value === cfg_Scene)
        onActivated: cfg_Scene = currentValue
    }
    QQC2.CheckBox {
        id: animate
        Kirigami.FormData.label: "Movement:"
        text: "Move the bubbles"
        enabled: cfg_Scene === "aqua" || cfg_Scene === "goo"
    }
}
