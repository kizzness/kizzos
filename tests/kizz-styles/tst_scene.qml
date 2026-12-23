// Loads the backgrounds of the looks with the real Qt. A mistake there gives a black desktop and no message.
// Usage: copy the wallpaper's contents/ui/main.qml next to this file as Scene.qml, then
// QT_QPA_PLATFORM=offscreen qmltestrunner -import stub -input tst_scene.qml
import QtQuick
import QtTest

Item {
    id: screen
    width: 1366
    height: 768

    TestCase {
        name: "Scene"
        when: windowShown

        function test_loads_data() {
            return ["bare", "current", "gummy", "glass", "aqua", "goo"].map(k => ({ tag: k }));
        }
        function test_loads(data) {
            const c = Qt.createComponent("Scene.qml");
            compare(c.status, Component.Ready, c.errorString());
            const o = c.createObject(screen, { width: 1366, height: 768, configuration: { Scene: data.tag, Animate: false } });
            verify(o, "It wasn't created");
            compare(o.scene, data.tag);
            verify(o.children.some(i => i.width === 1366 && i.height === 768), "Nothing fills the screen");
            o.destroy();
        }
    }
}
