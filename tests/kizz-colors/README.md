# Our windows follow the look's colors (after 0.3)
Control Center, Audio and Game Mode take their colors from the system palette, which Plasma fills from the look's color scheme.

- `Theme.qml` (the same file in all three): system palette instead of fixed colors. New: `accentText`, for text on the accent color.
- `PushButton`, `Tile`, `Tick`, `Choice` and Game Mode's text field use `accentText` where they sit on the accent color.
- The shine on `PushButton` and `Tile` is a little weaker, because white on the light top of an accent button was below 4.5:1 in every look when the mouse was over it.
- `tests/kizz-colors/test_colors.py`: every text color on every background in all seven looks is at least 4.5:1.

In the mix: the window goes from #211719 to #21171a, the accent from #d02031 to #be1c2c (the scheme's selection color). The rest is the same.

Merge: copy `apps` and `tests` over the repository and add `python3 tests/kizz-colors/test_colors.py` to the quick tests. The changed files
were made from commit 55a636f.

Not proven: nothing here was compiled or run in Plasma. To check on a real desktop: Control Center in Aqua, and whether an open window
changes along with a switch. `--demo --screenshot` without Plasma now shows Qt's own default colors.

## Task Manager
Its `Theme.qml` has the same base colors and mixes the rest (lines, hover, memory bar) from them, so no other file has a fixed color.
`accentText` now means text on the accent color, as in the other apps. The old meaning, numbers that stand out, is called `loud`.
In the memory bar the text is black or white, whichever can be read better. The accent button no longer gets lighter towards the top.
The test repeats the sums from `Theme.qml` in Python, so it doesn't prove that Qt gives the same result.
