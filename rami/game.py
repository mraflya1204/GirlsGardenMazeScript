"""Talking to the game: find its window, capture it, click it, watch the stop key.

The rest of the bot only uses Game, GameNotFound, StopKey and REF_W/REF_H from here;
each system has its own implementation with the same interface:
  Linux (KDE Wayland + XWayland): game_linux.py   Xlib capture, /dev/uinput mouse
  Windows:                        game_windows.py  GDI capture, SendInput mouse
"""
import sys

if sys.platform == "win32":
    from .game_windows import REF_H, REF_W, Game, GameNotFound, StopKey  # noqa: F401
else:
    from .game_linux import REF_H, REF_W, Game, GameNotFound, StopKey  # noqa: F401
