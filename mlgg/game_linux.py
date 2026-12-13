"""Talking to the game: find its window, capture it, and click it.

Capture uses Xlib on the game's XWayland window (works even under KDE Wayland).
Input uses a virtual absolute-pointer device created through /dev/uinput, because
KWin ignores X11 synthetic input (xdotool) on Wayland. Automatic mode uses a virtual
touchscreen instead (touch_linux.py).

When the game runs inside gamescope (its own X server), the bot works in the background:
pictures come from gamescope's video stream and presses go into gamescope's X server
(gamescope_linux.py), so the desktop's mouse and windows are never touched.
"""
import logging
import os
import random
import subprocess
import threading
import time

import cv2
import numpy as np
from evdev import AbsInfo, UInput, ecodes as e
from Xlib import X, XK, display
from Xlib.ext import xtest

from . import gamescope_linux as gs
from . import humanize as hz

# All coordinates in this project are in "reference space": the game window at 1920x1002,
# which is the size every screenshot in reference/ and templates/ was taken at.
REF_W, REF_H = 1920, 1002
ABS_MAX = 32767
log = logging.getLogger("mlgg")


class GameNotFound(RuntimeError):
    pass


class StopKey(threading.Thread):
    """Grabs a key (End by default) on the X display. XWayland only delivers it while an
    X11 window — in practice the game — has focus, so: focus the game and press End."""

    def __init__(self, x_display: str, key: str = "End", window_title=None):
        super().__init__(daemon=True)
        self.key = key
        self.pressed = threading.Event()
        self.dpy = display.Display(x_display)
        root = self.dpy.screen().root
        self.keycode = self.dpy.keysym_to_keycode(XK.string_to_keysym(key))
        root.grab_key(self.keycode, X.AnyModifier, True, X.GrabModeAsync, X.GrabModeAsync)
        root.change_attributes(event_mask=X.KeyPressMask)
        self.dpy.sync()

    def run(self):
        while not self.pressed.is_set():
            ev = self.dpy.next_event()
            if ev.type == X.KeyPress and ev.detail == self.keycode:
                self.pressed.set()


class Game:
    def __init__(self, title: str, x_display: str = ":0", fit_window=True, input_mode: str = "automatic"):
        self.title = title
        self.input_mode = input_mode
        self.touch = None
        self.stream = None          # gamescope's video, when the game runs inside gamescope
        self.gamescope = False
        self._use_display(x_display)
        self.win = None
        self.ui = None

    def _use_display(self, name):
        self.display_name = name
        self.env = {**os.environ, "DISPLAY": name}
        self.dpy = display.Display(name)
        self.root = self.dpy.screen().root
        rg = self.root.get_geometry()
        self.desk_w, self.desk_h = rg.width, rg.height

    # ---------- window ----------
    def _search(self, name):
        return subprocess.run(["xdotool", "search", "--name", self.title], capture_output=True, text=True,
                              env={**os.environ, "DISPLAY": name}, timeout=10).stdout.split()

    def find_window(self):
        """Find the game: on our X display, else on a gamescope's (then the bot works in the
        background through gamescope)."""
        out = self._search(self.display_name)
        if not out:
            for name in gs.x_displays():
                if name != self.display_name and gs.is_gamescope_display(name):
                    out = self._search(name)
                    if out:
                        self._use_display(name)
                        break
        if not out:
            raise GameNotFound(f'No window titled "{self.title}" — is the game running?')
        was = self.gamescope
        self.gamescope = gs.is_gamescope_display(self.display_name)
        if self.stream and (not self.gamescope or not was):
            self.stream.stop()
            self.stream = None
        self.win = self.dpy.create_resource_object("window", int(out[0]))
        return self.win

    def _game_pid(self):
        try:
            prop = self.win.get_full_property(self.dpy.intern_atom("_NET_WM_PID"), X.AnyPropertyType)
            return int(prop.value[0]) if prop else None
        except Exception:
            return None

    def _capture_gamescope(self):
        if self.stream is None:
            stream = gs.FrameStream(gs.find_stream(self._game_pid()))
            stream.start()
            self.stream = stream
        try:
            img = self.stream.latest(newer_than=getattr(self, "pressed_at", 0.0))
        except gs.GamescopeError:
            self.stream.stop()
            self.stream = None
            self.win = None
            raise
        self.source_width = REF_W
        return img

    def _geometry(self):
        g = self.win.get_geometry()
        pos = self.win.translate_coords(self.root, 0, 0)  # window origin in root coords (negated)
        return -pos.x, -pos.y, g.width, g.height

    def capture(self) -> np.ndarray:
        """Return the game window as a BGR image resized to reference space."""
        if self.win is None:
            self.find_window()
        if self.gamescope:
            return self._capture_gamescope()
        try:
            _, _, w, h = self._geometry()
            raw = self.win.get_image(0, 0, w, h, X.ZPixmap, 0xFFFFFFFF)
        except Exception:
            self.win = None  # window was recreated; find it again next time
            raise
        img = np.frombuffer(raw.data, np.uint8).reshape(h, w, 4)[:, :, :3].copy()
        self.source_width = w  # text reading sharpens when the window is smaller than REF_W
        if (w, h) != (REF_W, REF_H):
            img = cv2.resize(img, (REF_W, REF_H), interpolation=cv2.INTER_AREA)
        return img

    # ---------- input ----------
    def open_input(self) -> str:
        """Get ready to press. Returns how the bot will press, for the log."""
        if self.gamescope:
            return (f"background — the game is inside gamescope ({self.display_name}): the bot doesn't "
                    "touch your mouse or windows, and the gamescope window may be covered or minimised")
        if self.input_mode == "automatic":
            try:
                from .touch_linux import TouchScreen
                t = TouchScreen(self.title)
                try:
                    t.open()
                except Exception:
                    t.close()
                    raise
                self.touch = t
                return f"automatic (touch on {t.output['name']}: your mouse cursor stays free)"
            except Exception as err:
                self.touch = None
                note = f"cursor — automatic mode isn't available here ({err})"
        else:
            note = "cursor (the bot moves the mouse)"
        self._open_tablet()
        return note

    def _open_tablet(self):
        cap = {
            e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE],
            e.EV_REL: [e.REL_WHEEL],
            e.EV_ABS: [(e.ABS_X, AbsInfo(0, 0, ABS_MAX, 0, 0, 0)),
                       (e.ABS_Y, AbsInfo(0, 0, ABS_MAX, 0, 0, 0))],
        }
        self.ui = UInput(cap, name="mlgg-virtual-tablet", vendor=0x1234, product=0x5678)
        time.sleep(2.0)  # give KWin time to register the new device

    def close(self):
        if self.stream:
            self.stream.stop()
            self.stream = None
        if self.touch:
            self.touch.close()
            self.touch = None
        if self.ui:
            self.ui.close()
            self.ui = None

    def _move_screen(self, sx, sy):
        self.ui.write(e.EV_ABS, e.ABS_X, round(sx / (self.desk_w - 1) * ABS_MAX))
        self.ui.write(e.EV_ABS, e.ABS_Y, round(sy / (self.desk_h - 1) * ABS_MAX))
        self.ui.syn()

    def scroll(self, x, y, notches) -> bool:
        """Mouse-wheel at reference-space (x, y): negative notches scroll down."""
        wx, wy, w, h = self._geometry()
        self._move_screen(wx + x * w / REF_W, wy + y * h / REF_H)
        time.sleep(0.3)
        if not self.pointer_on_game():
            return False
        step = -1 if notches < 0 else 1
        for _ in range(abs(notches)):
            self.ui.write(e.EV_REL, e.REL_WHEEL, step); self.ui.syn()
            time.sleep(0.08)
        return True

    def pointer_on_game(self) -> bool:
        """True if the X server says the pointer is over the game window. When another
        (Wayland) window covers that spot, XWayland doesn't see the pointer there."""
        p = self.root.query_pointer()
        return bool(p.child) and p.child.id == self.win.id

    def click(self, x, y, verify=None):
        """Click at reference-space (x, y) inside the game window.
        Returns True if pressed, False (without pressing) if the game isn't what's under the
        pointer, None (without pressing) if verify() — called after hovering, right before
        the press — says the screen is no longer the one the click was meant for."""
        wx, wy, w, h = self._geometry()
        sx = wx + x * w / REF_W
        sy = wy + y * h / REF_H
        if self.gamescope:
            return self._click_gamescope(round(sx), round(sy), verify)
        if self.touch:  # automatic mode: a touch, the mouse pointer isn't moved
            try:
                return self.touch.press(sx, sy, verify)
            except Exception as err:  # touch stopped working: use the mouse from now on
                log.info("automatic mode stopped working (%s) — using the mouse cursor from now on", err)
                self.touch.close()
                self.touch = None
                self._open_tablet()
        # Unity only registers the press after the pointer has hovered the button.
        for dx in (-20, -10, 0):
            self._move_screen(sx + dx, sy)
            time.sleep(0.08)
        time.sleep(0.3)
        if not self.pointer_on_game():
            return False  # something else is on top of the game: never click it
        if verify and not verify():
            return None  # the screen changed while hovering: don't press
        self.ui.write(e.EV_KEY, e.BTN_LEFT, 1); self.ui.syn()
        time.sleep(0.12)
        self.ui.write(e.EV_KEY, e.BTN_LEFT, 0); self.ui.syn()
        return True

    def _click_gamescope(self, sx, sy, verify):
        """Click inside gamescope's own X server with XTest (nothing else lives there, so
        nothing can cover the game). Like a hand: the pointer comes in from a slightly different
        side each time and is held a slightly different time."""
        tx, ty = sx, sy
        ox, oy = random.randint(-30, -12) * random.choice((1, -1)), random.randint(-8, 8)
        for f in (1.0, 0.45, 0.0):  # Unity only registers the press after the pointer hovered it
            xtest.fake_input(self.dpy, X.MotionNotify, x=max(round(tx + ox * f), 0), y=max(round(ty + oy * f), 0))
            self.dpy.sync()
            time.sleep(random.uniform(0.06, 0.1))
        time.sleep(random.uniform(0.25, 0.4))
        if verify and not verify():
            return None
        xtest.fake_input(self.dpy, X.ButtonPress, 1)
        self.dpy.sync()
        time.sleep(hz.hold())
        xtest.fake_input(self.dpy, X.ButtonRelease, 1)
        self.dpy.sync()
        self.pressed_at = time.time()
        return True
