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
from tkinter import font as tkfont
from tkinter import ttk

from . import updater
from .paths import APP_DIR as ROOT, ASSET_DIR, CONFIG_DIR, FROZEN, STOP_FILE, UNKNOWN_DIR  # noqa: E402
from .version import VERSION
STOP_GRACE = 15        # seconds to wait for a clean stop before killing the bot
MAX_LINES = 5000       # older log lines are dropped from the window (logs/bot.log keeps all)


# Midnight blue palette
BG = "#0a1120"
SURFACE = "#101b30"
SURFACE_HI = "#16243f"
BORDER = "#1e2c4a"
TEXT = "#e4eaf6"
MUTED = "#7d8bab"
FAINT = "#4a5878"
ACCENT = "#4f8cff"
ACCENT_HI = "#6c9fff"
GREEN = "#3ecf8e"
RED = "#ff5c7a"
AMBER = "#f5b84a"


def pick_font(root, *families):
    available = set(tkfont.families(root))
    return next((f for f in families if f in available), "TkDefaultFont")


class FlatButton(tk.Label):
    """A flat, colour-filled (or outlined) button with hover and disabled states."""

    def __init__(self, parent, text, command, fill, fg, hover, outline=None, font=None):
        super().__init__(parent, text=text, bg=fill, fg=fg, font=font, padx=18, pady=7,
                         cursor="hand2", highlightthickness=1,
                         highlightbackground=outline or fill, highlightcolor=outline or fill)
        self.command, self.fill, self.fg, self.hover = command, fill, fg, hover
        self.outline = outline or fill
        self.enabled = True
        self.bind("<Enter>", lambda _: self.enabled and self.config(bg=self.hover))
        self.bind("<Leave>", lambda _: self.config(bg=self.fill if self.enabled else self.dim_fill()))
        self.bind("<Button-1>", lambda _: self.enabled and self.command())

    def dim_fill(self):
        return BG if self.fill == BG else SURFACE_HI

    def set_enabled(self, on):
        self.enabled = on
        self.config(fg=self.fg if on else FAINT, cursor="hand2" if on else "arrow",
                    bg=self.fill if on else self.dim_fill(),
                    highlightbackground=self.outline if on else BORDER,
                    highlightcolor=self.outline if on else BORDER)


class App:
    def __init__(self, root):
        self.root = root
        self.proc = None
        self.lines = queue.Queue()
        self.calls = queue.Queue()  # work from other threads, run on the window's thread
        self.stop_asked_at = None
        self.ore_total = 0
        self.release = None  # a newer release, once found
        self.updating = False

        sans = pick_font(root, "Noto Sans", "Cantarell", "DejaVu Sans", "Segoe UI")
        mono = pick_font(root, "Noto Sans Mono", "DejaVu Sans Mono", "Cascadia Mono", "Consolas")
        f_title = (sans, 15, "bold")
        f_small = (sans, 8, "bold")
        f_body = (sans, 10)
        f_value = (sans, 16, "bold")
        f_btn = (sans, 10, "bold")

        root.title("R.A.M.I. · Maze Dive")
        root.geometry("780x520")
        root.minsize(560, 360)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Header: title + status pill
        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", padx=20, pady=(18, 12))
        try:  # window / taskbar icon (also used by the Settings window) and the header logo
            self.icon = tk.PhotoImage(file=str(ASSET_DIR / "logo.png"))
            root.iconphoto(True, self.icon)
            self.logo = tk.PhotoImage(file=str(ASSET_DIR / "logo_small.png"))
            tk.Label(header, image=self.logo, bg=BG).pack(side="left", padx=(0, 8))
        except tk.TclError:
            pass
        tk.Label(header, text="R.A.M.I.", font=f_title, bg=BG, fg=TEXT).pack(side="left")
        tk.Label(header, text="  Routine Automation & Maze Intelligence", font=f_body, bg=BG, fg=MUTED).pack(
            side="left", pady=(4, 0))
        tk.Label(header, text="  " + VERSION, font=f_small, bg=BG, fg=FAINT).pack(side="left", pady=(6, 0))
        self.pill = tk.Label(header, text="●  Stopped", font=f_btn, bg=SURFACE_HI, fg=MUTED,
                             padx=12, pady=4)
        self.pill.pack(side="right")
        # "Update to vX" appears here once a newer release is found (Windows exe only)
        self.update_lbl = tk.Label(header, font=f_btn, bg=BG, fg=AMBER, cursor="hand2", padx=12)
        self.update_lbl.bind("<Button-1>", lambda _: self.update_clicked())

        # Stat cards
        cards = tk.Frame(root, bg=BG)
        cards.pack(fill="x", padx=20)
        self.screen, self.runs, self.ore = tk.StringVar(value="–"), tk.StringVar(value="0"), tk.StringVar(value="0")
        for i, (label, var) in enumerate((("SCREEN", self.screen), ("RUNS", self.runs),
                                          ("ORE EARNED", self.ore))):
            card = tk.Frame(cards, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            cards.columnconfigure(i, weight=2 if i == 0 else 1, uniform="cards")
            tk.Label(card, text=label, font=f_small, bg=SURFACE, fg=MUTED).pack(anchor="w", padx=14, pady=(10, 0))
            tk.Label(card, textvariable=var, font=f_value, bg=SURFACE, fg=TEXT).pack(anchor="w", padx=14, pady=(0, 10))

        # Stop reason (shown only when the bot stopped for a reason)
        self.reason = tk.StringVar(value="")
        self.reason_lbl = tk.Label(root, textvariable=self.reason, font=f_body, bg=BG, fg=RED,
                                   anchor="w", justify="left", wraplength=740)

        # Controls (packed before the log so they always keep their space)
        bar = tk.Frame(root, bg=BG)
        bar.pack(side="bottom", fill="x", padx=20, pady=14)
        self.start_btn = FlatButton(bar, "▶  Start", self.start, ACCENT, "#ffffff", ACCENT_HI, font=f_btn)
        self.start_btn.pack(side="left")
        self.stop_btn = FlatButton(bar, "■  Stop", self.stop, BG, RED, SURFACE_HI, outline=RED, font=f_btn)
        self.stop_btn.pack(side="left", padx=(10, 0))
        self.stop_btn.set_enabled(False)
        self.dry = tk.BooleanVar(value=False)
        self.dry_lbl = tk.Label(bar, font=f_body, bg=BG, fg=MUTED, cursor="hand2", padx=14)
        self.dry_lbl.pack(side="left", padx=(8, 0))
        self.dry_lbl.bind("<Button-1>", lambda _: self.toggle_dry())
        self.dry.trace_add("write", lambda *_: self.draw_dry())
        self.draw_dry()
        # Control: how the bot presses. Saved in settings.yaml; used from the next Start.
        self.mode_lbl = tk.Label(bar, font=f_body, bg=BG, fg=MUTED, cursor="hand2", padx=6)
        self.mode_lbl.pack(side="left")
        self.mode_lbl.bind("<Button-1>", lambda _: self.toggle_mode())
        self.mode = "cursor" if str(self.setting("input_mode", "automatic")).lower() == "cursor" else "automatic"
        self.draw_mode()
        for text, action in (("Screenshots ↗", self.open_unknown), ("Settings", self.open_settings)):
            link = tk.Label(bar, text=text, font=f_body, bg=BG, fg=MUTED, cursor="hand2", padx=6)
            link.pack(side="right")
            link.bind("<Button-1>", lambda _, a=action: a())
            link.bind("<Enter>", lambda _, l=link: l.config(fg=TEXT))
            link.bind("<Leave>", lambda _, l=link: l.config(fg=MUTED))
        self.settings_win = None

        # Log panel
        self.log_frame = tk.Frame(root, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER)
        self.log_frame.pack(fill="both", expand=True, padx=20, pady=(12, 0))
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Dark.Vertical.TScrollbar", background=SURFACE_HI, troughcolor=SURFACE,
                        bordercolor=SURFACE, arrowcolor=MUTED, lightcolor=SURFACE_HI, darkcolor=SURFACE_HI,
                        gripcount=0, arrowsize=10)
        style.map("Dark.Vertical.TScrollbar", background=[("active", BORDER)])
        scroll = ttk.Scrollbar(self.log_frame, style="Dark.Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        self.log = tk.Text(self.log_frame, wrap="word", font=(mono, 9), bg=SURFACE, fg=TEXT,
                           insertbackground=TEXT, selectbackground=ACCENT, relief="flat",
                           borderwidth=0, highlightthickness=0, padx=14, pady=10, state="disabled",
                           yscrollcommand=scroll.set, spacing1=2)
        self.log.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.log.yview)
        self.log.tag_config("time", foreground=FAINT)
        self.log.tag_config("screen", foreground=ACCENT_HI)
        self.log.tag_config("stop", foreground=RED)
        self.log.tag_config("run", foreground=GREEN)
        self.log.tag_config("gui", foreground=MUTED)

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
        names = [key, key.upper()] if len(key) == 1 and key.isalpha() else [key]
        self.stop_binds = [f"<KeyPress-{n}>" for n in names]
        for seq in self.stop_binds:
            self.root.bind(seq, lambda _: self.stop())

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
        self.start_btn.set_enabled(False)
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

    def toggle_dry(self):
        if not (self.proc and self.proc.poll() is None):
            self.dry.set(not self.dry.get())

    def draw_dry(self):
        on = self.dry.get()
        self.dry_lbl.config(text=("◉" if on else "○") + "  Dry run", fg=AMBER if on else MUTED)

    def toggle_mode(self):
        if self.proc and self.proc.poll() is None:
            return  # applies at Start: don't change it under a running bot
        from .settings_window import write_setting
        self.mode = "cursor" if self.mode == "automatic" else "automatic"
        write_setting("input_mode", self.mode,
                      "cursor: the bot moves your mouse | automatic: touch, your mouse stays free")
        self.draw_mode()

    def draw_mode(self):
        auto = self.mode == "automatic"
        self.mode_lbl.config(text="Control:  " + ("Automatic" if auto else "Cursor") + "  ⇄",
                             fg=ACCENT if auto else MUTED)

    def set_state(self, text, colour):
        self.pill.config(text="●  " + text, fg=colour)

    def set_reason(self, text):
        self.reason.set(text)
        # A stop you asked for isn't an error: grey; anything else: red.
        asked = any(k in text for k in ("stop requested", "key pressed", "Ctrl+C"))
        self.reason_lbl.config(fg=MUTED if asked else RED)
        if text:
            self.reason_lbl.pack(fill="x", padx=20, pady=(10, 0), before=self.log_frame)
        else:
            self.reason_lbl.pack_forget()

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
        self.stop_asked_at = None
        self.ore_total = 0
        self.runs.set("0"); self.ore.set("0"); self.screen.set("–"); self.set_reason("")
        if self.dry.get():
            self.set_state("Dry run", AMBER)
        else:
            self.set_state("Running", GREEN)
        self.start_btn.set_enabled(False)
        self.stop_btn.set_enabled(True)
        self.add(f"--- started{' (dry run)' if self.dry.get() else ''} ---", "gui")

    def read_output(self, proc):
        for line in proc.stdout:
            self.lines.put(line.rstrip("\n"))
        proc.wait()
        self.lines.put(None)  # finished

    def stop(self):
        if not (self.proc and self.proc.poll() is None):
            return
        STOP_FILE.touch()  # the bot checks for this file and stops cleanly
        self.stop_asked_at = time.time()
        self.set_state("Stopping…", AMBER)
        self.stop_btn.set_enabled(False)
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
            self.stop()
            deadline = time.time() + STOP_GRACE
            while self.proc.poll() is None and time.time() < deadline:
                time.sleep(0.2)
            if self.proc.poll() is None:
                self.proc.kill()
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
                line = self.lines.get_nowait()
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
            self.stop_asked_at = None
        self.root.after(100, self.pump)

    def show(self, line):
        tag = None
        m = re.search(r"screen: (\S+)", line)
        if m:
            self.screen.set(m.group(1)); tag = "screen"
        m = re.search(r"=== run (\d+) finished — Tatsumiya Ore final total: (\d+)", line)
        if m:
            self.runs.set(m.group(1))
            self.ore_total += int(m.group(2)); self.ore.set(str(self.ore_total)); tag = "run"
        if "STOPPED:" in line or "Traceback" in line or "Error" in line:
            asked = any(k in line for k in ("stop requested", "key pressed", "Ctrl+C"))
            tag = "gui" if asked else "stop"
            if "STOPPED:" in line:
                self.set_reason(line.split("STOPPED:", 1)[1].strip())
        self.add(line, tag)

    def finished(self):
        code = self.proc.returncode if self.proc else None
        self.add(f"--- bot exited (code {code}) ---", "gui")
        self.set_state("Stopped", MUTED)
        self.screen.set("–")
        self.start_btn.set_enabled(True)
        self.stop_btn.set_enabled(False)
        self.stop_asked_at = None

    def add(self, line, tag=None):
        at_bottom = self.log.yview()[1] > 0.999
        self.log.config(state="normal")
        m = re.match(r"(\d\d:\d\d:\d\d)  (.*)", line)
        if m:  # dim the timestamp, colour the message
            self.log.insert("end", m.group(1) + "  ", "time")
            self.log.insert("end", m.group(2) + "\n", tag or ())
        else:
            self.log.insert("end", line + "\n", tag or ())
        excess = int(self.log.index("end-1c").split(".")[0]) - MAX_LINES
        if excess > 0:
            self.log.delete("1.0", f"{excess + 1}.0")
        self.log.config(state="disabled")
        if at_bottom:
            self.log.see("end")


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
    root = tk.Tk(className="RAMI")
    app = App(root)
    if migrated:
        app.add(f"--- {migrated} ---", "gui")
    root.mainloop()


if __name__ == "__main__":
    main()
