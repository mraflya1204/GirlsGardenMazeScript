"""R.A.M.I. (Routine Automation & Maze Intelligence): the window to run the Maze Dive bot for
Muv-Luv Girls Garden X and watch its log:  .venv/bin/python -m rami.gui

The bot runs as its own process (python -m rami), exactly as from a terminal; this window
only shows its output. Stop asks it to finish cleanly (same as stop.sh) and only kills it
if it hasn't stopped after STOP_GRACE seconds.
"""
import os
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from . import theme as T
from . import ui
from . import updater
from . import wording
from .logview import LogView
from . import sessions  # noqa: E402
from .paths import APP_DIR as ROOT, ASSET_DIR, CONFIG_DIR, FROZEN, LOG_DIR, STOP_FILE, UNKNOWN_DIR  # noqa: E402
from .version import VERSION
STOP_GRACE = 15        # seconds to wait for a clean stop before killing the bot
ASKED = wording.ASKED   # stops you asked for: not errors
ACTIVITY_ROWS = 3       # lines in "Latest activity"
# The status pill: icon, words, colour — never colour alone
STATUS = {
    "idle":     ("○", "Idle", T.MUTED, "Not started yet. Press Start (Ctrl+Enter) on any Maze Dive screen."),
    "running":  ("●", "Running", T.MINT, "The bot is playing."),
    "dry":      ("●", "Dry run", T.LAVENDER, "Dry run: watching and logging only, nothing is pressed."),
    "paused":   ("Ⅱ", "Paused", T.PEACH, "Waiting: see the note below the header."),
    "stopping": ("◌", "Stopping…", T.PEACH, "The bot finishes its current step, then stops."),
    "stopped":  ("■", "Stopped", T.MUTED, "Stopped. Press Start to dive again."),
    "problem":  ("■", "Stopped · needs a look", T.CORAL, "Stopped by a problem: the Dive tab says what to do."),
}
DRY_TIP = ("Dry run: the bot only watches and writes in the log what it would press. It never presses "
           "anything, so it's a safe way to check it recognises your screens. Applies at the next Start.")
CONTROL_TIP = ("How R.A.M.I. presses the game (applies at the next Start):\n"
               "• Automatic: touch input, your mouse stays free. If touch can't work, it falls back to the mouse.\n"
               "• Cursor: moves your real mouse pointer, so don't use the mouse meanwhile.\n"
               "With the game in gamescope (Linux) it plays in the background either way.")
LOCKED = "Change it while the bot is stopped (it applies at the next Start)"


# Colours, fonts and shapes: rami/theme.py; the drawn widgets: rami/ui.py.
# (The names below are kept for settings_window.py until it is reworked.)
BG, SURFACE, SURFACE_HI, BORDER = T.BG, T.SURFACE, T.SURFACE_HI, T.BORDER_HI
TEXT, MUTED, FAINT = T.TEXT, T.MUTED, T.FAINT
ACCENT, ACCENT_HI, GREEN, RED, AMBER = T.PINK, T.PINK_HI, T.MINT, T.CORAL, T.PEACH


def pick_font(root, *families):
    """Old helper (settings_window.py): the body font of the theme."""
    return T.font("body").cget("family")


class FlatButton(ui.PillButton):
    """Old signature (settings_window.py): fill == ACCENT means the primary button."""

    def __init__(self, parent, text, command, fill, fg, hover, outline=None, font=None):
        super().__init__(parent, text, command, kind="primary" if fill == ACCENT else "quiet",
                         outer=parent.cget("bg"))


class App:
    def __init__(self, root):
        self.root = root
        self.proc = None
        self.lines = queue.Queue()
        self.calls = queue.Queue()  # work from other threads, run on the window's thread
        self.stop_asked_at = None
        self.ore_total = 0
        self.release = None  # a newer release, once found
        self.session_path = None  # the running session's log file (from its header line)
        self.footer_seen = False
        self.stopped_by_problem = False
        self.stop_key_name = "End"
        self.alltime_base, self.alltime_running = None, False
        self.session_start = None
        self.updating = False

        if not T.fonts:  # main() does this; other callers may not have
            T.init(root)
        f_body, f_hint, f_small = T.font("body"), T.font("hint"), T.font("small")
        p = T.px

        root.title("R.A.M.I. · Maze Dive")
        root.geometry(f"{p(800)}x{p(590)}")
        root.minsize(p(580), p(400))
        root.configure(bg=T.BG)
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Header: mascot, title, subtitle, version, status pill
        header = tk.Frame(root, bg=T.BG)
        header.pack(fill="x", padx=p(T.PAD), pady=(p(14), p(6)))
        self.icon = self.logo = None
        try:  # window / taskbar icon (also used by the Settings window) and the header mascot
            from PIL import Image, ImageTk
            img = Image.open(ASSET_DIR / "logo.png")
            self.icon = ImageTk.PhotoImage(img)
            root.iconphoto(True, self.icon)
            self.logo = ImageTk.PhotoImage(img.resize((p(60), p(60)), Image.LANCZOS))
            tk.Label(header, image=self.logo, bg=T.BG).pack(side="left", padx=(0, p(10)))
        except Exception:
            pass
        titles = tk.Frame(header, bg=T.BG)
        titles.pack(side="left")
        row = tk.Frame(titles, bg=T.BG)
        row.pack(anchor="w")
        title = tk.Label(row, text="R.A.M.I.", font=T.font("title"), bg=T.BG, fg=T.PINK_SOFT)
        title.pack(side="left")
        ui.Tooltip(title, "R.A.M.I. — Routine Automation & Maze Intelligence\n"
                          "A Maze Dive helper for Muv-Luv Girls Garden X")
        tk.Label(row, text=VERSION, font=f_small, bg=T.BG, fg=T.FAINT).pack(side="left", padx=(p(8), 0),
                                                                          pady=(p(8), 0))
        tk.Label(titles, text="Routine Automation & Maze Intelligence", font=f_hint, bg=T.BG,
                 fg=T.MUTED).pack(anchor="w")
        self.pill = ui.Badge(header, outer=T.BG)
        self.pill.pack(side="right")
        # "Update to vX" appears here once a newer release is found (Windows exe only)
        self.update_lbl = tk.Label(header, font=T.font("button"), bg=T.BG, fg=T.PEACH, cursor="hand2",
                                   padx=p(12))
        self.update_lbl.bind("<Button-1>", lambda _: self.update_clicked())

        # Controls (packed first, at the bottom: visible on both tabs and always keep their space)
        bar = tk.Frame(root, bg=T.BG)
        bar.pack(side="bottom", fill="x", padx=p(T.PAD), pady=(p(6), p(14)))
        self.start_btn = ui.PillButton(bar, "▶  Start", self.start, kind="primary", outer=T.BG,
                                       tooltip="Start the bot (Ctrl+Enter). It plays from any Maze Dive screen.")
        self.start_btn.pack(side="left")
        self.stop_btn = ui.PillButton(bar, "■  Stop", self.stop, kind="danger", outer=T.BG,
                                      tooltip=lambda: f"Stop after the current step ({self.stop_key_name}, "
                                                      "in the game or here; or stop.sh)")
        self.stop_btn.pack(side="left", padx=(p(10), 0))
        self.stop_btn.set_enabled(False, "Not running")
        self.dry = tk.BooleanVar(value=False)
        self.dry_toggle = ui.Toggle(bar, "Dry run", command=lambda on: self.dry.set(on), outer=T.BG,
                                    tooltip=DRY_TIP)
        self.dry_toggle.pack(side="left", padx=(p(16), 0))
        self.dry_lbl = self.dry_toggle  # (old name)
        self.dry.trace_add("write", lambda *_: self.draw_dry())
        # Control: how the bot presses. Saved in settings.yaml; used from the next Start.
        ctl = tk.Frame(bar, bg=T.BG)
        ctl.pack(side="left", padx=(p(16), 0))
        ctl_lbl = tk.Label(ctl, text="Control", font=f_hint, bg=T.BG, fg=T.MUTED)
        ctl_lbl.pack(side="left", padx=(0, p(6)))
        ui.Tooltip(ctl_lbl, CONTROL_TIP)
        self.mode = "cursor" if str(self.setting("input_mode", "automatic")).lower() == "cursor" else "automatic"
        self.mode_switch = ui.Segmented(ctl, ("Automatic", "Cursor"), self.mode.capitalize(),
                                        command=lambda v: self.set_mode(v.lower()), outer=T.BG,
                                        tooltip=CONTROL_TIP)
        self.mode_switch.pack(side="left")
        self.mode_lbl = ctl  # (old name)
        self.settings_win = None

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Rami.Vertical.TScrollbar", background=T.SURFACE_HI, troughcolor=T.SURFACE_LO,
                        bordercolor=T.SURFACE_LO, arrowcolor=T.MUTED, lightcolor=T.SURFACE_HI,
                        darkcolor=T.SURFACE_HI, gripcount=0, arrowsize=p(10))
        style.map("Rami.Vertical.TScrollbar", background=[("active", T.BORDER_HI)])

        # Tabs: Dive (the dashboard) and Log
        tabs = tk.Frame(root, bg=T.BG)
        tabs.pack(fill="x", padx=p(T.PAD), pady=(p(2), p(4)))
        self.tabs_row = tabs
        # Paused: impossible to miss, on both tabs (between the header and the tabs)
        self.pause_banner = ui.Banner(root)
        self.tab_btns = {}
        for i, name in enumerate(("Dive", "Log")):
            b = ui.PillButton(tabs, ("✦  " if name == "Dive" else "☰  ") + name, lambda n=name: self.show_tab(n),
                              kind="ghost", outer=T.BG, padx=16, pady=5,
                              tooltip=f"{name} (Ctrl+{i + 1})")
            b.pack(side="left", padx=(0 if i == 0 else p(6), 0))
            self.tab_btns[name] = b
        for text, action, tip in (("Screenshots ↗", self.open_unknown, "Screens the bot didn't know, and stop screenshots"),
                                  ("⚙  Settings", self.open_settings, "Relics, shop, support units, floor step, stop key")):
            b = ui.PillButton(tabs, text, action, kind="ghost", outer=T.BG, font="hint", padx=12, pady=5, tooltip=tip)
            b.pack(side="right", padx=(p(6), 0))
        self.alerts = 0
        self.alert_badge = ui.Badge(tabs, outer=T.BG, font="small", padx=8, pady=2)
        ui.Tooltip(self.alert_badge, "Warnings or stops since you last looked at the Log")
        self.alert_badge.bind("<Button-1>", lambda _: self.show_tab("Log"))
        self.pages = {"Dive": tk.Frame(root, bg=T.BG), "Log": tk.Frame(root, bg=T.BG)}

        # Dive tab: stat cards, stop reason, latest activity
        dive = self.pages["Dive"]
        cards = tk.Frame(dive, bg=T.BG)
        cards.pack(fill="x", padx=p(T.PAD - T.GLOW_SIZE))
        self.screen, self.runs, self.ore = tk.StringVar(value="–"), tk.StringVar(value="0"), tk.StringVar(value="0")
        self.value_labels, self.captions = {}, {}
        for i, (label, var, caption) in enumerate((("SCREEN", self.screen, "where the game is now"),
                                                   ("RUNS", self.runs, "this session"),
                                                   ("ORE EARNED", self.ore, "this session"))):
            card = ui.Card(cards, pad=12)
            card.grid(row=0, column=i, sticky="nsew")
            cards.columnconfigure(i, weight=2 if i == 0 else 1, uniform="cards")
            top = tk.Frame(card.body, bg=T.SURFACE)
            top.pack(fill="x")
            tk.Label(top, text=label, font=f_small, bg=T.SURFACE, fg=T.MUTED).pack(side="left")
            if i:  # a small sparkle on the counters
                tk.Label(top, text="✦", font=f_small, bg=T.SURFACE, fg=T.PINK_SOFT).pack(side="right")
            value = tk.Label(card.body, textvariable=var, font=T.font("value"), bg=T.SURFACE, fg=T.TEXT,
                             anchor="w")
            value.pack(fill="x")
            cap = tk.Label(card.body, text=caption, font=f_hint, bg=T.SURFACE, fg=T.FAINT, anchor="w")
            cap.pack(fill="x")
            self.value_labels[label], self.captions[label] = value, cap

        # Why the bot stopped: a coral banner with what to do, or a quiet line for a stop you asked for
        self.reason = tk.StringVar(value="")
        self.stop_banner = ui.Banner(dive)
        self.reason_lbl = tk.Label(dive, textvariable=self.reason, font=f_hint, bg=T.BG, fg=T.MUTED,
                                   anchor="w", justify="left", wraplength=p(740))

        # Latest activity: the last few things the bot did, in plain words
        self.activity_card = ui.Card(dive, pad=12)
        self.activity_card.pack(fill="x", padx=p(T.PAD - T.GLOW_SIZE))
        act = self.activity_card.body
        head = tk.Frame(act, bg=T.SURFACE)
        head.pack(fill="x", pady=(0, p(4)))
        tk.Label(head, text="LATEST ACTIVITY", font=f_small, bg=T.SURFACE, fg=T.MUTED).pack(side="left")
        more = tk.Label(head, text="Full log →", font=f_hint, bg=T.SURFACE, fg=T.MUTED, cursor="hand2")
        more.pack(side="right")
        more.bind("<Button-1>", lambda _: self.show_tab("Log"))
        more.bind("<Enter>", lambda _: more.config(fg=T.PINK_SOFT))
        more.bind("<Leave>", lambda _: more.config(fg=T.MUTED))
        self.activity = []          # (time, kind, text), newest last
        self.activity_rows = []
        for i in range(ACTIVITY_ROWS):
            row = tk.Frame(act, bg=T.SURFACE)
            row.pack(fill="x", pady=p(1))
            tm = tk.Label(row, font=f_hint, bg=T.SURFACE, fg=T.FAINT, width=8, anchor="w")
            tm.pack(side="left")
            ic = tk.Label(row, font=f_body, bg=T.SURFACE, width=2)
            ic.pack(side="left")
            tx = tk.Label(row, font=f_body, bg=T.SURFACE, fg=T.TEXT, anchor="w", justify="left")
            tx.pack(side="left", fill="x", expand=True)
            self.activity_rows.append((tm, ic, tx))
        self.draw_activity()

        # Log tab
        self.logview = LogView(self.pages["Log"], on_alert=self.log_alert)
        self.logview.pack(fill="both", expand=True, padx=p(T.PAD), pady=(p(2), 0))

        self.show_tab("Dive")
        root.bind("<Control-Key-1>", lambda _: self.show_tab("Dive"))
        root.bind("<Control-Key-2>", lambda _: self.show_tab("Log"))
        root.bind("<Control-f>", lambda _: (self.show_tab("Log"), self.logview.focus_search()))
        self.status = None
        self.set_status("idle")
        self.draw_alltime()
        root.bind("<Control-Return>", lambda _: self.start())
        root.bind("<Control-KP_Enter>", lambda _: self.start())
        ui.Tooltip(self.captions["ORE EARNED"], lambda: "All-time: the Ore of every session still kept in "
                   f"logs/ (the newest {sessions.keep_count({'log_keep': self.setting('log_keep', 50)})}; "
                   "change it in Settings › Logs)")

        self.root.after(100, self.pump)
        self.stop_binds = []
        self.bind_stop_key()
        if updater.available():
            updater.clean_leftovers()
        if updater.available() and self.setting("check_updates", True) is not False:
            threading.Thread(target=self.check_update, daemon=True).start()

    def bind_stop_key(self):
        """The stop key also works while this window is active (same as the Stop button)."""
        from .keys import normalise
        for seq in self.stop_binds:
            self.root.unbind(seq)
        key = normalise(self.setting("stop_key", "End")) or "End"
        self.stop_key_name = key
        self.stop_btn.set_text(f"■  Stop · {key}")
        names = [key, key.upper()] if len(key) == 1 and key.isalpha() else [key]
        self.stop_binds = [f"<KeyPress-{n}>" for n in names]
        for seq in self.stop_binds:
            self.root.bind(seq, self.stop_key_pressed)

    def stop_key_pressed(self, event):
        # Not while typing in the search box or moving around in the log (End / Home / …):
        # the Stop button and the stop key in the game always work.
        if isinstance(event.widget, (tk.Entry, tk.Text)):
            return
        self.stop()

    # ------------------------------------------------------------------ updates
    def setting(self, key, default):
        try:
            import yaml
            s = yaml.safe_load((CONFIG_DIR / "settings.yaml").read_text(encoding="utf-8")) or {}
            return s.get(key, default)
        except Exception:
            return default

    def check_update(self):
        try:
            release = updater.check()
        except Exception as err:  # offline, GitHub down, rate limit: just don't offer one
            self.calls.put(lambda: self.add(f"--- couldn't check for updates ({err}) ---", "gui"))
            return
        if release:
            self.calls.put(lambda: self.offer_update(release))

    def offer_update(self, release):
        self.release = release
        self.update_lbl.config(text=f"⬆  Update to {release['tag']}")
        self.update_lbl.pack(side="right")
        self.add(f"--- {release['tag']} is available (this is {VERSION}): click Update to install it ---", "run")

    def update_clicked(self):
        from tkinter import messagebox
        if self.updating or not self.release:
            return
        if self.proc and self.proc.poll() is None:
            messagebox.showinfo("Update", "Stop the bot first, then click Update again.", parent=self.root)
            return
        size = self.release.get("size", 0) / 1048576
        if not messagebox.askyesno(
                "Update R.A.M.I.",
                f"Download and install {self.release['tag']} ({size:.0f} MB)?\n\n"
                "R.A.M.I. closes, updates and opens again. Your config, logs and screenshots are kept.",
                parent=self.root):
            return
        self.updating = True
        self.start_btn.set_enabled(False, "Updating — R.A.M.I. reopens when it is done")
        self.update_lbl.config(text="Downloading…", cursor="")
        threading.Thread(target=self.do_update, daemon=True).start()

    def do_update(self):
        last = [0]

        def progress(done, total):
            pct = int(done * 100 / total) if total else 0
            if pct != last[0]:
                last[0] = pct
                self.calls.put(lambda: self.update_lbl.config(text=f"Downloading… {pct}%"))
        try:
            updater.prepare(self.release, progress)
        except Exception as err:
            msg = str(err)

            def failed():
                self.updating = False
                self.start_btn.set_enabled(True)
                self.update_lbl.config(text=f"⬆  Update to {self.release['tag']}", cursor="hand2")
                self.add(f"--- update failed: {msg} ---", "stop")
            self.calls.put(failed)
            return

        def install():
            self.add("--- installing the update: R.A.M.I. will reopen ---", "run")
            self.root.update()
            updater.launch()
            self.root.destroy()
        self.calls.put(install)

    def running(self):
        return bool(self.proc and self.proc.poll() is None)

    def toggle_dry(self):
        if not self.running():
            self.dry.set(not self.dry.get())

    def draw_dry(self):
        self.dry_toggle.set(self.dry.get())

    def set_mode(self, mode):
        if self.running():
            self.draw_mode()
            return  # applies at Start: don't change it under a running bot
        from .settings_window import write_setting
        self.mode = mode
        write_setting("input_mode", self.mode,
                      "cursor: the bot moves your mouse | automatic: touch, your mouse stays free")
        self.draw_mode()

    def toggle_mode(self):
        self.set_mode("cursor" if self.mode == "automatic" else "automatic")

    def draw_mode(self):
        self.mode_switch.set(self.mode.capitalize())

    def lock_options(self, locked):
        """Dry run and Control apply at Start: greyed out (with the reason) while running."""
        self.dry_toggle.set_enabled(not locked, LOCKED)
        self.mode_switch.set_enabled(not locked, LOCKED)

    def set_status(self, status):
        icon, text, colour, tip = STATUS[status]
        self.status = status
        self.pill.set(f"{icon}  {text}", T.mix(colour, T.BG, 0.16), colour, edge=T.mix(colour, T.BG, 0.45))
        self.pill_tip = tip
        if not getattr(self, "pill_tooltip", None):
            self.pill_tooltip = ui.Tooltip(self.pill, lambda: self.pill_tip)

    def set_state(self, text, colour):
        """Old way to set the pill with any words (the local auto-fix window uses it)."""
        self.pill.set("●  " + text, T.mix(colour, T.BG, 0.16), colour, edge=T.mix(colour, T.BG, 0.45))
        self.pill_tip = text

    def set_paused(self, title, text):
        if self.status != "paused":
            self.status_before_pause = self.status
        self.set_status("paused")
        self.pause_banner.show(T.PEACH, "Ⅱ", title, text)
        self.pause_banner.pack(fill="x", padx=T.px(T.PAD - T.GLOW_SIZE), before=self.tabs_row)

    def clear_paused(self):
        if self.status == "paused":
            self.set_status(getattr(self, "status_before_pause", "running"))
        self.pause_banner.pack_forget()

    def set_reason(self, text):
        """Why the bot stopped: what happened and what to do (empty: hide)."""
        self.reason.set(text)
        self.stop_banner.pack_forget()
        self.reason_lbl.pack_forget()
        if not text:
            return
        kind, title, help_ = wording.explain_stop(text)
        if kind == "asked":
            self.reason.set("Stopped as you asked. Press Start to dive again ♪")
            self.reason_lbl.pack(fill="x", padx=T.px(T.PAD), pady=(T.px(2), T.px(4)), before=self.activity_card)
            return
        self.stopped_by_problem = True
        actions = [("See the log", lambda: self.show_tab("Log"))]
        if wording.screenshot_in(text):
            actions.insert(0, ("Open Screenshots", self.open_unknown))
        detail = text.split(" — screenshot:")[0]
        self.stop_banner.show(T.CORAL, "■", title, f"{help_}\nDetails: {detail}", actions)
        self.stop_banner.pack(fill="x", padx=T.px(T.PAD - T.GLOW_SIZE), before=self.activity_card)

    # ------------------------------------------------------------------ bot process
    def start(self):
        if self.updating:
            return
        if self.proc and self.proc.poll() is None:
            return
        STOP_FILE.unlink(missing_ok=True)
        if FROZEN:  # the Windows exe: its bot companion sits next to it
            cmd = [str(ROOT / "rami-bot.exe")]
        else:
            cmd = [sys.executable, "-u", "-m", "rami"]
        cmd += ["--dry-run"] if self.dry.get() else []
        extra = {"creationflags": 0x08000000} if sys.platform == "win32" else {}  # no console window
        env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
        self.proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, encoding="utf-8", errors="replace", bufsize=1,
                                     env=env, **extra)
        threading.Thread(target=self.read_output, args=(self.proc,), daemon=True).start()
        self.stopped_by_problem = False
        self.pause_banner.pack_forget()
        self.stop_asked_at = None
        self.ore_total = 0
        self.session_path = self.session_start = None
        self.runs.set("0"); self.ore.set("0"); self.screen.set(wording.screen_name("unknown")); self.set_reason("")
        self.footer_seen = False
        self.logview.new_session()
        self.activity = []
        self.draw_activity()
        self.alerts, self.alert_error = 0, False
        self.alert_badge.pack_forget()
        self.alltime_base, self.alltime_running = sessions.all_time_ore(), True
        self.draw_alltime()
        self.set_status("dry" if self.dry.get() else "running")
        self.lock_options(True)
        self.start_btn.set_enabled(False, "Already running")
        self.stop_btn.set_enabled(True)

    def read_output(self, proc):
        # every line carries its process: after a quick restart the old bot's last lines (and
        # its exit) must not land on the new session
        for line in proc.stdout:
            self.lines.put((proc, line.rstrip("\n")))
        proc.wait()
        self.lines.put((proc, None))  # finished

    def stop(self, why=""):
        if not (self.proc and self.proc.poll() is None):
            return
        STOP_FILE.write_text(why, encoding="utf-8")  # the bot checks for it, stops cleanly, logs why
        self.stop_asked_at = time.time()
        self.set_status("stopping")
        self.pause_banner.pack_forget()
        self.stop_btn.set_enabled(False, "Stopping — the bot finishes its current step first")
        self.add("--- stop requested ---", "gui")

    def open_unknown(self):
        UNKNOWN_DIR.mkdir(exist_ok=True)
        if sys.platform == "win32":
            os.startfile(UNKNOWN_DIR)
        else:
            subprocess.Popen(["xdg-open", str(UNKNOWN_DIR)], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)

    def open_settings(self):
        from .settings_window import SettingsWindow
        if self.settings_win and self.settings_win.top.winfo_exists():
            self.settings_win.top.lift()
            return
        self.settings_win = SettingsWindow(self)

    def on_close(self):
        if self.proc and self.proc.poll() is None:
            self.stop("app closed")
            deadline = time.time() + STOP_GRACE
            while self.proc.poll() is None and time.time() < deadline:
                time.sleep(0.2)
            if self.proc.poll() is None:
                self.proc.kill()
                self.finish_session("killed", f"app closed (the bot didn't stop within {STOP_GRACE} s and was ended)")
        self.root.destroy()

    # ------------------------------------------------------------------ display
    def pump(self):
        try:
            while True:
                self.calls.get_nowait()()
        except queue.Empty:
            pass
        try:
            while True:
                proc, line = self.lines.get_nowait()
                if proc is not self.proc:
                    continue  # an earlier bot's leftovers (its own log file has them)
                if line is None:
                    self.finished()
                else:
                    self.show(line)
        except queue.Empty:
            pass
        if (self.stop_asked_at and self.proc and self.proc.poll() is None
                and time.time() - self.stop_asked_at > STOP_GRACE):
            self.add(f"--- no clean stop after {STOP_GRACE}s: killing the bot ---", "stop")
            self.proc.kill()
            self.finish_session("killed", f"stop requested (the bot didn't stop within {STOP_GRACE} s and was ended)")
            self.stop_asked_at = None
        self.root.after(100, self.pump)

    def finish_session(self, code, reason):
        """The bot was killed, so it couldn't write its session footer: write it here."""
        if self.session_path:
            sessions.finish(self.session_path, self.session_start, int(self.runs.get() or 0),
                            self.ore_total, code, reason)

    def show(self, line):
        """One line of the bot's output: update the cards, the activity and the Log tab."""
        m = sessions.START.search(line)
        if m:  # this session's log file, from its header
            f = re.search(r" · file (\S+) ===", line)
            self.session_path = LOG_DIR / f.group(1) if f else None
            self.session_start = sessions.datetime.strptime(m.group(1), sessions.STAMP)
            self.logview.set_live_path(self.session_path)
        if sessions.END.search(line):
            self.footer_seen = True
        m = re.search(r"screen: (\S+)", line)
        if m:
            self.screen.set(wording.screen_name(m.group(1)))
        m = re.search(r"=== run (\d+) finished — Tatsumiya Ore final total: (\d+)", line)
        if m:
            self.runs.set(m.group(1))
            self.ore_total += int(m.group(2))
            self.ore.set(f"{self.ore_total:,}")
            self.draw_alltime()
            ui.pop(self.value_labels["RUNS"])
            ui.pop(self.value_labels["ORE EARNED"])
        m = re.search(r"runs completed: (\d+), Tatsumiya Ore earned: (\d+)", line)
        if m:  # the bot's own totals at the end: the cards agree with them
            self.runs.set(m.group(1))
            self.ore_total = int(m.group(2))
            self.ore.set(f"{self.ore_total:,}")
        if "STOPPED:" in line:
            self.set_reason(line.split("STOPPED:", 1)[1].strip())
        # paused: another window covers the game, or the game window went out of sight
        if "PAUSED:" in line:
            limit = self.setting("covered_timeout", 120)
            self.set_paused("Paused — another window is covering the game",
                            "Bring the game to the front, or move that window aside. R.A.M.I. carries on "
                            f"by itself (if it stays covered for {limit} s, it stops).")
        elif line.endswith("— waiting for it"):
            limit = self.setting("window_lost_timeout", 60)
            self.set_paused("Waiting for the game window… (・_・;)",
                            "The game window can't be seen: minimised, closed or on another desktop? Restore "
                            f"it and R.A.M.I. carries on (it stops after {limit} s).")
        elif self.status == "paused" and re.search(r"  (resumed|screen: |click |\[dry-run\])", line):
            self.clear_paused()  # working again
        self.add(line)

    def finished(self):
        code = self.proc.returncode if self.proc else None
        if code or not self.footer_seen:  # a normal end is already in the bot's own last line
            self.add(f"--- bot exited (code {code}) ---", "stop" if code else None)
            if code and not self.stopped_by_problem:
                self.set_reason(f"error: the bot ended with code {code}")
        self.pause_banner.pack_forget()
        self.set_status("problem" if self.stopped_by_problem else "stopped")
        self.lock_options(False)
        self.screen.set("–")
        self.start_btn.set_enabled(True)
        self.stop_btn.set_enabled(False, "Not running")
        self.stop_asked_at = None
        self.alltime_base = None
        self.draw_alltime()

    def add(self, line, tag=None):
        """A line for the Log tab (the bot's, or the window's own "--- … ---" notes).
        tag "stop" marks a note as an error (it counts for the Log tab's badge)."""
        entry = self.logview.append(line, "error" if tag == "stop" else None)
        text = wording.activity(entry)
        if text:
            self.activity.append((entry.time, entry.kind, text))
            del self.activity[:-ACTIVITY_ROWS]
            self.draw_activity()

    # ------------------------------------------------------------------ tabs and activity
    def show_tab(self, name):
        for n, page in self.pages.items():
            if n == name:
                page.pack(fill="both", expand=True)
            else:
                page.pack_forget()
            self.tab_btns[n].set_kind("selected" if n == name else "ghost")
        self.tab = name
        if name == "Log":
            self.alerts, self.alert_error = 0, False
            self.alert_badge.pack_forget()

    def log_alert(self, entry):
        """A warning or error arrived: count it on the Log tab while another tab is shown."""
        if getattr(self, "tab", "Dive") == "Log":
            return
        self.alerts += 1
        self.alert_error = getattr(self, "alert_error", False) or entry.kind == "error"
        colour = T.CORAL if self.alert_error else T.PEACH
        self.alert_badge.set(f"{'■' if self.alert_error else '▲'} {self.alerts}", colour, T.ON_SEMANTIC)
        self.alert_badge.pack(side="left", padx=(T.px(6), 0))

    def draw_activity(self):
        from .logview import ICON_COLOURS, COLOURS
        items = list(reversed(self.activity))  # newest first
        for i, (tm, ic, tx) in enumerate(self.activity_rows):
            if i < len(items):
                time_, kind, text = items[i]
                fade = T.TEXT if i == 0 else T.MUTED
                tm.config(text=time_)
                ic.config(text=wording.KINDS[kind][0] or "·", fg=ICON_COLOURS.get(kind, T.FAINT))
                tx.config(text=text, fg=COLOURS.get(kind, fade) if i == 0 and kind != "action" else fade)
            elif i == 0:
                tm.config(text="")
                ic.config(text="")
                tx.config(text="No adventures yet… (｡•́︿•̀｡)  Press Start to begin a dive.", fg=T.MUTED)
            else:
                tm.config(text="")
                ic.config(text="")
                tx.config(text="")

    def draw_alltime(self):
        """The Ore card's caption: this session, and all sessions still kept in logs/."""
        if self.alltime_base is None:
            running = self.proc and self.proc.poll() is None
            # while running, this session's file has no footer yet: its Ore is added live
            self.alltime_base = sessions.all_time_ore()
            if not running:
                self.alltime_running = False
        total = self.alltime_base + (self.ore_total if getattr(self, "alltime_running", False) else 0)
        self.captions["ORE EARNED"].config(text=f"this session · all-time {total:,}")

def main():
    from .paths import ensure_config, migrate_config
    if updater.finish_legacy():
        return  # started as the old MLGG.exe after the bridge update: RAMI.exe takes over
    migrated = migrate_config()
    ensure_config()
    if sys.platform == "win32":
        try:  # sharp text on high-DPI screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
    T.load_font_files()  # the bundled fonts, for this process only: before tk.Tk()
    root = tk.Tk(className="RAMI")
    T.init(root)
    app = App(root)
    if migrated:
        app.add(f"--- {migrated} ---", "gui")
    root.mainloop()


if __name__ == "__main__":
    main()
