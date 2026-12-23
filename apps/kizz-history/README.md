# File History window

The window behind "Earlier versions" and "Find deleted files here" in Files. The list is on the left, the chosen version
with "Open a copy" and "Restore" on the right.

It decides nothing itself. It asks `kizz-history for-window earlier|deleted|open|restore PATH [ID]`, which answers in JSON
with every sentence ready. PATH is percent-encoded, so a name that isn't valid text survives the trip.

`kizz-history earlier PATH` starts this window. If it can't start, crashes before its first picture, or shows nothing
within 20 seconds, the kdialog windows are used instead. It writes `open` to its output once it can be seen.

Try it: `kizz-history-window --demo earlier` (or `deleted`, `empty`). Add `--screenshot FILE` for a picture.
