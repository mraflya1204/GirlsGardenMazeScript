"""Automatic mode on Windows: presses by touch injection, so the mouse cursor stays where you left it.

Windows turns the first finger of a touch into mouse input (it moves the cursor and activates
the window under it). So each press puts two fingers down:
  1. the first on a tiny invisible window of the bot's own (the "anchor": always on top, never
     activated, it swallows that finger), in a corner of the game;
  2. the second on the game, a moment later; the first lifts right after it went down.
The second finger stays a secondary contact, so the game gets a touch while the cursor and the
focus stay put. Technique: "AnchoredTouch" from MaaFramework (github.com/MaaXYZ/MaaFramework, PR 1456).

When another window covers the spot, the game is brought up for the moment of the press without
taking the focus (if Windows refuses, it is made "always on top" for that moment) and put back
after. If even that doesn't clear the spot, the press isn't made and the bot waits.
If the anchor ever misses its finger, the cursor and focus are put back where they were.
Each press varies a little like a person's finger (humanize.py).
"""
import atexit
import ctypes
import random
import threading
import time
from ctypes import wintypes as wt

from . import humanize as hz

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
user32.DefWindowProcW.restype = LRESULT
user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.CreateWindowExW.restype = wt.HWND
user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
user32.WindowFromPoint.restype = wt.HWND
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.GetAncestor.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.GetWindow.restype = wt.HWND
user32.GetWindow.argtypes = [wt.HWND, wt.UINT]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                wt.UINT]
user32.MonitorFromPoint.restype = wt.HANDLE
user32.MonitorFromPoint.argtypes = [wt.POINT, wt.DWORD]
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = wt.LONG
user32.IsWindow.argtypes = [wt.HWND]
user32.GetForegroundWindow.restype = wt.HWND
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetLayeredWindowAttributes.argtypes = [wt.HWND, wt.DWORD, ctypes.c_ubyte, wt.DWORD]
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
kernel32.GetModuleHandleW.restype = wt.HMODULE
gdi32.GetStockObject.restype = wt.HGDIOBJ


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH), ("lpszMenuName", wt.LPCWSTR),
                ("lpszClassName", wt.LPCWSTR)]


class POINTER_INFO(ctypes.Structure):
    _fields_ = [("pointerType", wt.DWORD), ("pointerId", wt.UINT), ("frameId", wt.UINT),
                ("pointerFlags", wt.DWORD), ("sourceDevice", wt.HANDLE), ("hwndTarget", wt.HWND),
                ("ptPixelLocation", wt.POINT), ("ptHimetricLocation", wt.POINT),
                ("ptPixelLocationRaw", wt.POINT), ("ptHimetricLocationRaw", wt.POINT),
                ("dwTime", wt.DWORD), ("historyCount", wt.UINT), ("InputData", ctypes.c_int32),
                ("dwKeyStates", wt.DWORD), ("PerformanceCount", ctypes.c_uint64),
                ("ButtonChangeType", ctypes.c_int)]


class POINTER_TOUCH_INFO(ctypes.Structure):
    _fields_ = [("pointerInfo", POINTER_INFO), ("touchFlags", wt.DWORD), ("touchMask", wt.DWORD),
                ("rcContact", wt.RECT), ("rcContactRaw", wt.RECT), ("orientation", wt.UINT),
                ("pressure", wt.UINT)]


user32.InjectTouchInput.argtypes = [wt.UINT, ctypes.POINTER(POINTER_TOUCH_INFO)]
user32.InitializeTouchInjection.argtypes = [wt.UINT, wt.DWORD]

PT_TOUCH = 2
F_DOWN, F_UPDATE, F_UP, F_INRANGE, F_INCONTACT = 0x10000, 0x20000, 0x40000, 0x2, 0x4
HELD = F_UPDATE | F_INRANGE | F_INCONTACT
PRESSED = F_DOWN | F_INRANGE | F_INCONTACT
WM_POINTERUPDATE, WM_POINTERDOWN, WM_POINTERUP, WM_POINTERACTIVATE = 0x245, 0x246, 0x247, 0x24B
WM_MOUSEACTIVATE, WM_NCHITTEST = 0x21, 0x84
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_SHOWWINDOW, SWP_HIDEWINDOW = 0x1, 0x2, 0x10, 0x40, 0x80
HWND_TOP, HWND_TOPMOST, HWND_NOTOPMOST = 0, -1, -2
GA_ROOT, GW_HWNDPREV, GW_OWNER, GWL_EXSTYLE, WS_EX_TOPMOST = 2, 3, 4, -20, 0x8
ANCHOR = 8            # px: the anchor window's size
SETTLE = 0.2          # s: Windows needs a moment before it sends touch to a window just shown
LINGER = 6.0          # s: the anchor stays up after a press, ready for the next one
KEEP = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE


class TouchError(RuntimeError):
    """Touch injection doesn't work here (the bot then uses the mouse)."""


def _root(x, y):
    h = user32.WindowFromPoint(wt.POINT(x, y))
    return user32.GetAncestor(h, GA_ROOT) if h else None


def _on_screen(x, y):
    return bool(user32.MonitorFromPoint(wt.POINT(x, y), 0))  # MONITOR_DEFAULTTONULL


def _topmost(h):
    return bool(user32.GetWindowLongW(h, GWL_EXSTYLE) & WS_EX_TOPMOST)


def _above(game):
    """The window just above the game in the window stack, skipping the game's own pop-ups."""
    h = user32.GetWindow(game, GW_HWNDPREV)
    while h:
        o, owned = user32.GetWindow(h, GW_OWNER), False
        for _ in range(5):
            if not o:
                break
            if o == game:
                owned = True
                break
            o = user32.GetWindow(o, GW_OWNER)
        if not owned:
            return h
        h = user32.GetWindow(h, GW_HWNDPREV)
    return None


def _finger(pid, x, y, flags, r=3, pressure=32000):
    c = POINTER_TOUCH_INFO()
    c.pointerInfo.pointerType = PT_TOUCH
    c.pointerInfo.pointerId = pid
    c.pointerInfo.ptPixelLocation = wt.POINT(x, y)
    c.pointerInfo.pointerFlags = flags
    c.touchMask = 1 | 2 | 4  # contact area, orientation, pressure
    c.orientation = 90
    c.pressure = pressure
    c.rcContact = wt.RECT(x - r, y - r, x + r, y + r)
    return c


class TouchPad:
    def __init__(self):
        self.hwnd = None
        self.downs = 0          # first fingers the anchor received
        self.missed = 0
        self.at = None          # where the anchor is shown (None: hidden)
        self._timer = None
        self._lock = threading.Lock()
        self._ready = threading.Event()
        self._proc = WNDPROC(self._wndproc)   # keep a reference: Windows calls it
        threading.Thread(target=self._loop, name="mlgg-touch-anchor", daemon=True).start()
        if not self._ready.wait(5) or not self.hwnd:
            raise TouchError("the touch anchor window didn't come up")
        if not user32.InitializeTouchInjection(2, 3):   # 2 contacts, no visual feedback
            raise TouchError(f"InitializeTouchInjection failed (error {ctypes.get_last_error()})")

    # ---------- the anchor window
    def _wndproc(self, hwnd, msg, wp, lp):
        if msg == WM_POINTERDOWN:
            self.downs += 1
            return 0                 # handled: Windows makes no mouse input of it
        if msg in (WM_POINTERUP, WM_POINTERUPDATE):
            return 0
        if msg in (WM_POINTERACTIVATE, WM_MOUSEACTIVATE):
            return 3                 # PA_NOACTIVATE / MA_NOACTIVATE: never take the focus
        if msg == WM_NCHITTEST:
            return 1                 # HTCLIENT
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def _loop(self):
        try:
            inst = kernel32.GetModuleHandleW(None)
            wc = WNDCLASSW()
            wc.lpfnWndProc = self._proc
            wc.hInstance = inst
            wc.lpszClassName = "MLGGTouchAnchor"
            wc.hbrBackground = gdi32.GetStockObject(4)  # BLACK_BRUSH
            user32.RegisterClassW(ctypes.byref(wc))
            # TOPMOST | TOOLWINDOW | LAYERED | NOACTIVATE, a hidden WS_POPUP
            self.hwnd = user32.CreateWindowExW(0x8 | 0x80 | 0x80000 | 0x08000000, "MLGGTouchAnchor", "",
                                               0x80000000, 0, 0, ANCHOR, ANCHOR, None, None, inst, None)
            if self.hwnd:
                user32.SetLayeredWindowAttributes(self.hwnd, 0, 1, 2)  # alpha 1/255: invisible
        finally:
            self._ready.set()
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _show(self, x, y):
        if self.at != (x, y):
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, x, y, ANCHOR, ANCHOR, SWP_NOACTIVATE | SWP_SHOWWINDOW)
            self.at = (x, y)
            time.sleep(SETTLE)
        else:
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0, KEEP)

    def hide(self):
        if self.hwnd:
            user32.SetWindowPos(self.hwnd, 0, 0, 0, 0, 0, KEEP | SWP_HIDEWINDOW)
        self.at = None

    def _linger(self):
        if self._timer:
            self._timer.cancel()
        self._timer = threading.Timer(LINGER, self._hide_if_idle)
        self._timer.daemon = True
        self._timer.start()

    def _hide_if_idle(self):
        if self._lock.acquire(blocking=False):  # not in the middle of a press
            try:
                self.hide()
            finally:
                self._lock.release()

    def _place_anchor(self, game_rect, x, y):
        """Show the anchor in a corner of the game (not where the press goes). Its centre, or None."""
        gx, gy, gw, gh = game_rect
        for ax, ay in ((gx, gy), (gx + gw - ANCHOR, gy), (gx, gy + gh - ANCHOR),
                       (gx + gw - ANCHOR, gy + gh - ANCHOR)):
            c = (ax + ANCHOR // 2, ay + ANCHOR // 2)
            if not _on_screen(*c) or (ax - 8 <= x <= ax + ANCHOR + 8 and ay - 8 <= y <= ay + ANCHOR + 8):
                continue
            self._show(ax, ay)
            if _root(*c) == self.hwnd:
                return c
            self.hide()
        return None

    # ---------- raising the game over a covering window
    def _raise(self, game, x, y):
        """Bring the game up over whatever covers (x, y) without focusing it. Returns how to put
        it back (or None if nothing was changed); the caller checks whether it worked."""
        undo = (_above(game), _topmost(game))
        user32.SetWindowPos(game, HWND_TOP, 0, 0, 0, 0, KEEP)
        if _root(x, y) != game and not undo[1]:
            user32.SetWindowPos(game, HWND_TOPMOST, 0, 0, 0, 0, KEEP)
        return undo

    @staticmethod
    def _lower(game, undo):
        above, was_topmost = undo
        if not was_topmost and _topmost(game):
            user32.SetWindowPos(game, HWND_NOTOPMOST, 0, 0, 0, 0, KEEP)
        if above and user32.IsWindow(above) and (was_topmost or not _topmost(above)):
            user32.SetWindowPos(game, above, 0, 0, 0, 0, KEEP)

    # ---------- a press
    def press(self, game, x, y, game_rect, verify=None):
        """Touch screen point (x, y) on the game. True if pressed, False if another window covers
        it (not pressed), None if verify() says the screen changed (not pressed)."""
        with self._lock:
            if self._timer:
                self._timer.cancel()
            if not _on_screen(x, y):
                return False
            undo = None
            if _root(x, y) != game:
                undo = self._raise(game, x, y)
                if _root(x, y) != game:
                    self._lower(game, undo)
                    return False
            try:
                anchor = self._place_anchor(game_rect, x, y)
                if anchor is None:
                    return False
                if verify and not verify():
                    return None
                cur = wt.POINT()
                user32.GetCursorPos(ctypes.byref(cur))
                focus = user32.GetForegroundWindow()
                before = self.downs
                fx, fy = anchor
                # The game's finger varies like a person's: where it lands (a pixel or two off),
                # its tip size, pressure, timing and a wobble while held. The anchor's finger stays
                # small and exact so it never strays off the 8 px anchor window.
                gx, gy = (round(v) for v in hz.spot(x, y))
                r, p = hz.tip(), hz.pressure(26000, 34000)
                self._inject(_finger(0, fx, fy, PRESSED, 1))
                time.sleep(hz.gap())
                self._inject(_finger(0, fx, fy, HELD, 1), _finger(1, gx, gy, PRESSED, r, p))
                time.sleep(hz.gap(0.01, 0.016))
                self._inject(_finger(0, fx, fy, F_UP, 1), _finger(1, gx, gy, HELD, r, p))
                end = time.time() + hz.hold()
                while time.time() < end:
                    time.sleep(random.uniform(0.02, 0.035))
                    if random.random() < 0.3:
                        gx, gy = hz.drift(gx, gy)
                    p = max(20000, min(36000, p + random.randint(-1500, 1500)))
                    self._inject(_finger(1, gx, gy, HELD, r, p))
                self._inject(_finger(1, gx, gy, F_UP, r, p))
                self._check(before, cur, focus)
                return True
            finally:
                if undo is not None:
                    self._lower(game, undo)
                self._linger()

    def _inject(self, *fingers):
        arr = (POINTER_TOUCH_INFO * len(fingers))(*fingers)
        if not user32.InjectTouchInput(len(fingers), arr):
            raise TouchError(f"InjectTouchInput failed (error {ctypes.get_last_error()})")

    def _check(self, before, cur, focus):
        """If the anchor didn't get the first finger, Windows made mouse input of it: undo that."""
        end = time.time() + 0.15
        while self.downs <= before and time.time() < end:
            time.sleep(0.01)
        if self.downs > before:
            return
        self.missed += 1
        self.at = None  # show it afresh next time
        user32.SetCursorPos(cur.x, cur.y)
        if focus and user32.IsWindow(focus) and user32.GetForegroundWindow() != focus:
            user32.SetForegroundWindow(focus)

    def close(self):
        if self._timer:
            self._timer.cancel()
        self.hide()


_pad = None


def touch_pad():
    """The process's TouchPad, made on first use. TouchError if touch injection can't work here."""
    global _pad
    if _pad is None:
        _pad = TouchPad()
        atexit.register(_pad.close)
    return _pad
