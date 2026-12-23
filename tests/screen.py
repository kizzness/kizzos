"""Moves the mouse, presses keys and takes screenshots of a test machine through QEMU's QMP socket."""
import json, pathlib, socket, time


class Screen:
    def __init__(self, sock, out, name):
        self.out, self.name = pathlib.Path(out), name
        s = socket.socket(socket.AF_UNIX)
        s.connect(sock)
        self.f = s.makefile("rw")
        self.f.readline()
        self.cmd("qmp_capabilities")

    def cmd(self, what, **args):
        self.f.write(json.dumps({"execute": what, "arguments": args}) + "\n")
        self.f.flush()
        while True:
            r = json.loads(self.f.readline())
            if "return" in r:
                return r["return"]
            if "error" in r:
                raise RuntimeError(r["error"])

    def shot(self, label):
        self.cmd("screendump", filename=str(self.out / f"{self.name}-{label}.png"), format="png")
        print("screenshot", label, flush=True)

    def mouse(self, x, y):
        """x and y go from 0 to 1"""
        self.cmd("input-send-event", events=[{"type": "abs", "data": {"axis": a, "value": int(v * 32767)}} for a, v in (("x", x), ("y", y))])

    def edge(self, x):
        """Pushes the mouse against the bottom of the screen, like a hand does. KWin wants to see it move there for
        at least 150 ms, so one jump never opens a hidden taskbar"""
        self.mouse(x, 0.9); time.sleep(0.2)
        for i in range(6):
            self.mouse(x + i * 0.001, 0.999); time.sleep(0.2)

    def button(self, down):
        self.cmd("input-send-event", events=[{"type": "btn", "data": {"down": down, "button": "left"}}])

    def click(self):
        for down in (True, False):
            self.button(down)
            time.sleep(0.1)

    def wheel(self, times):
        """Turns the mouse wheel down"""
        for _ in range(times):
            for down in (True, False):
                self.cmd("input-send-event", events=[{"type": "btn", "data": {"down": down, "button": "wheel-down"}}])
            time.sleep(0.1)

    def keys(self, *names):
        self.cmd("send-key", keys=[{"type": "qcode", "data": k} for k in names])

    def drag(self, x1, y1, x2, y2):
        """In pixels of the 1366x768 test screen"""
        self.mouse(x1 / 1366, y1 / 768); time.sleep(0.5)
        self.button(True); time.sleep(0.3)
        for i in range(1, 21):
            self.mouse((x1 + (x2 - x1) * i / 20) / 1366, (y1 + (y2 - y1) * i / 20) / 768); time.sleep(0.05)
        self.button(False); time.sleep(1)

    def write(self, text):
        for letter in text:
            self.keys({" ": "spc", "-": "minus"}.get(letter, letter)); time.sleep(0.15)

    def start(self, app):
        """Opens an app by typing its name, like a person would"""
        self.keys("meta_l", "r"); time.sleep(3)
        self.write(app)
        time.sleep(4)
        self.keys("ret"); time.sleep(12)
