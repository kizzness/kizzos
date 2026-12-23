# Who does kizzOS talk to in a day?

A test machine starts, signs in and is left alone for almost five hours. The mouse only moves now and then, so the screen doesn't lock,
except for 15 minutes in every hour. After two hours the clock jumps to the next day, and 80 minutes later by eight more days, so daily
and weekly jobs run. The list of names at the end comes from `tests/kizz-net/contacts.py`.

It isn't covered: Steam, a browser that is open, sleep, a laptop's battery, and what is said inside of encrypted connections. kizzOS can't
look for its own updates here, because the test image has no address to look at.

`.github/workflows/day.yml` runs it with an image that is already built.
