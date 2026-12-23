// Loads the loading screen with the real Qt and Kirigami. A mistake there would show KDE's own instead.
// Usage: copy build_files/boot/Splash.qml next to this file, then QT_QPA_PLATFORM=offscreen qmltestrunner -input tst_splash.qml
import QtQuick
import QtTest

Item {
    id: screen
    width: 1366
    height: 768

    TestCase {
        name: "Splash"
        when: windowShown

        function test_loads() {
            const c = Qt.createComponent("Splash.qml");
            compare(c.status, Component.Ready, c.errorString());
            const o = c.createObject(screen, { width: 1366, height: 768, stage: 0 });
            verify(o, "It wasn't created");
            const content = o.children[0];
            compare(content.opacity, 0);
            compare(content.width % 2, 0);
            compare(content.x, (1366 - content.width) / 2);
            for (let s = 1; s <= 6; s++)
                o.stage = s;
            tryCompare(content, "opacity", 1);
            o.destroy();
        }
    }
}
