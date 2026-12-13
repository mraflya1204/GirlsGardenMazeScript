"""What the bot's log lines mean, for the window: their kind (for colours, icons and
filters), friendly screen names, and the short "Latest activity" wording.

The log lines themselves never change (other tools read them); this only reads them.
Voice (DESIGN_NOTES.md): short, plain, a little cheerful; kaomoji only in the friendly
wording, never instead of saying what happened and what to do.
"""
import re
import sys

from . import sessions

# The bot's screen ids -> what a person calls them
SCREEN_NAMES = {
    "maze_dive": "Maze Dive menu",
    "quest_prep": "Getting ready",
    "loading": "Loading…",
    "battle": "Battle",
    "victory": "Victory!",
    "defeat": "Defeat",
    "select_relic": "Choosing a relic",
    "select_route": "Choosing a route",
    "event_result": "Event result",
    "shop": "Shop",
    "mid_shop": "Mid-run shop",
    "support_select": "Choosing support",
    "select_helper": "Choosing a helper",
    "helper_list": "Helper list",
    "search_results": "Run results",
    "exit_dialog": "Ending the dive",
    "quit_ore_dialog": "Quit with Ore left?",
    "sale_popup": "Sale pop-up",
    "unknown": "Detecting…",
}

DRY_MARK = "⚗" if sys.platform == "win32" else "🧪"  # Tk on Windows may not draw emoji

# kind: icon, filter group
KINDS = {
    "action":  ("●", "actions"),
    "run":     ("★", "actions"),
    "screen":  ("◆", "screens"),
    "warning": ("▲", "warnings"),
    "error":   ("■", "warnings"),
    "stopped": ("■", None),        # a stop you asked for: not a warning
    "resumed": ("✓", None),
    "info":    ("·", None),
    "divider": ("✦", None),        # session start / end
    "note":    ("", None),         # the window's own "--- … ---" lines
}
FILTERS = {"All": None, "Actions": "actions", "Screens": "screens", "Warnings": "warnings"}
ASKED = ("stop requested", "key pressed", "Ctrl+C", "app closed")
WARN_WORDS = ("PAUSED", "stopped working", "couldn't", "didn't", "won't", "px wide",
              "battle lost", "cancelled", "Traceback", "killing")
TIME = re.compile(r"^(\d\d:\d\d:\d\d)  (.*)$")
SCREEN = re.compile(r"^screen: (\S+)")
CLICK = re.compile(r"^(?:\[dry-run\] would )?click (.+?) at (\(\d+, \d+\).*)$")
RUN = re.compile(r"^=== run (\d+) finished — Tatsumiya Ore final total: (\S+) ===")
NOTE = re.compile(r"^--- (.*) ---$")


def screen_name(sid):
    sid = (sid or "").strip()
    if not sid or sid in ("–", "-"):
        return "–"
    return SCREEN_NAMES.get(sid, sid.replace("_", " ").capitalize())


class Entry:
    """One log line, read: time, message, kind, and the parts the window shows."""
    __slots__ = ("raw", "time", "msg", "kind", "text", "muted", "group")

    def __init__(self, raw, kind=None):
        self.raw = raw
        m = TIME.match(raw)
        self.time, self.msg = (m.group(1), m.group(2)) if m else ("", raw)
        self.kind = kind or classify(self.msg)
        self.text, self.muted = render(self.kind, self.msg)
        self.group = KINDS[self.kind][1]

    @property
    def icon(self):
        return KINDS[self.kind][0]


def classify(msg):
    if sessions.START.search(msg) or sessions.END.search(msg):
        return "divider"
    if NOTE.match(msg):
        return "note"
    if SCREEN.match(msg):
        return "screen"
    if RUN.match(msg):
        return "run"
    if CLICK.match(msg):
        return "action"
    if msg.startswith("STOPPED:"):
        return "stopped" if any(k in msg for k in ASKED) else "error"
    if msg.startswith("resumed"):
        return "resumed"
    if "Error" in msg or "Traceback" in msg or msg.startswith("  File "):
        return "error"
    if any(w in msg for w in WARN_WORDS):
        return "warning"
    return "info"


def natural(text):
    """The bot's log lines use em dashes ("… — leaving"); on screen they read as plain
    punctuation. The log files keep the bot's own wording."""
    text = re.sub(r" — screenshot: (\S+)", r". Screenshot: \1", text)
    return text.replace(" — ", ", ").replace("—", ", ")


def render(kind, msg):
    """(main text, muted tail) as shown in the Log tab."""
    main, tail = _render(kind, msg)
    return natural(main), natural(tail)


def _render(kind, msg):
    if kind == "divider":
        s, e = sessions.START.search(msg), sessions.END.search(msg)
        if s:
            dry = " · dry run " + DRY_MARK if "dry run on" in s.group(2) else ""
            return f"✦ New dive started {s.group(1)[11:]}{dry} ✦", ""
        runs, ore = int(e.group(3)), int(e.group(4))
        return (f"✦ Dive ended {e.group(1)[11:]} · {e.group(2)} · {runs} run{'' if runs == 1 else 's'} · "
                f"{ore:,} Ore ✦", e.group(6))
    if kind == "note":
        return NOTE.match(msg).group(1), ""
    if kind == "run":
        m = RUN.match(msg)
        return f"Run {m.group(1)} finished · {m.group(2)} Tatsumiya Ore", ""
    if kind == "screen":
        sid = SCREEN.match(msg).group(1)
        return screen_name(sid), sid
    if kind == "action":
        m = CLICK.match(msg)
        prefix = "Would press " if msg.startswith("[dry-run]") else "Pressed "
        return prefix + m.group(1), m.group(2)  # coordinates: muted and smaller
    return msg, ""


def activity(entry):
    """Short friendly wording for the Dive tab's "Latest activity" (None: not shown there)."""
    text = _activity(entry)
    return None if text is None else natural(text)


def _activity(entry):
    k, msg = entry.kind, entry.msg
    if k == "divider":
        return "New dive started ✦" if sessions.START.search(msg) else "Dive finished, see you next time ♪"
    if k == "screen":
        sid = SCREEN.match(msg).group(1)
        return None if sid == "unknown" else f"Now on: {screen_name(sid)}"
    if k == "action":
        return entry.text
    if k == "run":
        m = RUN.match(msg)
        ore = m.group(2)
        return f"Run {m.group(1)} complete! +{ore} Ore ✧◝(⁰▿⁰)◜✧"
    if k == "resumed":
        return "Back to it! The game is visible again"
    if msg.startswith("PAUSED"):
        return "Paused: another window covers the game (・_・;)"
    if k in ("warning", "error", "stopped"):
        return msg.replace("STOPPED: ", "Stopped: ")
    return None


# ---------------------------------------------------------------- why it stopped
# (words in the bot's STOPPED reason, headline, what to do). First match wins.
STOP_HELP = [
    (("No window titled",), "Couldn't find the game window",
     "Start the game in windowed mode and open Maze Dive, then press Start."),
    (("isn't visible", "minimised", "has no size", "can't capture"), "The game window went out of sight",
     "Restore the game window (not minimised, on this desktop), then press Start."),
    (("stayed covered",), "The game stayed covered for too long",
     "Keep the game visible: put R.A.M.I. beside it, not on top. Then press Start."),
    (("server reset",), "The game is stuck on an empty cave (server reset)",
     "Restart the game and go back to Maze Dive, then press Start."),
    (("unrecognised screen",), "R.A.M.I. didn't recognise this screen",
     "Close any pop-up or go back to a Maze Dive screen, then press Start. A screenshot was saved."),
    (("stuck on",), "The game seemed stuck",
     "Check the game (a screenshot was saved), then press Start to carry on."),
    (("refused to click",), "Stopped before pressing a protected button",
     "A safety stop: nothing was pressed. Check the game, then press Start."),
    (("config error",), "A settings file has a mistake",
     "Open Settings and fix the value named here, then press Start."),
    (("error:",), "Something went wrong inside R.A.M.I.",
     "The last lines in the Log tab say what happened. Pressing Start usually carries on."),
    (("didn't stop within",), "The bot didn't stop in time and was ended",
     "Nothing is lost: the log file is complete. Press Start to carry on."),
]


def explain_stop(reason):
    """('asked', None, None) for a stop you asked for; otherwise ('problem', headline, help)
    — the headline says what happened, the help what to do (Nielsen #9)."""
    reason = (reason or "").strip()
    if any(k in reason for k in ASKED) and "didn't stop within" not in reason:
        return "asked", None, None
    for words, title, help_ in STOP_HELP:
        if any(w in reason for w in words):
            return "problem", title, help_
    return "problem", "The bot stopped: " + reason.split(" — screenshot:")[0], \
        "Check the game, then press Start. The Log tab has the details."


def screenshot_in(reason):
    """The screenshot path a STOPPED reason mentions, if any."""
    m = re.search(r" — screenshot: (.+)$", reason or "")
    return m.group(1).strip() if m else None
