// The lock screen with a mistake in our files has to show KDE's. fallback.py makes the folders next to this file
import QtQuick
import QtTest

Item {
    id: top
    width: 400
    height: 300

    TestCase {
        name: "Fallback"
        when: windowShown

        function test_which_data() {
            return [
                { tag: "fine", shown: "ours" },
                { tag: "broken", shown: "KDE's" }, // a mistake in a file that ours uses
                { tag: "missing", shown: "KDE's" }
            ];
        }
        function test_which(data) {
            const component = Qt.createComponent(`fallback/${data.tag}/LockScreen.qml`);
            compare(component.status, Component.Ready, component.errorString());
            const screen = component.createObject(top, { width: 400, height: 300 });
            tryVerify(() => screen.children[0].item !== null, 3000, "nothing is on the screen");
            compare(screen.children[0].item.which, data.shown);
            compare(screen.children[0].item.width, 400);
            screen.destroy();
        }
    }
}
