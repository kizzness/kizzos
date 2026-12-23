// SPDX-License-Identifier: GPL-2.0-or-later
// An icon that pops out while it is pointed at
import QtQuick
import org.kde.kirigami as Kirigami

Kirigami.Icon {
    id: icon

    property bool hot: false
    property real popped: 1.12

    onHotChanged: {
        spring.stop();
        spring.to = hot ? popped : 1;
        if (spring.off) {
            scale = spring.to;
        } else {
            spring.start();
        }
    }

    Spring {
        id: spring
        target: icon
    }
}
