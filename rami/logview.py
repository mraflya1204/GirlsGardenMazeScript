"""The Log tab: the current session's log, live, or a past session's file.

  toolbar   session picker · filter chips (All · Actions · Screens · Warnings) · search
  banner    "Viewing past session · … · Back to live" while a past session is shown
  log       time column, an icon per kind of line, colours; coordinates muted and smaller;
            "--- … ---" notes and session start/end as soft dividers
  ↓ pill    "Jump to latest" while you have scrolled up (auto-scroll pauses meanwhile)
  footer    Copy · Open log file · Save as… · Clear view, and how many lines are shown

The files are never changed here: Clear view only clears the window.
"""
import os
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, ttk

from . import sessions
from . import theme as T
from . import ui
from .wording import DRY_MARK, FILTERS, Entry

MAX_LINES = 5000  # lines kept in the window (the file keeps everything)
ALERT_KINDS = ("warning", "error")
COLOURS = {"action": T.TEXT, "run": T.MINT, "screen": T.SKY, "warning": T.PEACH, "error": T.CORAL,
           "stopped": T.LAVENDER, "resumed": T.MINT, "info": T.MUTED, "divider": T.PINK_SOFT,
           "note": T.LAVENDER}
ICON_COLOURS = {**COLOURS, "action": T.PINK, "info": T.FAINT}


def open_path(path):
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def session_label(info, running=False):
    """'Sat 13 Dec 18:45 · 0:30:12 · 3 runs · 1,200 Ore 🧪' for the picker."""
    when = f"{info['start']:%a %d %b %H:%M}" if info["start"] else info["name"]
    dry = f"  {DRY_MARK}" if info["dry"] else ""
    if info["complete"]:
        runs = info["runs"]
        return f"{when} · {info['duration']} · {runs} run{'' if runs == 1 else 's'} · {info['ore']:,} Ore{dry}"
    return f"{when} · {'running now' if running else '⚠ ended unexpectedly'}{dry}"


class LogView(tk.Frame):
    def __init__(self, parent, on_alert=None, outer=T.BG):
        super().__init__(parent, bg=outer)
        self.on_alert = on_alert
        self.live = []                 # this session's entries (the window's memory)
        self.past = None               # entries of a past session being viewed, else None
        self.past_info = None
        self.live_path = None          # this session's file, once the bot has named it
        self.running = False
        self.group = None              # filter: None = All
        self.query = ""
        self.autoscroll = True
        self.unseen = 0
        p = T.px

        # Toolbar
        bar = tk.Frame(self, bg=outer)
        bar.pack(fill="x", pady=(0, p(6)))
        self.picker = ui.PillButton(bar, "Current session  ▾", self.open_picker, kind="quiet", outer=outer,
                                    font="hint", padx=14, pady=5,
                                    tooltip="Show this session or a past one (read-only)")
        self.picker.pack(side="left")
        self.chips = {}
        for name in FILTERS:
            c = ui.PillButton(bar, name, lambda n=name: self.set_filter(n), kind="ghost", outer=outer,
                              font="hint", padx=12, pady=5)
            c.pack(side="left", padx=(p(6) if name == "All" else p(4), 0))
            self.chips[name] = c
        self.chips["All"].set_kind("selected")
        self.search = ui.Field(bar, "Search…  (Ctrl+F)", width=20, outer=outer,
                               on_change=self.set_query, font="hint")
        self.search.pack(side="right")

        # Banner while a past session is shown
        self.banner = tk.Frame(self, bg=outer)
        self.banner_lbl = tk.Label(self.banner, font=T.font("hint"), bg=outer, fg=T.LAVENDER, anchor="w")
        self.banner_lbl.pack(side="left")
        ui.PillButton(self.banner, "Back to live", self.back_to_live, kind="quiet", outer=outer,
                      font="hint", padx=12, pady=3).pack(side="left", padx=(p(10), 0))

        # Footer
        foot = tk.Frame(self, bg=outer)
        foot.pack(side="bottom", fill="x", pady=(p(4), 0))
        self.links = {}
        for name, action, tip in (("Copy", self.copy, "Copy the selected text, or every line shown"),
                                  ("Open log file", self.open_file, "Open this session's file"),
                                  ("Save as…", self.save_as, "Save a copy of this session's file"),
                                  ("Clear view", self.clear_view, "Empty this view (the log file keeps everything)")):
            lbl = tk.Label(foot, text=name, font=T.font("hint"), bg=outer, fg=T.MUTED, cursor="hand2",
                           padx=p(6))
            lbl.pack(side="left")
            lbl.bind("<Button-1>", lambda _, a=action: a())
            lbl.bind("<Enter>", lambda _, l=lbl: l.config(fg=T.PINK_SOFT))
            lbl.bind("<Leave>", lambda _, l=lbl: l.config(fg=T.MUTED))
            ui.Tooltip(lbl, tip)
            self.links[name] = lbl
        self.count_lbl = tk.Label(foot, font=T.font("hint"), bg=outer, fg=T.FAINT)
        self.count_lbl.pack(side="right")
        # The log
        self.card = ui.Card(self, fill=T.SURFACE_LO, pad=4, outer=outer)
        self.card.pack(fill="both", expand=True)
        body = self.card.body
        scroll = ttk.Scrollbar(body, style="Rami.Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        f_log = T.font("log")
        self.col = f_log.measure("00:00:00") + p(14)
        icon_w = f_log.measure("●") + p(8)
        self.text = tk.Text(body, wrap="word", font=f_log, bg=T.SURFACE_LO, fg=T.TEXT,
                            insertbackground=T.TEXT, selectbackground=T.SELECT, selectforeground=T.TEXT,
                            relief="flat", borderwidth=0, highlightthickness=0, padx=p(10), pady=p(8),
                            spacing1=p(3), tabs=(self.col, self.col + icon_w), cursor="xterm")
        self.text.pack(side="left", fill="both", expand=True)
        self.text.bind("<Key>", self._read_only)  # selectable and copyable, not editable
        scroll.config(command=self._scrollbar)
        self.text.config(yscrollcommand=scroll.set)
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>", "<KeyRelease-Prior>", "<KeyRelease-Next>",
                    "<KeyRelease-Up>", "<KeyRelease-Down>", "<KeyRelease-End>", "<KeyRelease-Home>"):
            self.text.bind(seq, lambda _: self.after_idle(self._user_scrolled), add="+")
        scroll.bind("<ButtonRelease-1>", lambda _: self.after_idle(self._user_scrolled), add="+")
        t = self.text
        t.tag_config("line", lmargin2=self.col + icon_w)
        t.tag_config("time", foreground=T.FAINT)
        for kind, colour in COLOURS.items():
            t.tag_config("k_" + kind, foreground=colour)
            t.tag_config("i_" + kind, foreground=ICON_COLOURS[kind])
        t.tag_config("muted", foreground=T.FAINT, font=T.font("hint"))
        t.tag_config("center", justify="center", spacing1=p(10), spacing3=p(6))
        t.tag_config("match", background=T.mix(T.PEACH, T.SURFACE_LO, 0.35), foreground=T.TEXT)
        t.tag_config("empty", foreground=T.MUTED, justify="center", spacing1=p(40))
        t.tag_raise("sel")

        # "Jump to latest" pill, floating over the log's lower right corner
        self.jump = ui.PillButton(body, "↓  Jump to latest", self.jump_to_latest, kind="primary",
                                  outer=T.SURFACE_LO, font="hint", padx=14, pady=5)

        self.render()

    # ------------------------------------------------------------ live session
    def new_session(self):
        """Start pressed: an empty view for the new session."""
        self.live, self.live_path, self.running = [], None, True
        if self.past is not None:
            self.back_to_live(render=False)
        self.autoscroll, self.unseen = True, 0
        self.render()

    def set_live_path(self, path):
        self.live_path = path

    def append(self, raw, kind=None):
        e = Entry(raw, kind)
        self.live.append(e)
        if len(self.live) > MAX_LINES:
            del self.live[:len(self.live) - MAX_LINES + 500]
            if self.past is None:
                self.render()
            return e
        if self.on_alert and e.kind in ALERT_KINDS:
            self.on_alert(e)
        if self.past is None and self._visible(e):
            if len(self.shown) == 0:
                self.text.delete("1.0", "end")  # the "no adventures yet" text
            self.shown.append(e)
            self._insert(e)
            self._after_insert()
        return e

    # ------------------------------------------------------------ drawing
    def entries(self):
        return self.past if self.past is not None else self.live

    def _visible(self, e):
        if self.group and e.group != self.group:
            return False
        return not self.query or self.query in e.raw.lower() or self.query in e.text.lower()

    def render(self):
        t = self.text
        t.delete("1.0", "end")
        self.shown = [e for e in self.entries() if self._visible(e)]
        if not self.shown:
            if self.query or self.group:
                msg = "Nothing matches — try another filter or search (・_・;)"
            else:
                msg = "No adventures yet… (｡•́︿•̀｡)\nPress Start to begin a dive."
            t.insert("end", msg, "empty")
        for e in self.shown:
            self._insert(e)
        self._highlight()
        self._count()
        if self.autoscroll:
            t.see("end")

    def _insert(self, e):
        t = self.text
        if e.kind == "divider":
            t.insert("end", e.text, ("center", "k_divider"))
            if e.muted:
                t.insert("end", "\n" + e.muted, ("center", "muted"))
            t.insert("end", "\n", "center")
            return
        if e.kind == "note":
            t.insert("end", "·  " + e.text + "  ·\n", ("center", "k_note", "muted"))
            return
        t.insert("end", e.time, ("line", "time"))
        t.insert("end", "\t" + e.icon, ("line", "i_" + e.kind))
        t.insert("end", "\t" + e.text, ("line", "k_" + e.kind))
        if e.muted:
            t.insert("end", "  " + e.muted, ("line", "muted"))
        t.insert("end", "\n", "line")

    def _after_insert(self):
        if self.query:
            self._highlight()
        self._count()
        if self.autoscroll:
            self.text.see("end")
        else:
            self.unseen += 1
            self._show_jump()

    def _highlight(self):
        t = self.text
        t.tag_remove("match", "1.0", "end")
        if not self.query:
            return
        start = "1.0"
        while True:
            pos = t.search(self.query, start, "end", nocase=True)
            if not pos:
                break
            end = f"{pos}+{len(self.query)}c"
            t.tag_add("match", pos, end)
            start = end

    def _count(self):
        total, shown = len(self.entries()), len(self.shown)
        self.count_lbl.config(text=f"{shown:,} line{'' if shown == 1 else 's'}" if shown == total
                              else f"{shown:,} of {total:,} lines")

    # ------------------------------------------------------------ scrolling
    def _read_only(self, event):
        if event.state & 0x4 and event.keysym.lower() in ("c", "a"):
            if event.keysym.lower() == "a":
                self.text.tag_add("sel", "1.0", "end")
                return "break"
            return None
        if event.keysym in ("Prior", "Next", "Up", "Down", "Home", "End", "Left", "Right"):
            return None
        return "break"

    def _scrollbar(self, *args):
        self.text.yview(*args)

    def _user_scrolled(self):
        at_bottom = self.text.yview()[1] >= 0.999
        self.autoscroll = at_bottom
        if at_bottom:
            self.unseen = 0
            self.jump.place_forget()
        else:
            self._show_jump()

    def _show_jump(self):
        self.jump.set_text(f"↓  {self.unseen} new · Jump to latest" if self.unseen else "↓  Jump to latest")
        self.jump.place(relx=1.0, rely=1.0, x=-T.px(28), y=-T.px(12), anchor="se")
        self.jump.lift()

    def jump_to_latest(self):
        self.autoscroll, self.unseen = True, 0
        self.text.see("end")
        self.jump.place_forget()

    # ------------------------------------------------------------ filters and search
    def set_filter(self, name):
        self.group = FILTERS[name]
        for n, c in self.chips.items():
            c.set_kind("selected" if n == name else "ghost")
        self.render()

    def set_query(self, text):
        self.query = text.strip().lower()
        self.render()

    def focus_search(self):
        self.search.focus()

    # ------------------------------------------------------------ sessions
    def open_picker(self):
        m = tk.Menu(self, tearoff=0, bg=T.SURFACE_HI, fg=T.TEXT, activebackground=T.SELECT,
                    activeforeground=T.TEXT, font=T.font("hint"), bd=1, relief="flat")
        m.add_command(label=("●  " if self.past is None else "    ") + "Current session",
                      command=self.back_to_live)
        past = [i for i in map(sessions.read_info, sessions.session_files()) if i["path"] != self.live_path]
        if past:
            m.add_separator()
            for info in past:
                mark = "●  " if self.past_info and self.past_info.get("path") == info["path"] else "    "
                m.add_command(label=mark + session_label(info), command=lambda i=info: self.show_past(i))
        legacy = sessions.legacy_log()
        if legacy:
            m.add_separator()
            m.add_command(label="    Legacy log (before R.A.M.I.)",
                          command=lambda: self.show_past({"path": legacy, "legacy": True}))
        x, y = self.picker.winfo_rootx(), self.picker.winfo_rooty() + self.picker.winfo_height()
        try:
            m.tk_popup(x, y)
        finally:
            m.grab_release()

    def show_past(self, info):
        path = info["path"]
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError as err:
            self.flash(f"Couldn't open that log: {err}")
            return
        cut = len(lines) > MAX_LINES
        self.past = [Entry(l) for l in lines[-MAX_LINES:] if l.strip()]
        self.past_info = info
        label = "Legacy log (before R.A.M.I.)" if info.get("legacy") else session_label(info)
        self.banner_lbl.config(text=f"Viewing past session · {label}"
                                    + (f" · the last {MAX_LINES:,} lines" if cut else ""))
        self.banner.pack(fill="x", pady=(0, T.px(6)), before=self.card)
        self.picker.set_text("Past session  ▾")
        self.links["Clear view"].config(fg=T.DISABLED, cursor="arrow")
        self.autoscroll = True
        self.jump.place_forget()
        self.render()

    def back_to_live(self, render=True):
        self.past = self.past_info = None
        self.banner.pack_forget()
        self.picker.set_text("Current session  ▾")
        self.links["Clear view"].config(fg=T.MUTED, cursor="hand2")
        self.autoscroll = True
        if render:
            self.render()

    def viewed_path(self):
        return self.past_info["path"] if self.past_info else self.live_path

    # ------------------------------------------------------------ footer actions
    def flash(self, text):
        """A short confirmation in the footer, then the line count again."""
        self.count_lbl.config(text=text, fg=T.MINT)
        self.after(2500, lambda: (self.count_lbl.config(fg=T.FAINT), self._count()))

    def copy(self):
        try:
            text = self.text.get("sel.first", "sel.last")
            what = "selection"
        except tk.TclError:
            text = "\n".join(e.raw for e in self.shown)
            what = f"{len(self.shown):,} lines"
        if not text:
            self.flash("Nothing to copy yet")
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.flash(f"Copied {what} ✓")

    def open_file(self):
        path = self.viewed_path()
        if not path or not path.exists():
            self.flash("No log file yet — it's made when the bot starts")
            return
        open_path(path)

    def save_as(self):
        path = self.viewed_path()
        if not path or not path.exists():
            self.flash("No log file yet — it's made when the bot starts")
            return
        dest = filedialog.asksaveasfilename(parent=self, title="Save a copy of this log",
                                            initialfile=path.name, defaultextension=".log",
                                            filetypes=[("Log files", "*.log"), ("All files", "*")])
        if dest:
            try:
                shutil.copyfile(path, dest)
                self.flash("Saved a copy ✓")
            except OSError as err:
                self.flash(f"Couldn't save: {err}")

    def clear_view(self):
        if self.past is not None:
            return
        self.live = []
        self.unseen = 0
        self.render()
        self.flash("View cleared — the log file still has everything")
