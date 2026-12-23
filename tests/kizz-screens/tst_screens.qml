// Our card, clock and buttons with the real Qt and Plasma, put together the way KDE's lock and sign-in screens do it.
// Run by check_image.sh. Pictures go to /out. Without graphics acceleration they have no blur and no shadows
import QtQuick
import QtQuick.Layouts
import QtTest
import org.kde.breeze.components
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents3
import org.kde.plasma.extras as PlasmaExtras

Item {
    id: top
    width: 1366
    height: 768

    Component {
        id: screenComponent
        Rectangle {
            id: screen
            property bool uiVisible: true
            property int accounts: 1
            property alias card: login
            property alias clock: clock
            property alias box: passwordBox
            property alias button: loginButton
            property int logins: 0
            color: "#7a1420"
            Kirigami.Theme.inherit: false
            Kirigami.Theme.colorSet: Kirigami.Theme.Complementary

            Clock {
                id: clock
                property Item shadow: null
                anchors.horizontalCenter: parent.horizontalCenter
                y: login.userList.y / 2 - height / 2
            }
            ListModel {
                id: users
                Component.onCompleted: {
                    for (const name of ["kizz", "Somebody with quite a long name", "Third"].slice(0, screen.accounts))
                        append({ name: name.toLowerCase(), realName: name, icon: "" });
                }
            }
            SessionManagementScreen {
                id: login
                property Item mainPasswordBox: passwordBox
                width: parent.width
                height: parent.height + Kirigami.Units.gridUnit * 3
                opacity: screen.uiVisible ? 1 : 0
                showUserList: userList.y > 0
                userListModel: users
                actionItems: [
                    ActionButton { text: "Slee&p"; icon.name: "system-suspend" },
                    ActionButton { text: "Restart"; icon.name: "system-reboot" },
                    ActionButton { text: "Hidden"; visible: false },
                    ActionButton { text: "Shut Down"; icon.name: "system-shutdown" }
                ]
                RowLayout {
                    Layout.fillWidth: true
                    PlasmaExtras.PasswordField {
                        id: passwordBox
                        Layout.fillWidth: true
                        placeholderText: "Password"
                        focus: true
                        onAccepted: screen.logins++
                    }
                    PlasmaComponents3.Button {
                        id: loginButton
                        Layout.preferredHeight: passwordBox.implicitHeight
                        Layout.preferredWidth: loginButton.Layout.preferredHeight
                        icon.name: "go-next"
                        onClicked: screen.logins++
                    }
                }
            }
        }
    }

    TestCase {
        name: "Screens"
        when: windowShown

        function part(item, name) {
            const found = findChild(item, name);
            verify(found, name + " isn't there");
            return found;
        }
        function area(item, screen) {
            return item.mapToItem(screen, Qt.rect(0, 0, item.width, item.height));
        }
        function inside(a, b, what) {
            verify(a.x >= b.x - 1 && a.y >= b.y - 1 && a.x + a.width <= b.x + b.width + 1 && a.y + a.height <= b.y + b.height + 1, `${what}: ${a} isn't inside of ${b}`);
        }
        function apart(a, b, what) {
            verify(a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y, `${what}: ${a} is over ${b}`);
        }

        function test_layout_data() {
            return [
                { tag: "laptop", w: 1366, h: 768, accounts: 1 },
                { tag: "full-hd", w: 1920, h: 1080, accounts: 1 },
                { tag: "small", w: 1024, h: 600, accounts: 1 },
                { tag: "three-accounts", w: 1366, h: 768, accounts: 3 }
            ];
        }
        function test_layout(data) {
            top.width = data.w; top.height = data.h;
            const screen = createTemporaryObject(screenComponent, top, { width: data.w, height: data.h, accounts: data.accounts });
            verify(screen);
            wait(600);
            const whole = Qt.rect(0, 0, data.w, data.h);
            const card = area(part(screen, "card"), screen), box = area(screen.box, screen), button = area(screen.button, screen);
            inside(card, whole, "card");
            inside(box, card, "password field");
            inside(button, card, "button");
            inside(area(part(screen, "userList"), screen), card, "accounts");
            inside(area(part(screen, "message").parent, screen), card, "message");
            // The field's shape reaches around the button
            const shape = area(screen.box.background, screen);
            inside(button, shape, "button in the field");
            verify(shape.height >= 40, "the field kept KDE's look");
            const buttons = area(part(screen, "buttons"), screen), small = area(part(screen, "smallClock"), screen);
            inside(buttons, whole, "round buttons");
            inside(small, whole, "small clock");
            apart(buttons, card, "round buttons"); apart(small, card, "small clock");
            compare(part(screen, "bigClock").visible, false);
            compare(screen.card.userList.count, data.accounts);
            const list = screen.card.userList;
            if (data.accounts > 1) {
                verify(list.userItemWidth * 3 <= list.width, "a neighbor is cut off");
                inside(area(list.itemAtIndex(1), screen), card, "second account");
            }
            compare(part(screen, "hint").text, "Enter your password");
            grabImage(screen).save(`/out/${data.tag}-card.png`);
            screen.uiVisible = false;
            wait(1000);
            const big = area(part(screen, "bigClock"), screen);
            inside(big, whole, "big clock");
            verify(big.width > 100 && big.height > 80, "the big clock is empty");
            grabImage(screen).save(`/out/${data.tag}-clock.png`);
        }
        function test_message() {
            const screen = createTemporaryObject(screenComponent, top, { width: 1366, height: 768 });
            wait(300);
            const before = area(part(screen, "card"), screen);
            screen.card.notificationMessage = "Caps Lock is on";
            wait(100);
            compare(part(screen, "hint").visible, false);
            compare(area(part(screen, "card"), screen).y, before.y);
            grabImage(screen).save("/out/message.png");
            screen.card.notificationMessage = "Caps Lock is on • Login Failed, with a very long explanation that needs more than one line on the card";
            wait(100);
            inside(area(part(screen, "message"), screen), area(part(screen, "card"), screen), "long message");
        }
        function test_typing() {
            const screen = createTemporaryObject(screenComponent, top, { width: 1366, height: 768 });
            wait(300);
            screen.box.forceActiveFocus();
            keyClick("a"); keyClick("b");
            compare(screen.box.text, "ab");
            verify(screen.box.echoMode === TextInput.Password);
            keyClick(Qt.Key_Return);
            compare(screen.logins, 1);
            mouseClick(screen.button);
            compare(screen.logins, 2);
        }
        function test_accounts() {
            const screen = createTemporaryObject(screenComponent, top, { width: 1366, height: 768, accounts: 3 });
            wait(300);
            compare(screen.card.userList.selectedUser, "kizz");
            screen.card.userList.incrementCurrentIndex();
            compare(screen.card.userList.selectedUser, "somebody with quite a long name");
        }
        function test_picture() {
            // KDE's own general picture counts as none
            const face = createTemporaryQmlObject('import org.kde.breeze.components; UserDelegate { width: 150; height: 150; name: "éva"; userName: "eva"; avatarPath: "qrc:/x/.face.icon" }', top);
            compare(face.hasPicture, false);
            compare(face.letter, "É");
        }
    }
}
