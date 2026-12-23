# Kizz Scan window

What "Kizz Scan" in the Start menu and "Scan this" in Files open. Three scans on the left, on the right everything that was
found and is still there: files that were set aside, and files that were left where they are.

It decides nothing itself. It asks `kizz-scan for-window ...`, which answers in JSON with every sentence ready:

| Question | Answer |
|---|---|
| `page` | the heading, the list and the notes below it |
| `scan downloads`, `scan home`, `scan folder`, `scan paths PATH...` | lines with `done` and `total`, then the result. SIGTERM stops it |
| `restore ID`, `delete ID` | only files that were set aside, only by their ID from the list |
| `show PATH` | opens the folder in Files |

Paths are percent-encoded, so a name that isn't valid text survives the trip. Names are only ever shown as plain text.

`kizz-scan window` starts this window. If it can't start or shows nothing within 20 seconds, the kdialog windows are used
instead. It writes `open` to its output once it can be seen. Closing it stops a scan.

Try it: `kizz-scan-window --demo found` (or `clean`, `scanning`). Add `--screenshot FILE` for a picture.
