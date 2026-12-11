"""A small window to run the bot and watch its log:  .venv/bin/python -m mlgg.gui

The bot runs as its own process (python -m mlgg), exactly as from a terminal; this window
only shows its output. Stop asks it to finish cleanly (same as stop.sh) and only kills it
if it hasn't stopped after STOP_GRACE seconds.
"""
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

ROOT = Path(__file__).resolve().parent.parent
STOP_FILE = ROOT / "STOP"
UNKNOWN_DIR = ROOT / "unknown"
STOP_GRACE = 15        # seconds to wait for a clean stop before killing the bot
MAX_LINES = 5000       # older log lines are dropped from the window (logs/bot.log keeps all)


class App:
    def __init__(self, root):
        self.root = root
        self.proc = None
        self.lines = queue.Queue()
        self.stop_asked_at = None
        self.ore_total = 0

        root.title("MLGG Maze Dive bot")
        root.geometry("760x460")
        root.minsize(520, 300)
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        top = ttk.Frame(root, padding=(8, 8, 8, 4))
        top.pack(fill="x")
        self.start_btn = ttk.Button(top, text="▶ Start", command=self.start)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(top, text="■ Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=(6, 0))
        self.dry = tk.BooleanVar(value=False)
        ttk.Checkbutton(top, text="Dry run (never clicks)", variable=self.dry).pack(side="left", padx=12)
        ttk.Button(top, text="Screenshots folder", command=self.open_unknown).pack(side="right")

        info = ttk.Frame(root, padding=(8, 0, 8, 4))
        info.pack(fill="x")
        self.state = tk.StringVar(value="Stopped")
        self.screen = tk.StringVar(value="–")
        self.runs = tk.StringVar(value="0")
        self.ore = tk.StringVar(value="0")
        for label, var, width in (("Status", self.state, 10), ("Screen", self.screen, 14),
                                  ("Runs", self.runs, 4), ("Ore earned", self.ore, 7)):
            ttk.Label(info, text=label + ":").pack(side="left")
            ttk.Label(info, textvariable=var, width=width, font=("TkDefaultFont", 10, "bold")).pack(
                side="left", padx=(3, 12))

        self.reason = tk.StringVar(value="")
        ttk.Label(root, textvariable=self.reason, foreground="#b00020", padding=(8, 0, 8, 4),
                  wraplength=740).pack(fill="x")

        self.log = ScrolledText(root, height=18, wrap="word", font=("monospace", 9), state="disabled")
        self.log.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.log.tag_config("screen", foreground="#1a5fb4")
        self.log.tag_config("stop", foreground="#b00020", font=("monospace", 9, "bold"))
        self.log.tag_config("run", foreground="#26a269", font=("monospace", 9, "bold"))
        self.log.tag_config("gui", foreground="#777777")

        self.root.after(100, self.pump)

    # ------------------------------------------------------------------ bot process
    def start(self):
        if self.proc and self.proc.poll() is None:
            return
        STOP_FILE.unlink(missing_ok=True)
        cmd = [sys.executable, "-u", "-m", "mlgg"] + (["--dry-run"] if self.dry.get() else [])
        self.proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, bufsize=1)
        threading.Thread(target=self.read_output, args=(self.proc,), daemon=True).start()
        self.stop_asked_at = None
        self.ore_total = 0
        self.runs.set("0"); self.ore.set("0"); self.screen.set("–"); self.reason.set("")
        self.state.set("Dry run" if self.dry.get() else "Running")
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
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
        self.state.set("Stopping…")
        self.stop_btn.config(state="disabled")
        self.add("--- stop requested ---", "gui")

    def open_unknown(self):
        UNKNOWN_DIR.mkdir(exist_ok=True)
        subprocess.Popen(["xdg-open", str(UNKNOWN_DIR)], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)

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
            tag = "stop"
            if "STOPPED:" in line:
                self.reason.set(line.split("STOPPED:", 1)[1].strip())
        self.add(line, tag)

    def finished(self):
        code = self.proc.returncode if self.proc else None
        self.add(f"--- bot exited (code {code}) ---", "gui")
        self.state.set("Stopped")
        self.screen.set("–")
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.stop_asked_at = None

    def add(self, line, tag=None):
        at_bottom = self.log.yview()[1] > 0.999
        self.log.config(state="normal")
        self.log.insert("end", line + "\n", tag or ())
        excess = int(self.log.index("end-1c").split(".")[0]) - MAX_LINES
        if excess > 0:
            self.log.delete("1.0", f"{excess + 1}.0")
        self.log.config(state="disabled")
        if at_bottom:
            self.log.see("end")


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
