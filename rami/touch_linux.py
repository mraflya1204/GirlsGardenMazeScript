"""Automatic mode on Linux (KDE Plasma, Wayland): presses that leave your mouse alone.

A virtual touchscreen (uinput) taps the game. On Wayland a touch goes to the window under the
finger without moving the mouse pointer; XWayland hands it to the game as a click.

KWin is asked through a tiny KWin script (its print() goes to the user journal):
  - which monitor the game is on, so the touchscreen is tied to it (KWin ties touchscreens to the
    laptop's built-in screen by default, which may be switched off);
  - before each press: is the game the topmost window at that spot? If another window covers it
    the press isn't made (a touch would land in that window) and the bot waits;
  - after each press: if KWin gave the game the focus, it goes back to the window you were using,
    and if the game pulled the mouse pointer to the spot it was touched (it does: under XWayland
    it warps the pointer), the pointer is put back where it was.
Only positions and window ids are compared; window titles aren't logged or kept.
"""
import json
import os
import random
import subprocess
import tempfile
import time
import uuid

from evdev import AbsInfo, UInput, ecodes as e

from . import humanize as hz

ABS_MAX = 32767
DEVICE_NAME = "rami-virtual-touchscreen"


class TouchError(RuntimeError):
    """Automatic mode can't work here (not KDE Wayland, no journal, …)."""


def _busctl(*args, check=True):
    r = subprocess.run(["busctl", "--user", *args], capture_output=True, text=True, timeout=10)
    if check and r.returncode != 0:
        raise TouchError(f"busctl {' '.join(args[:4])}: {r.stderr.strip() or r.returncode}")
    return r.stdout.strip()


def kwin_script(body: str, timeout: float = 2.0) -> dict:
    """Run a KWin script whose last statement is `out = {...}`; return that object."""
    tag = "RAMI" + uuid.uuid4().hex[:12]
    src = f"var out = null;\n{body}\nprint('{tag} ' + JSON.stringify(out));\n"
    fd, path = tempfile.mkstemp(prefix="rami-kwin-", suffix=".js")
    since = time.time() - 1
    try:
        with os.fdopen(fd, "w") as f:
            f.write(src)
        reply = _busctl("call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "loadScript",
                        "ss", path, tag)
        sid = reply.split()[-1]
        r = subprocess.run(["busctl", "--user", "call", "org.kde.KWin", f"/Scripting/Script{sid}",
                            "org.kde.kwin.Script", "run"], capture_output=True, text=True, timeout=10)
        if r.returncode != 0:  # older KWin: start every loaded script
            _busctl("call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "start", check=False)
        deadline = time.time() + timeout
        while time.time() < deadline:
            time.sleep(0.05)
            log = subprocess.run(["journalctl", "--user", "-o", "cat", f"--since=@{since:.0f}",
                                  "--no-pager", "-g", tag], capture_output=True, text=True, timeout=10).stdout
            for line in log.splitlines():
                if tag in line:
                    return json.loads(line.split(tag, 1)[1])
        raise TouchError("KWin didn't answer (is this KDE Plasma on Wayland, with a user journal?)")
    finally:
        _busctl("call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "unloadScript", "s", tag,
                check=False)
        os.unlink(path)


def _js(s: str) -> str:
    return json.dumps(s)


# Windows that count as covering the game: everything shown on this desktop except the desktop itself.
_VISIBLE = "!w.minimized && !w.desktopWindow && !w.deleted && !w.hidden && (w.onAllDesktops || " \
           "!w.desktops || w.desktops.indexOf(workspace.currentDesktop) >= 0)"


class TouchScreen:
    def __init__(self, title: str):
        self.title = title
        self.ui = None
        self.output = None          # {"name", "x", "y", "w", "h"} the touchscreen is tied to

    # ---------- KWin questions
    def _game_js(self) -> str:
        return f"""var title = {_js(self.title.lower())};
var ws = workspace.stackingOrder, game = null;
for (var i = 0; i < ws.length; i++) {{
    var c = (ws[i].caption || "").toLowerCase();
    if (c.indexOf(title) >= 0 && !ws[i].deleted) game = ws[i];
}}"""

    def find_output(self):
        res = kwin_script(self._game_js() + """
var screens = workspace.screens, best = null;
if (game) {
    var g = game.frameGeometry, cx = g.x + g.width / 2, cy = g.y + g.height / 2;
    for (var i = 0; i < screens.length; i++) {
        var s = screens[i].geometry;
        if (cx >= s.x && cx < s.x + s.width && cy >= s.y && cy < s.y + s.height) best = screens[i];
    }
}
out = best ? {name: best.name, x: best.geometry.x, y: best.geometry.y, w: best.geometry.width,
              h: best.geometry.height} : {game: !!game};""")
        if "name" not in res:
            raise TouchError("KWin doesn't see the game window" if not res.get("game")
                             else "the game window isn't on any monitor")
        return res

    def check(self, sx: float, sy: float) -> dict:
        """Before a press at screen (sx, sy): {"ok": the game is topmost there, "blocker": the
        covering window's app id, "active": the active window's id}."""
        return kwin_script(self._game_js() + f"""
var px = {sx:.1f}, py = {sy:.1f}, top = null;
for (var i = 0; i < ws.length; i++) {{
    var w = ws[i];
    if (!({_VISIBLE})) continue;
    var g = w.frameGeometry;
    if (px >= g.x && px < g.x + g.width && py >= g.y && py < g.y + g.height) top = w;
}}
var a = workspace.activeWindow, cur = workspace.cursorPos;
out = {{ok: !!game && top === game, blocker: top && top !== game ? String(top.resourceClass) : null,
        active: a ? String(a.internalId) : null, game_active: !!game && a === game,
        cursor: [cur.x, cur.y]}};""")

    def after_press(self, window_id) -> tuple:
        """If the game took the focus, hand it back to window_id (when given). Returns where
        the mouse pointer is now."""
        res = kwin_script(self._game_js() + f"""
var back = null, all = workspace.stackingOrder, id = {_js(window_id or "")};
for (var i = 0; i < all.length; i++) if (id && String(all[i].internalId) === id) back = all[i];
if (back && game && workspace.activeWindow === game && !back.minimized) workspace.activeWindow = back;
var cur = workspace.cursorPos;
out = {{cursor: [cur.x, cur.y]}};""")
        return tuple(res["cursor"])

    # ---------- the device
    def open(self):
        cap = {e.EV_KEY: [e.BTN_TOUCH],
               e.EV_ABS: [(e.ABS_X, AbsInfo(0, 0, ABS_MAX, 0, 0, 10)), (e.ABS_Y, AbsInfo(0, 0, ABS_MAX, 0, 0, 10)),
                          (e.ABS_MT_SLOT, AbsInfo(0, 0, 9, 0, 0, 0)),
                          (e.ABS_MT_TRACKING_ID, AbsInfo(0, 0, 65535, 0, 0, 0)),
                          (e.ABS_MT_POSITION_X, AbsInfo(0, 0, ABS_MAX, 0, 0, 10)),
                          (e.ABS_MT_POSITION_Y, AbsInfo(0, 0, ABS_MAX, 0, 0, 10)),
                          (e.ABS_MT_PRESSURE, AbsInfo(0, 0, 255, 0, 0, 0)),
                          (e.ABS_MT_TOUCH_MAJOR, AbsInfo(0, 0, 255, 0, 0, 0)),
                          (e.ABS_MT_TOUCH_MINOR, AbsInfo(0, 0, 255, 0, 0, 0))]}
        self.ui = UInput(cap, name=DEVICE_NAME, input_props=[e.INPUT_PROP_DIRECT])
        # an absolute pointer, only to put the mouse pointer back where it was after a press
        self.pointer = UInput({e.EV_KEY: [e.BTN_LEFT],
                               e.EV_ABS: [(e.ABS_X, AbsInfo(0, 0, ABS_MAX, 0, 0, 0)),
                                          (e.ABS_Y, AbsInfo(0, 0, ABS_MAX, 0, 0, 0))]},
                              name="rami-pointer-return")
        self.desk = self.desktop_size()
        self.output = self.find_output()
        self._tie_to_output(self.output["name"])

    def _tie_to_output(self, name):
        """KWin lists a new device a moment before its settings can be changed: retry."""
        deadline = time.time() + 6
        while time.time() < deadline:
            for sysname in _busctl("get-property", "org.kde.KWin", "/org/kde/KWin/InputDevice",
                                   "org.kde.KWin.InputDeviceManager", "devicesSysNames").split()[2:]:
                path = f"/org/kde/KWin/InputDevice/{sysname.strip(chr(34))}"
                got = _busctl("get-property", "org.kde.KWin", path, "org.kde.KWin.InputDevice", "name",
                              check=False)
                if got == f's "{DEVICE_NAME}"':
                    _busctl("set-property", "org.kde.KWin", path, "org.kde.KWin.InputDevice", "outputName",
                            "s", name)
                    time.sleep(0.3)
                    return
            time.sleep(0.25)
        raise TouchError("KWin didn't list the virtual touchscreen")

    def desktop_size(self):
        r = kwin_script("""var w = 0, h = 0, s = workspace.screens;
for (var i = 0; i < s.length; i++) { var g = s[i].geometry;
    w = Math.max(w, g.x + g.width); h = Math.max(h, g.y + g.height); }
out = {w: w, h: h};""")
        return r["w"], r["h"]

    def put_pointer(self, x, y):
        """Move the mouse pointer to desktop pixel (x, y) (KWin maps 0..ABS_MAX onto 0..width)."""
        w, h = self.desk
        X = min(round(x / w * ABS_MAX), ABS_MAX)
        Y = min(round(y / h * ABS_MAX), ABS_MAX)
        # The kernel drops a value equal to the device's last one, so putting the pointer back to
        # the same spot twice would do nothing: nudge by one unit (1/17 px) first.
        for dx in (1 if X < ABS_MAX else -1, 0):
            self.pointer.write(e.EV_ABS, e.ABS_X, X + dx)
            self.pointer.write(e.EV_ABS, e.ABS_Y, Y)
            self.pointer.syn()

    def close(self):
        for dev in (self.ui, getattr(self, "pointer", None)):
            if dev:
                dev.close()
        self.ui = self.pointer = None

    def tap(self, sx: float, sy: float):
        """One finger down at screen (sx, sy), held a moment, up. Like a person's finger it has its
        own size and pressure each press, wobbles a little and lifts after a slightly different
        time (humanize.py; where it lands is picked by the bot, see Bot.click)."""
        o = self.output

        def to_abs(px, py):
            return (round(min(max((px - o["x"]) / max(o["w"] - 1, 1), 0), 1) * ABS_MAX),
                    round(min(max((py - o["y"]) / max(o["h"] - 1, 1), 0), 1) * ABS_MAX))

        px, py = sx, sy
        X, Y = to_abs(px, py)
        major = hz.tip() * 9 + random.randint(-4, 4)          # contact size, abstract units
        minor = max(8, major - random.randint(2, 10))
        pressure = random.randint(70, 140)
        w = self.ui.write
        tid = int(time.time() * 1000) % 60000 + 1
        w(e.EV_ABS, e.ABS_MT_SLOT, 0)
        w(e.EV_ABS, e.ABS_MT_TRACKING_ID, tid)
        w(e.EV_ABS, e.ABS_MT_POSITION_X, X)
        w(e.EV_ABS, e.ABS_MT_POSITION_Y, Y)
        w(e.EV_ABS, e.ABS_MT_TOUCH_MAJOR, major)
        w(e.EV_ABS, e.ABS_MT_TOUCH_MINOR, minor)
        w(e.EV_ABS, e.ABS_MT_PRESSURE, pressure)
        w(e.EV_KEY, e.BTN_TOUCH, 1)
        w(e.EV_ABS, e.ABS_X, X)
        w(e.EV_ABS, e.ABS_Y, Y)
        self.ui.syn()
        end = time.time() + hz.hold()
        while time.time() < end:  # a resting finger: pressure and position wobble a little
            time.sleep(random.uniform(0.02, 0.035))
            if random.random() < 0.3:
                px, py = hz.drift(px, py)
                X, Y = to_abs(px, py)
                w(e.EV_ABS, e.ABS_MT_POSITION_X, X)
                w(e.EV_ABS, e.ABS_MT_POSITION_Y, Y)
                w(e.EV_ABS, e.ABS_X, X)
                w(e.EV_ABS, e.ABS_Y, Y)
            pressure = max(40, min(200, pressure + random.randint(-12, 12)))
            w(e.EV_ABS, e.ABS_MT_PRESSURE, pressure)
            self.ui.syn()
        w(e.EV_ABS, e.ABS_MT_TRACKING_ID, -1)
        w(e.EV_KEY, e.BTN_TOUCH, 0)
        self.ui.syn()

    def press(self, sx: float, sy: float, verify=None):
        """True if pressed, False if another window covers the spot (not pressed), None if
        verify() says the screen changed (not pressed). Also returns the covering app via
        self.blocker."""
        info = self.check(sx, sy)
        self.blocker = info.get("blocker")
        if not info.get("ok"):
            return False
        if verify and not verify():
            return None
        self.tap(sx, sy)
        before = tuple(info.get("cursor") or ())
        give_back = info.get("active") if not info.get("game_active") else None
        time.sleep(0.15)
        now = self.after_press(give_back)
        moved = before and abs(before[0] - sx) + abs(before[1] - sy) > 8
        if moved and abs(now[0] - sx) <= 8 and abs(now[1] - sy) <= 8:
            self.put_pointer(*before)  # the game pulled the pointer to the press: put it back
        return True
