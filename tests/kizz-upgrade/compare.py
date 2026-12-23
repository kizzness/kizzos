"""Compares the settings recorded before and after an update.

A snapshot is what upgrade.py read from the machine. A value that couldn't be read is None, and None never passes.
"""
PASSED, FAILED, NOT_CHECKED, ACCEPTED = "passed", "FAILED", "NOT CHECKED", "accepted"
TASKBAR = "org.kde.plasma.icontasks"
OWN = [("shortcuts", "Own keyboard shortcuts"), ("colours", "Chosen colour scheme"), ("note", "File in the home folder"),
       ("editor", "Chosen app for text files")]


class Report:
    def __init__(self):
        self.lines, self.notes = [], []

    def add(self, status, name, detail=""):
        self.lines.append((status, name, detail))
        print(f"  {status}: {name}{': ' + detail if detail else ''}", flush=True)

    def check(self, name, problem):
        """problem is an empty text when all is well"""
        self.add(FAILED if problem else PASSED, name, problem)

    def note(self, title, text):
        """Goes at the end of the result file. The same text is written once"""
        if (title, text) not in self.notes:
            self.notes.append((title, text))
            print(f"    {title}:\n" + "\n".join("      " + line for line in text.splitlines()), flush=True)

    def title(self, text):
        self.lines.append((None, text, ""))
        print(f"\n{text}", flush=True)

    def count(self, status):
        return sum(1 for line in self.lines if line[0] == status)

    def verdict(self):
        failed, unchecked = self.count(FAILED), self.count(NOT_CHECKED)
        if failed or not self.count(PASSED):
            return f"FAILED: {failed} checks failed, {unchecked} were not checked"
        if unchecked:
            return f"PASSED, BUT INCOMPLETE: {unchecked} checks were not made"
        accepted = self.count(ACCEPTED)
        return "PASSED: everything was checked" + (f", {accepted} known failures of the test machine were accepted" if accepted else "")

    def text(self):
        out = [self.verdict()]
        for status, name, detail in self.lines:
            if status is None:
                out += ["", name]
            else:
                out.append(f"  {status}: {name}{': ' + detail if detail else ''}")
        for title, text in self.notes:
            out += ["", title] + ["  " + line for line in text.splitlines()]
        return "\n".join(out) + "\n"


def panels(snapshot):
    """The list of panels, or None when it couldn't be read"""
    try:
        found = snapshot["desktop"]["panels"]
        for panel in found:
            for widget in panel["widgets"]:
                widget["id"], widget["type"]
        return found or None
    except (KeyError, TypeError):
        return None


def taskbars(snapshot):
    """(panel, taskbar widget) pairs"""
    return [(p, w) for p in panels(snapshot) or [] for w in p["widgets"] if w["type"] == TASKBAR]


def pins(snapshot):
    """Pinned apps in order, or None. With several taskbars, all of them one after another"""
    lists = [w.get("pins") for _, w in taskbars(snapshot)]
    if not lists or any(not isinstance(x, list) or not all(isinstance(p, str) for p in x) for x in lists):
        return None
    return [p for x in lists for p in x]


def wallpaper(snapshot):
    try:
        return [(d["plugin"], d["image"]) for d in snapshot["desktop"]["desktops"]] or None
    except (KeyError, TypeError):
        return None


def unreadable(before, after):
    if before is None:
        return "couldn't be read before the update"
    return "couldn't be read afterwards" if after is None else ""


def pins_problem(before, after):
    bad = unreadable(before, after)
    if bad or before == after:
        return bad
    lost, extra = [p for p in before if p not in after], [p for p in after if p not in before]
    parts = [f"lost {', '.join(lost)}"] if lost else []
    parts += [f"unexpected {', '.join(extra)}"] if extra else []
    return "; ".join(parts or ["the order or the number changed"]) + f". Before: {before}. Now: {after}"


def value_problem(before, after):
    return unreadable(before, after) or ("" if before == after else f"was {before!r}, now {after!r}")


def widgets_problem(before, after, new=()):
    """Every widget has to keep its place and its number. A new number means the taskbar was rebuilt.

    'new' lists the types that may be added. As a dictionary it also says which old type each one takes over from
    (None: nothing). That one may go, if the new one is exactly where it was"""
    old, now = panels(before), panels(after)
    bad = unreadable(old, now)
    if bad:
        return bad
    old = [[(w["id"], w["type"]) for w in p["widgets"]] for p in old]
    now = [[(w["id"], w["type"]) for w in p["widgets"]] for p in now]
    if len(old) != len(now):
        return f"there were {len(old)} panels, now {len(now)}"
    parts = []
    for a, b in zip(old, now):
        for kind, old_kind in (new.items() if isinstance(new, dict) else ()):
            a = [next((n for n in b[i:i + 1] if n[1] == kind and n not in a), w) if w[1] == old_kind and w not in b else w
                 for i, w in enumerate(a)]
        lost = [w for w in a if w not in b]
        extra = [w[1] for w in b if w not in a and w[1] not in new]
        if lost:
            types = [w[1] for w in b]
            parts += [f"{t} was {'replaced by a fresh one' if t in types else 'removed'}" for _, t in lost]
        if extra:
            parts.append(f"unexpected {', '.join(extra)}")
        if not lost and [w for w in b if w in a] != a:
            parts.append("the order changed")
    return "; ".join(parts)


def apps_problem(before, after):
    bad = unreadable(before, after)
    lost = [] if bad else sorted(set(before) - set(after))
    return bad or (f"lost {', '.join(lost)}" if lost else "")


def own_settings(report, before, after, new_widgets=()):
    """What belongs to the user has to be the same"""
    report.check("Pinned apps and their order", pins_problem(pins(before), pins(after)))
    report.check("Widgets on the taskbar", widgets_problem(before, after, new_widgets))
    report.check("Chosen wallpaper", value_problem(wallpaper(before), wallpaper(after)))
    for key, name in OWN:
        report.check(name, value_problem(before.get(key), after.get(key)))
    if before.get("apps") is None:
        report.add(NOT_CHECKED, "Installed apps", "the starter apps weren't ready before the update")
    else:
        report.check("Installed apps", apps_problem(before["apps"], after.get("apps")))


def new_parts(report, after, expect):
    """What the new version should have changed"""
    report.check("Look version", value_problem(expect["look"], after.get("look")))
    bars = [(p, w) for p, w in taskbars(after) if p.get("location") == "bottom"]
    if not bars:
        report.check("Taskbar parts", "the bottom taskbar couldn't be read")
        return
    for panel, bar in bars:
        types = [w["type"] for w in panel["widgets"]]
        for kind in expect["widgets"]:
            n = types.count(kind)
            report.check(f"Taskbar part {kind}", "" if n == 1 else f"found {n} times instead of once")
        for key, wanted in expect["taskbar"].items():
            now = panel.get(key) if key == "height" else bar.get(key)
            report.check(f"Taskbar setting {key}", "" if str(now) == str(wanted) else f"is {now}, should be {wanted}")
    report.check("Taskbar theme", value_problem(expect["theme"], after.get("theme")))
    report.check("Window frame", value_problem(expect["frame"], after.get("frame")))


# Failures that come from the virtual machine. The sentence has to be in the service's log for every failed attempt
VM_ONLY = {
    "mcelog.service": ("CPU is unsupported", "mcelog doesn't support the processor of this test machine"),
    "grub-boot-success.service": ("Creating tmpfile failed: Read-only file system",
                                  "this test disk has /boot on the root partition, where it's read-only"),
}


def own_part(name, log):
    """The lines between each start and failure of a service, from a log of everything. The journal sometimes keeps the
    last words of a short program without the name of its service, and then the service's own log doesn't have them"""
    part, current = [], None
    for line in log.splitlines():
        if line.startswith(f"Starting {name} "):
            current = []
        if current is not None:
            current.append(line)
        if line.startswith(f"{name}: Failed with result"):
            part += current or [line]
            current = None
    return "\n".join(part)


def vm_reason(name, log, boot, root):
    """Why this failure is accepted, or an empty text. boot and root are the devices of /boot and the root partition"""
    sentence, reason = VM_ONLY.get(name, ("", ""))
    if not sentence or not log or log.count(sentence) < max(1, log.count("Failed with result")):
        return ""
    if name == "grub-boot-success.service" and not (boot and boot == root):
        return ""
    return reason


def services(report, failed, before, allowed=(), accepted=None):
    """failed and before are lists of names, or None when they couldn't be read. accepted: name and reason"""
    accepted = accepted or {}
    if failed is None:
        report.check("No failed services", "the list couldn't be read")
        return
    known = [f"{s} (it also failed before the update)" if s in (before or []) else s
             for s in failed if s not in allowed and s not in accepted]
    report.check("No other failed services" if accepted else "No failed services", ", ".join(known))
    for s, reason in accepted.items():
        report.add(ACCEPTED, f"Service {s} failed", reason)
    for s in failed:
        if s in allowed:
            report.add(NOT_CHECKED, f"Service {s}", "it failed, and this run was told to accept that")


def unchanged(report, first, second):
    """Logging in again must not change anything"""
    report.check("Pinned apps the second time", pins_problem(pins(first), pins(second)))
    report.check("Widgets the second time", widgets_problem(first, second))
    for key in ("desktop", "look", "theme", "frame", "colours", "shortcuts", "note"):
        report.check(f"Same {key} the second time", value_problem(first.get(key), second.get(key)))


def readable(snapshot):
    """The snapshot as text for people"""
    def show(value):
        return "COULD NOT BE READ" if value is None else str(value)
    out = [f"{key}: {show(snapshot.get(key))}" for key in ("system", "look", "theme", "frame", "colours", "shortcuts", "note", "editor", "failed")]
    out.append(f"wallpaper: {show(wallpaper(snapshot))}")
    out.append("pinned apps:" if pins(snapshot) is not None else "pinned apps: COULD NOT BE READ")
    out += [f"  {i}. {p}" for i, p in enumerate(pins(snapshot) or [], 1)]
    if panels(snapshot) is None:
        out.append("panels: COULD NOT BE READ")
    for p in panels(snapshot) or []:
        out.append(f"panel {p.get('id')}: {p.get('location')}, {p.get('height')} px, {p.get('hiding')}")
        out += [f"  {w['type']} (number {w['id']})" for w in p["widgets"]]
    apps = snapshot.get("apps")
    out.append("installed apps:" if apps is not None else "installed apps: COULD NOT BE READ")
    out += [f"  {a}" for a in apps or []]
    return "\n".join(out) + "\n"
