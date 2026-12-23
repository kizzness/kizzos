# Ten slowdowns

Starts a test machine, makes it slow in ten ways and asks `kizz-taskmanager --say` why. At least 9 answers have to be right,
and between them it has to say that everything is fine. The log has every answer, look for `slow:`.

The two "busy drive" cases use four programs that read without a pause. With one program, as in the first version of this test,
Task Manager says "Your PC is running well", because its rule needs 60% waiting. Measured on 23 December 2026, on a drive held at 100 MB/s:

| Programs reading | Small read, middle | Small read, slow one | Programs wait | Task Manager |
| --- | --- | --- | --- | --- |
| 0 | 0.8 ms | 2.9 ms | 0% | running well |
| 1 | 4.7 ms | 12.6 ms | 48% | running well |
| 2 | 6.5 ms | 15.9 ms | 64% | names the app |
| 8 | 23.6 ms | 56.3 ms | 88% | names the app |

So one program that reads all the time isn't mentioned, though small reads take about six times as long. This is one run on a pretend
drive. Nobody measured yet how it feels on a real one. The log shows these numbers again each time.

After that, `guard.py` opens seven real windows, closes them while their apps keep running, and has a rule to close them all but one.
Background Guard may only close the one that does nothing. The others play sound, download, have unsaved changes, keep the PC
awake, have no rule, or refuse to quit. Look for `guard:`.

Last, `reader.py` switches the screen reader on, opens each of our apps and the Start menu, and fails if a button or field has no
name. It also prints what the reader said. Look for `reader:`.

The apps are pretend ones (`work.py`), started in units of their own like Plasma does. What they do is real: processor, memory and drive.
Not covered: a hot processor that slows itself down, a slow network, and the graphics card.
