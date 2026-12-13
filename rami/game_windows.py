"""Talking to the game on Windows: same interface as game_linux.py.

Capture: PrintWindow (renders the game even if partly covered), falling back to copying
the game's area of the screen. Input: SetCursorPos to move, SendInput to press and scroll.
Only the standard library (ctypes) is used.

Like on Linux, the bot works in "reference space" (the game's inside at 1920x1002) and the
game's window should have that shape: find_window() resizes a game window of another shape
to it (setting fit_game_window: false turns that off).
"""
import ctypes
import logging
import threading
import time
from ctypes import wintypes as wt

import cv2
import numpy as np

REF_W, REF_H = 1920, 1002
log = logging.getLogger("rami")

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

# Real pixels, not DPI-scaled ones (otherwise capture and clicks are off at 125 % / 150 %).
try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)  # per-monitor DPI aware
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

INPUT_MOUSE = 0
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, MOUSEEVENTF_WHEEL = 0x0002, 0x0004, 0x0800
WHEEL_DELTA = 120
GA_ROOT = 2
PW_CLIENTONLY, PW_RENDERFULLCONTENT = 1, 2
SRCCOPY, DIB_RGB_COLORS = 0x00CC0020, 0
SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x0002, 0x0004, 0x0010
GWL_STYLE, GWL_EXSTYLE = -16, -20
SPI_GETWORKAREA = 0x0030
VK = {"End": 0x23, "Home": 0x24, "Pause": 0x13, "Escape": 0x1B, "Insert": 0x2D,
      "Delete": 0x2E, "ScrollLock": 0x91, "Scroll_Lock": 0x91, **{f"F{i}": 0x6F + i for i in range(1, 13)}}

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsWindow.argtypes = [wt.HWND]
user32.IsIconic.argtypes = [wt.HWND]
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetDC.argtypes = [wt.HWND]
user32.GetDC.restype = wt.HDC
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
user32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.WindowFromPoint.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.GetAncestor.restype = wt.HWND
user32.GetForegroundWindow.restype = wt.HWND
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, wt.UINT]
user32.AdjustWindowRectEx.argtypes = [ctypes.POINTER(wt.RECT), wt.DWORD, wt.BOOL, wt.DWORD]
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = wt.LONG
user32.SystemParametersInfoW.argtypes = [wt.UINT, wt.UINT, ctypes.c_void_p, wt.UINT]
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.BitBlt.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                         wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
gdi32.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p,
                            ctypes.c_void_p, wt.UINT]
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wt.HDC]


class GameNotFound(RuntimeError):
    pass


class StopKey(threading.Thread):
    """Watches a key (End by default). Like on Linux it only counts while the game is the
    active window, so pressing End while typing elsewhere doesn't stop the bot."""

    def __init__(self, x_display=None, key: str = "End", window_title: str = "MUV-LUV GIRLS GARDEN X"):
        super().__init__(daemon=True)
        if key not in VK and not (len(key) == 1 and key.isalnum()):
            raise ValueError(f"unknown stop key {key!r} (use End, Home, Pause, F1-F12, a letter …)")
        self.key = key
        self.vk = VK.get(key) or ord(key.upper())
        self.title = window_title.lower()
        self.pressed = threading.Event()

    def run(self):
        while not self.pressed.is_set():
            if user32.GetAsyncKeyState(self.vk) & 0x8000 and self.title in _title(
                    user32.GetForegroundWindow()).lower():
                self.pressed.set()
            time.sleep(0.05)


def _title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _send(*inputs):
    arr = (INPUT * len(inputs))(*inputs)
    if user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT)) != len(inputs):
        raise OSError(f"SendInput failed (error {ctypes.get_last_error()}) — "
                      "is the game running as administrator? Then run R.A.M.I. as administrator too.")


def _mouse(flags, data=0):
    return INPUT(type=INPUT_MOUSE, u=_INPUTUNION(mi=MOUSEINPUT(0, 0, data & 0xFFFFFFFF, flags, 0, 0)))


class Game:
    def __init__(self, title: str, x_display=None, fit_window: bool = True, input_mode: str = "automatic"):
        self.title = title
        self.fit_window = fit_window
        self.input_mode = input_mode
        self.touch = None
        self.win = None
        self.ui = True  # nothing to open on Windows; kept for the shared interface
        self.warned_shape = False

    # ---------- window ----------
    def find_window(self):
        found = []

        def each(hwnd, _):
            if user32.IsWindowVisible(hwnd) and self.title.lower() in _title(hwnd).lower():
                found.append(hwnd)
            return True

        user32.EnumWindows(WNDENUMPROC(each), 0)
        if not found:
            raise GameNotFound(f'No window titled "{self.title}" — is the game running?')
        self.win = max(found, key=lambda h: self._client_size(h)[0] * self._client_size(h)[1])
        if self.fit_window:
            self._fit_shape()
        return self.win

    @staticmethod
    def _client_size(hwnd):
        r = wt.RECT()
        user32.GetClientRect(hwnd, ctypes.byref(r))
        return r.right - r.left, r.bottom - r.top

    def _geometry(self):
        if self.win is None or not user32.IsWindow(self.win):
            self.find_window()
        w, h = self._client_size(self.win)
        p = wt.POINT(0, 0)
        user32.ClientToScreen(self.win, ctypes.byref(p))
        return p.x, p.y, w, h

    def _fit_shape(self):
        """Resize the game window so its inside has the 1920x1002 shape the bot was made for
        (as large as fits the screen's work area). Some games refuse; then it warns once."""
        w, h = self._client_size(self.win)
        if w <= 0 or h <= 0 or abs(w / h - REF_W / REF_H) < 0.01:
            return
        work = wt.RECT()
        user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(work), 0)
        style = user32.GetWindowLongW(self.win, GWL_STYLE) & 0xFFFFFFFF
        exstyle = user32.GetWindowLongW(self.win, GWL_EXSTYLE) & 0xFFFFFFFF
        frame = wt.RECT(0, 0, 100, 100)
        user32.AdjustWindowRectEx(ctypes.byref(frame), style, False, exstyle)
        extra_w, extra_h = (frame.right - frame.left) - 100, (frame.bottom - frame.top) - 100
        max_w = (work.right - work.left) - extra_w
        max_h = (work.bottom - work.top) - extra_h
        cw = min(w, max_w, int(max_h * REF_W / REF_H))
        ch = round(cw * REF_H / REF_W)
        user32.SetWindowPos(self.win, None, 0, 0, cw + extra_w, ch + extra_h,
                            SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE)
        time.sleep(0.5)

    def capture(self) -> np.ndarray:
        """Return the game's inside as a BGR image resized to reference space."""
        if self.win is None or not user32.IsWindow(self.win):
            self.find_window()
        if user32.IsIconic(self.win):
            raise GameNotFound("the game window is minimised")
        _, _, w, h = self._geometry()
        if w <= 0 or h <= 0:
            raise GameNotFound("the game window has no size")
        img = self._print_window(w, h)
        if img is None or img.mean() < 2:  # some games draw black through PrintWindow
            img = self._from_screen(w, h)
        if not self.warned_shape and abs(w / h - REF_W / REF_H) > 0.02:
            self.warned_shape = True
            print(f"warning: the game's inside is {w}x{h}, a different shape from 1920x1002 — "
                  "make the game windowed with that shape, or buttons may not be found", flush=True)
        self.source_width = w  # text reading sharpens when the window is smaller than REF_W
        if (w, h) != (REF_W, REF_H):
            img = cv2.resize(img, (REF_W, REF_H), interpolation=cv2.INTER_AREA)
        return img

    def _grab(self, w, h, draw):
        src = user32.GetDC(None)
        mem = gdi32.CreateCompatibleDC(src)
        bmp = gdi32.CreateCompatibleBitmap(src, w, h)
        old = gdi32.SelectObject(mem, bmp)
        try:
            if not draw(mem):
                return None
            bmi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
            buf = ctypes.create_string_buffer(w * h * 4)
            if not gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bmi), DIB_RGB_COLORS):
                return None
            return np.frombuffer(buf, np.uint8).reshape(h, w, 4)[:, :, :3].copy()
        finally:
            gdi32.SelectObject(mem, old)
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(mem)
            user32.ReleaseDC(None, src)

    def _print_window(self, w, h):
        return self._grab(w, h, lambda mem: user32.PrintWindow(
            self.win, mem, PW_CLIENTONLY | PW_RENDERFULLCONTENT))

    def _from_screen(self, w, h):
        x, y, _, _ = self._geometry()
        screen = user32.GetDC(None)
        try:
            return self._grab(w, h, lambda mem: gdi32.BitBlt(mem, 0, 0, w, h, screen, x, y, SRCCOPY))
        finally:
            user32.ReleaseDC(None, screen)

    # ---------- input ----------
    def open_input(self) -> str:
        """Get ready to press. Returns how the bot will press, for the log."""
        if self.input_mode == "automatic":
            try:
                from .touch_windows import touch_pad
                self.touch = touch_pad()
                return "automatic (touch: your mouse cursor stays free)"
            except Exception as err:
                self.touch = None
                return f"cursor — automatic mode isn't available here ({err})"
        return "cursor (the bot moves the mouse)"

    def close(self):
        if self.touch:
            self.touch.close()

    def _to_screen(self, x, y):
        wx, wy, w, h = self._geometry()
        return round(wx + x * w / REF_W), round(wy + y * h / REF_H)

    def pointer_on_game(self) -> bool:
        """True if the window under the pointer is the game (not something covering it)."""
        p = wt.POINT()
        user32.GetCursorPos(ctypes.byref(p))
        under = user32.WindowFromPoint(p)
        return bool(under) and user32.GetAncestor(under, GA_ROOT) == self.win

    def scroll(self, x, y, notches) -> bool:
        """Mouse-wheel at reference-space (x, y): negative notches scroll down."""
        user32.SetCursorPos(*self._to_screen(x, y))
        time.sleep(0.3)
        if not self.pointer_on_game():
            return False
        step = -WHEEL_DELTA if notches < 0 else WHEEL_DELTA
        for _ in range(abs(notches)):
            _send(_mouse(MOUSEEVENTF_WHEEL, step))
            time.sleep(0.08)
        return True

    def click(self, x, y, verify=None):
        """Click at reference-space (x, y) inside the game. Returns True if pressed, False
        (without pressing) if the game isn't under the pointer, None (without pressing) if
        verify() — called after hovering, right before the press — says the screen changed."""
        if self.touch:
            if self.win is None or not user32.IsWindow(self.win):
                self.find_window()
            gx, gy, gw, gh = self._geometry()
            sx, sy = self._to_screen(x, y)
            try:
                return self.touch.press(self.win, sx, sy, (gx, gy, gw, gh), verify)
            except Exception as err:  # touch stopped working: use the mouse from now on
                log.info("automatic mode stopped working (%s) — using the mouse cursor from now on", err)
                self.touch.close()
                self.touch = None
        sx, sy = self._to_screen(x, y)
        for dx in (-20, -10, 0):  # Unity only registers a press after the pointer hovered it
            user32.SetCursorPos(sx + dx, sy)
            time.sleep(0.08)
        time.sleep(0.3)
        if not self.pointer_on_game():
            return False  # something else is on top of the game: never click it
        if verify and not verify():
            return None
        _send(_mouse(MOUSEEVENTF_LEFTDOWN))
        time.sleep(0.12)
        _send(_mouse(MOUSEEVENTF_LEFTUP))
        return True
