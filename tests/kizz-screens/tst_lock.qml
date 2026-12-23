// Which lock screen comes up, ours or KDE's? With KDE's real LockScreen.qml and our change in it. Run lock_cases.py first
import QtQuick
import QtTest

Item {
    id: top
    width: 1366
    height: 768

    TestCase {
        name: "Lock"
        when: windowShown

        function test_choice_data() {
            return [
                { tag: "good", which: "ours" },
                { tag: "mistake", which: "kde" },
                { tag: "mistake-inside", which: "kde" },
                { tag: "wrong-property", which: "kde" },
                { tag: "missing", which: "kde" }
            ];
        }
        function test_choice(data) {
            const c = Qt.createComponent(`cases/${data.tag}/LockScreen.qml`);
            compare(c.status, Component.Ready, c.errorString());
            const screen = createTemporaryObject(c, top, { width: 1366, height: 768 });
            verify(screen);
            const face = screen.children[0];
            verify(face.item, "nothing is shown");
            compare(face.item.which, data.which);
            verify(face.item.reached);
            compare(face.item.width, 1366);
            // Typing has to arrive without a click
            face.forceActiveFocus();
            keyClick("a");
            compare(face.item.field.text, "a");
            // The late check must not swap a screen that works
            wait(5500);
            compare(face.item.which, data.which);
        }
    }
}
