# Ten slowdowns

Starts a test machine, makes it slow in ten ways and asks `kizz-taskmanager --say` why. At least 9 answers have to be right,
and between them it has to say that everything is fine. The log has every answer, look for `slow:`.

The apps are pretend ones (`work.py`), started in units of their own like Plasma does. What they do is real: processor, memory and drive.
Not covered: a hot processor that slows itself down, a slow network, and the graphics card.
