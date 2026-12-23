// Runs the pop-out code with real Qt and Kirigami, on a button built like KDE's. Needs no Plasma.
// Usage: copy the widget's contents/ui folder next to this file, then
// QT_QPA_PLATFORM=offscreen qmltestrunner -input tst_pop.qml
import QtQuick
import QtTest
import org.kde.kirigami as Kirigami
import "ui" as Pops

Item {
    width: 200
    height: 100

    Item {
        id: button
        property bool highlighted: false
        property bool badge: false
        x: 50; y: 20; width: 50; height: 60

        Loader {
            id: area
            x: 5; y: 11; width: 40; height: 37
            active: button.badge
            sourceComponent: Item {}
            Kirigami.Icon {
                id: picture
                anchors.fill: parent
                source: "folder"
            }
        }
        Pops.Pop {
            id: pop
            task: button
            box: area
            icon: picture
        }
    }

    TestCase {
        name: "Pop"
        when: windowShown

        SignalSpy {
            id: frames
            signalName: "frameSwapped"
        }

        // Where the icon really is on screen, in the button
        function shown(): rect {
            return picture.mapToItem(button, 0, 0, picture.width, picture.height);
        }

        function verifyBox(x: real, y: real, w: real, h: real): void {
            const box = shown();
            fuzzyCompare(box.x, x, 0.1);
            fuzzyCompare(box.y, y, 0.1);
            fuzzyCompare(box.width, w, 0.1);
            fuzzyCompare(box.height, h, 0.1);
        }

        function cleanup(): void {
            button.highlighted = false;
            wait(500);
            button.badge = false;
            verifyBox(5, 11, 40, 37);
            compare(picture.scale, 1);
            compare(area.scale, 1);
        }

        function test_popsAndReturns_data(): var {
            return [{ tag: "plain", badge: false }, { tag: "with a badge", badge: true }];
        }

        function test_popsAndReturns(data: var): void {
            button.badge = data.badge;
            button.highlighted = true;
            wait(500);
            // 1.42 times as large, standing on the same line
            verifyBox(25 - 20 * 1.42, 48 - 37 * 1.42, 40 * 1.42, 37 * 1.42);
            compare(picture.scale, 1); // drawn at full size, so it's sharp. With a badge the area is scaled
        }

        function test_quickPass(): void {
            for (let i = 0; i < 6; i++) {
                button.highlighted = !button.highlighted;
                wait(15);
            }
        }

        function test_nothingIsDrawnAtRest_data(): var {
            return [{ tag: "at rest", on: false }, { tag: "popped", on: true }];
        }

        function test_nothingIsDrawnAtRest(data: var): void {
            button.highlighted = data.on;
            wait(800);
            frames.target = button.Window.window;
            frames.clear();
            wait(500);
            compare(frames.count, 0);
            frames.target = null;
        }
    }
}
