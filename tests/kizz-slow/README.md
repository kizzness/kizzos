# Ten slowdowns

Starts a test machine, makes it slow in ten ways and asks `kizz-taskmanager --say` why. At least 9 answers have to be right,
and between them it has to say that everything is fine. The log has every answer, look for `slow:`.

After that, `guard.py` opens seven real windows, closes them while their apps keep running, and has a rule to close them all but one.
Background Guard may only close the one that does nothing. The others play sound, download, have unsaved changes, keep the PC
awake, have no rule, or refuse to quit. Look for `guard:`.

Last, `reader.py` switches the screen reader on, opens each of our apps and the Start menu, and fails if a button or field has no
name. It also prints what the reader said. Look for `reader:`.

The apps are pretend ones (`work.py`), started in units of their own like Plasma does. What they do is real: processor, memory and drive.
Not covered: a hot processor that slows itself down, a slow network, and the graphics card.
