"""Which keys can be the stop key, and their names.

Names are Tk / X keysym names (End, Home, Pause, Insert, Delete, Scroll_Lock, Escape, F1-F12,
a letter or a digit), so the same setting works for the Linux key grab, the Windows key
watcher and the R.A.M.I. window's own shortcut.
"""
import re

NAMED = ["End", "Home", "Pause", "Insert", "Delete", "Scroll_Lock", "Escape"] + [f"F{i}" for i in range(1, 13)]
ALIASES = {"ScrollLock": "Scroll_Lock", "Esc": "Escape", "Del": "Delete", "Ins": "Insert"}


def normalise(key):
    """The stored name for a key, or None if it can't be the stop key."""
    key = ALIASES.get(str(key).strip(), str(key).strip())
    for name in NAMED:
        if key.lower() == name.lower():
            return name
    if re.fullmatch(r"[A-Za-z0-9]", key):
        return key.lower()
    return None


def label(key):
    """How a key is shown to people: Scroll_Lock -> Scroll Lock, a -> A."""
    key = normalise(key) or str(key)
    return key.replace("_", " ") if len(key) > 1 else key.upper()


ALLOWED_TEXT = "End, Home, Pause, Insert, Delete, Scroll Lock, Escape, F1–F12, a letter or a digit"
