# Our own lock and sign-in screens

The clock in the corner, the card with the account and the password, and the round buttons, as in the picture the user approved on
2026-12-23 (`Mockups/own-screens-2026-12-23.png` in the vault).

## How it works
KDE's lock screen and sign-in screen are both built from the same small parts (`org.kde.breeze.components`). We replace only those parts.
Checking passwords, wrong passwords, Caps Lock, keyboard layouts and choosing an account stay KDE's code.

- **Lock screen:** `lockscreen/kizz` holds copies of KDE's lock screen files that use our parts. KDE's `LockScreen.qml` loads that folder.
  All its other files stay untouched and come up if ours fail.
- **Sign-in screen:** it is compiled into KDE's program, which looks for the parts in `QML_IMPORT_PATH` first. `kizzos-signin` starts it with our folder.

## If something is wrong
| What | What happens |
|---|---|
| KDE isn't 6.8.x or its files look different, while building | that screen stays KDE's, with a warning in the build log |
| Our lock screen can't be loaded | KDE's own lock screen comes up instead |
| Our sign-in screen has a mistake, crashes, or isn't ready after 40 seconds | `kizzos-signin` starts KDE's own. After two failures in a row it goes straight to KDE's until an update brings other files |

KDE's lock program also has a built-in emergency screen (a blue one). Don't rely on it: in the first test (run 51394929606,
pictures 21 to 21d) it never accepted the right password. The source of 6.8.4 fits that: `Greeter.qml` answers as soon as it's asked for the
password, but `promptInternal` in `pamauthenticator.cpp` only remembers the question after that, so the answer is dropped.

Not covered: a mistake that loads fine but looks or behaves wrong. The pictures are for that.

## Tests
- `lock_cases.py` with `tst_lock.qml`: KDE's real `LockScreen.qml` with our change, and four kinds of mistakes behind it. Needs only Qt, takes seconds.
- `test_screens.py`: putting it in, refusing, and every kind of failure of the sign-in screen with a stand-in program. No Linux needed.
- `check_image.sh` with `tst_screens.qml`: in the finished image, with its real Qt and Plasma. Three screen sizes, three accounts, messages, typing.
- `drive.py` 18 to 19c and 21 to 21d: real machine, wrong password, Caps Lock, right password, then the same with a mistake put into our files.
  `watch.sh` says in the log which screen was really shown.
