import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Kizz.Backend

ColumnLayout {
    id: page
    signal closeRequested(string key)
    signal pauseRequested(string key)
    signal lowerRequested(string key)

    readonly property var verdict: Backend.verdict
    readonly property var detail: Backend.detail
    // Half a small laptop screen has no room for every number. The rest is
    // still one resize away, and the whole-PC line above always shows all.
    readonly property bool narrow: width < 700
    readonly property var allColumns: [
        { key: "cpu", title: "CPU", width: 52 },
        { key: "mem", title: "Memory", width: 76 },
        { key: "gpu", title: "GPU", width: 52 },
        { key: "disk", title: "Disk", width: 86 }
    ]
    readonly property var columns: narrow ? allColumns.slice(0, 2) : allColumns

    spacing: 0

    // What is going on
    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: false
        Layout.margins: 18
        Layout.topMargin: 14
        Layout.bottomMargin: 12
        spacing: 16

        Rectangle {
            // Colour is never the only sign: the headline says the same.
            Layout.preferredWidth: 5
            Layout.fillHeight: true
            radius: 2.5
            color: page.verdict.level === "problem" ? Theme.accent
                 : page.verdict.level === "notice" ? "#e0a34a"
                 : page.verdict.level === "good" ? "#6fae7d" : Theme.button
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 3
            Accessible.role: Accessible.StaticText
            Accessible.name: page.verdict.headline + ". " + page.verdict.reason
            Text {
                Layout.fillWidth: true
                text: page.verdict.headline
                color: Theme.text
                font.pixelSize: 21
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
            }
            Text {
                Layout.fillWidth: true
                text: page.verdict.reason
                color: Theme.muted
                font.pixelSize: 14
                wrapMode: Text.Wrap
            }
        }
        KButton {
            visible: page.verdict.fix !== ""
            Layout.maximumWidth: 220
            text: page.verdict.fix
            main: true
            onClicked: {
                const key = page.verdict.fixApp
                if (page.verdict.fixKind === "leftovers")
                    Backend.closeLeftovers(key)
                else if (page.verdict.fixKind === "lower")
                    page.lowerRequested(key)
                else
                    page.closeRequested(key)
            }
        }
    }

    // Who has the memory
    Item {
        id: bar
        Layout.fillWidth: true
        Layout.leftMargin: 18
        Layout.rightMargin: 18
        implicitHeight: 52
        visible: Backend.segments.length > 0
        readonly property real room: width - 3 * Math.max(0, Backend.segments.length - 1)
        Accessible.role: Accessible.Grouping
        Accessible.name: "Memory by app"

        Row {
            spacing: 3
            Repeater {
                model: Backend.segments.length
                Rectangle {
                    id: seg
                    required property int index
                    readonly property var info: Backend.segments[index] ?? ({ key: "", name: "", text: "", share: 0 })
                    readonly property bool free: info.key === "free"
                    readonly property bool isApp: info.key !== "" && !free
                    readonly property bool picked: isApp && Backend.selected === info.key
                    width: Math.max(4, bar.room * info.share)
                    height: bar.height
                    radius: Math.min(8, width / 2)
                    color: free ? "#332c2f" : !isApp ? "#40383b"
                         : ["#c01f2f", "#8f2531", "#6f2a33", "#5b3036", "#523338", "#4b3539"][Math.min(index, 5)]
                    border.width: picked ? 2 : 0
                    border.color: "#ffffff"
                    Accessible.role: isApp ? Accessible.Button : Accessible.StaticText
                    Accessible.name: info.name + ", " + info.text
                    Accessible.onPressAction: Backend.select(info.key)

                    Column {
                        visible: seg.width > 56
                        anchors.verticalCenter: parent.verticalCenter
                        x: 10
                        width: seg.width - 13
                        Text {
                            width: parent.width
                            text: seg.info.name
                            color: seg.isApp ? "#ffffff" : Theme.muted
                            font.pixelSize: 13
                            font.weight: seg.isApp ? Font.DemiBold : Font.Normal
                            elide: Text.ElideRight
                        }
                        Text {
                            width: parent.width
                            text: seg.info.text
                            color: seg.isApp ? "#ffffff" : Theme.muted
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }
                    }
                    HoverHandler { id: segHover }
                    TapHandler { enabled: seg.isApp; onTapped: Backend.select(seg.info.key) }
                    ToolTip.visible: segHover.hovered
                    ToolTip.delay: 400
                    ToolTip.text: seg.info.name + ", " + seg.info.text
                }
            }
        }
    }

    // The whole PC
    Row {
        Layout.fillWidth: true
        Layout.leftMargin: 18
        Layout.rightMargin: 18
        Layout.topMargin: 9
        Layout.bottomMargin: 9
        spacing: page.narrow ? 16 : 24
        Repeater {
            model: Backend.meters.length
            Row {
                id: meter
                required property int index
                readonly property var info: Backend.meters[index]
                spacing: 6
                Accessible.role: Accessible.StaticText
                Accessible.name: info.spoken
                Accessible.description: info.hint
                Text { text: meter.info.name; color: Theme.muted; font.pixelSize: 14 }
                Text {
                    text: meter.info.value
                    color: Theme.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                HoverHandler { id: meterHover }
                ToolTip.visible: meterHover.hovered
                ToolTip.delay: 400
                ToolTip.text: info.hint
            }
        }
    }

    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: "#1affffff" }

    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: 0

        // Every app
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredWidth: 480
            spacing: 0

            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 8
                Layout.rightMargin: 24
                spacing: 0
                Text {
                    Layout.fillWidth: true
                    leftPadding: 32
                    text: "App"
                    color: Theme.muted
                    font.pixelSize: 13
                }
                Repeater {
                    model: page.columns
                    AbstractButton {
                        id: head
                        required property var modelData
                        readonly property bool current: Backend.sortKey === modelData.key
                        implicitWidth: modelData.width
                        implicitHeight: 32
                        text: modelData.title
                        onClicked: Backend.sortBy(modelData.key)
                        Accessible.name: "Sort by " + text
                        contentItem: Text {
                            text: head.text
                            color: head.current ? Theme.text : Theme.muted
                            font.pixelSize: 13
                            font.weight: head.current ? Font.DemiBold : Font.Normal
                            font.underline: head.hovered
                            horizontalAlignment: Text.AlignRight
                            verticalAlignment: Text.AlignVCenter
                        }
                        background: Rectangle {
                            color: "transparent"
                            radius: 6
                            border.width: head.visualFocus ? 2 : 0
                            border.color: "#ffffff"
                        }
                    }
                }
            }

            ListView {
                id: list
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: 8
                Layout.rightMargin: 4
                Layout.bottomMargin: 6
                clip: true
                model: Backend.rows
                activeFocusOnTab: true
                keyNavigationEnabled: false
                boundsBehavior: Flickable.StopAtBounds
                reuseItems: true
                // The ring appears once the keyboard is used, not on a click.
                property bool keyed: false
                onActiveFocusChanged: if (activeFocus) keyed = true
                Component.onCompleted: { forceActiveFocus(); keyed = false }
                Keys.onPressed: event => { keyed = true; event.accepted = false }
                Accessible.role: Accessible.List
                Accessible.name: "Apps"

                function step(by) {
                    Backend.selectNext(by)
                    const row = Backend.rowOf(Backend.selected)
                    if (row >= 0)
                        positionViewAtIndex(row, ListView.Contain)
                }
                Keys.onUpPressed: step(-1)
                Keys.onDownPressed: step(1)
                Keys.onRightPressed: Backend.setExpanded(Backend.selected, true)
                Keys.onLeftPressed: Backend.setExpanded(Backend.selected, false)
                Keys.onSpacePressed: Backend.toggle(Backend.selected)
                Keys.onReturnPressed: Backend.toggle(Backend.selected)
                Keys.onDeletePressed: if (page.detail.canAct) page.closeRequested(Backend.selected)

                ScrollBar.vertical: KScrollBar {}
                delegate: AppRow {
                    width: list.width - 10
                    columns: page.columns
                    focusShown: list.activeFocus && list.keyed
                    onClicked: { list.forceActiveFocus(); list.keyed = false }
                }
            }
        }

        Rectangle { Layout.fillHeight: true; implicitWidth: 1; color: "#1affffff" }

        // The chosen app
        Flickable {
            id: side
            readonly property int wide: page.narrow ? 236 : 280
            Layout.preferredWidth: wide
            Layout.minimumWidth: wide
            Layout.maximumWidth: wide
            Layout.fillHeight: true
            contentHeight: info.implicitHeight + 28
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: KScrollBar {}

            ColumnLayout {
                id: info
                x: 16
                y: 14
                width: side.width - 34
                spacing: 2

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    AppIcon { iconName: page.detail.icon; appName: page.detail.name; Layout.preferredWidth: 34; Layout.preferredHeight: 34 }
                    Text {
                        Layout.fillWidth: true
                        text: page.detail.name
                        color: Theme.text
                        font.pixelSize: 18
                        font.weight: Font.DemiBold
                        wrapMode: Text.Wrap
                    }
                }
                Answer { question: "What is it doing?"; answer: page.detail.doing + (page.detail.vram ? " It holds " + page.detail.vram + " of graphics memory." : "") }
                Answer { question: "Why is it running?"; answer: page.detail.why }
                Answer { question: "If you close it"; answer: page.detail.lose }

                GridLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: 14
                    visible: page.detail.canAct
                    columns: 2
                    columnSpacing: 8
                    rowSpacing: 8
                    KButton {
                        Layout.columnSpan: 2
                        Layout.fillWidth: true
                        visible: page.detail.leftovers > 0
                        main: true
                        text: page.detail.allLeft ? "Close leftovers" : "Close only the leftovers"
                        onClicked: Backend.closeLeftovers(page.detail.key)
                    }
                    KButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        visible: !page.detail.allLeft
                        text: page.detail.paused ? "Resume" : "Pause"
                        onClicked: page.detail.paused ? Backend.resumeApp(page.detail.key) : page.pauseRequested(page.detail.key)
                    }
                    KButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1
                        visible: !page.detail.allLeft
                        main: page.detail.leftovers === 0
                        text: "Close app"
                        onClicked: page.closeRequested(page.detail.key)
                    }
                    KButton {
                        Layout.columnSpan: 2
                        Layout.fillWidth: true
                        visible: !page.detail.allLeft
                        enabled: !page.detail.lowered
                        text: page.detail.lowered ? "Other apps go first" : "Lower priority"
                        onClicked: page.lowerRequested(page.detail.key)
                    }
                }
                Text {
                    Layout.fillWidth: true
                    Layout.topMargin: 12
                    text: "Can't see yet: network per app, sound, unsaved work." + (page.detail.unseen ? " " + page.detail.unseen : "")
                    color: Theme.muted
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                }
            }
        }
    }
}
