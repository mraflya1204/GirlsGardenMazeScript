"""Settings window (opened from the main window): edit the files in config/ without a text editor.

  Relics      config/relic_priority.yaml   pick order; add your own names
  Shop        config/shop_priority.yaml    menu/tab order, switch menus or tabs off
  Support     config/support.yaml          units to rent: name, owner, rarity, type, attribute
  Floor step  config/settings.yaml         area_step: how far the Start Area is raised
  Exit early  config/settings.yaml         exit_early / exit_after_deaths
  Stop key    config/settings.yaml         stop_key: the key that stops the bot
  Logs        config/settings.yaml         log_keep: how many session logs to keep

Each file keeps its explanatory comments at the top. The bot reads these files when it
starts, so changes apply from the next Start.
"""
import json
import re
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

import yaml

from . import gui as g
from . import theme as T
from . import ui

from . import sessions
from .paths import CONFIG_DIR as CONFIG, LOG_DIR  # noqa: E402
MENUS = {"type_gear": "Type Gear", "artifacts": "Artifacts", "mining": "Mining"}
TABS = ("Physical", "EN", "Agile")
TYPES = ("Physical", "EN", "Agile")
ATTRIBUTES = ("Cute", "Aggressive", "Smart", "Shy")
RARITIES = ("LR", "Any")
# Relic names seen in the game: suggestions while typing a new one (any name can be added)
KNOWN_RELICS = sorted({
    "Absolute Force", "Armor Gear", "Armor Shell", "Battle Sync", "Boost Gear", "Cursed Coil",
    "DMG Cut", "Death Code", "Double Strike", "Elite Boost", "Energy Cell", "Energy Link",
    "Enigma Sphere", "Eraser", "Exorcism", "Explosion", "Fast Code", "Gravion", "Harvest",
    "Hull Shield", "Inferno", "Legion Soul", "Life Force", "Life Shell", "Life-X", "Neo Regen",
    "Nova Recovery", "Omega Gate", "Omega Mineral", "Phase Shift", "Power Force", "Pulse Field",
    "Pulse Gear", "Reflect", "Resonance Core", "Restore", "Silent Device", "Tachyon Drive",
    "Tatsumiya Collector", "Tatsumiya Core", "Vital Core", "Void Armor", "Worm Crush", "X-tome",
    "Zero Flare"})
PAGES = (("Relics", "◆"), ("Shop", "¤"), ("Support", "♥"), ("Floor step", "⇧"), ("Exit early", "⏏"),
         ("Stop key", "■"), ("Logs", "≡"))


# ---------------------------------------------------------------- files
def header(path):
    """The comment lines at the top of a config file (kept when it's rewritten)."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            break
        out.append(line)
    return "\n".join(out) + "\n" if out else ""


def q(text):
    """A YAML scalar: plain when safe, else JSON-quoted (valid YAML)."""
    text = str(text)
    return text if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .'\-]*[A-Za-z0-9.']|[A-Za-z0-9]", text) else json.dumps(text)


def read_relics():
    return list(yaml.safe_load((CONFIG / "relic_priority.yaml").read_text(encoding="utf-8"))["priority"] or [])


def write_relics(names):
    path = CONFIG / "relic_priority.yaml"
    path.write_text(header(path) + "priority:\n" + "".join(f"  - {q(n)}\n" for n in names), encoding="utf-8")


def read_shop():
    order = yaml.safe_load((CONFIG / "shop_priority.yaml").read_text(encoding="utf-8"))["order"] or []
    rows = []
    for step in order:
        menu = step["menu"]
        tabs = list(step.get("tabs") or [])
        rows.append({"menu": menu, "enabled": step.get("enabled", True) is not False,
                     "tabs": tabs + [t for t in TABS if t not in tabs] if menu != "mining" else [],
                     "skip": set(step.get("skip_tabs") or [])})
    for menu in MENUS:  # a menu missing from the file is shown, switched off
        if menu not in [r["menu"] for r in rows]:
            rows.append({"menu": menu, "enabled": False,
                         "tabs": list(TABS) if menu != "mining" else [], "skip": set()})
    return rows


def write_shop(rows):
    path = CONFIG / "shop_priority.yaml"
    out = [header(path) + "order:"]
    for r in rows:
        out.append(f"  - menu: {r['menu']}")
        if r["tabs"]:
            out.append(f"    tabs: [{', '.join(r['tabs'])}]")
            skip = [t for t in r["tabs"] if t in r["skip"]]
            if skip:
                out.append(f"    skip_tabs: [{', '.join(skip)}]")
        if not r["enabled"]:
            out.append("    enabled: false")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def read_borrow():
    return yaml.safe_load((CONFIG / "support.yaml").read_text(encoding="utf-8")).get("borrow", True) is not False


def read_units():
    units = yaml.safe_load((CONFIG / "support.yaml").read_text(encoding="utf-8")).get("units") or []
    return [{"name": u.get("name") or "", "owner": u.get("owner") or "",
             "rarity": (u.get("rarity") or "Any"), "type": u.get("type") or TYPES[0],
             "attribute": u.get("attribute") or ATTRIBUTES[0]} for u in units]


def write_units(units, borrow=True):
    path = CONFIG / "support.yaml"
    out = [header(path) + f"borrow: {'true' if borrow else 'false'}", "units:"]
    for u in units:
        out.append(f"  - name: {q(u['name'])}")
        out.append(f"    owner: {q(u['owner'])}" if u["owner"] else "    owner:")
        out.append("    rarity: LR" if u["rarity"] == "LR" else "    rarity:")
        out.append(f"    type: {u['type']}")
        out.append(f"    attribute: {u['attribute']}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def read_step():
    return int(yaml.safe_load((CONFIG / "settings.yaml").read_text(encoding="utf-8")).get("area_step", 20))


def write_setting(key, value, comment):
    """Set one `key: value` line in settings.yaml, keeping its comment (or add it at the end)."""
    path = CONFIG / "settings.yaml"
    text = path.read_text(encoding="utf-8")
    if re.search(rf"(?m)^{key}:", text):
        text = re.sub(rf"(?m)^{key}:[ \t]*[^ \t#\n]+", f"{key}: {value}", text)
    else:
        text = text.rstrip("\n") + f"\n{key}: {value}".ljust(len(key) + 22) + f"  # {comment}\n"
    path.write_text(text, encoding="utf-8")


def write_step(step):
    write_setting("area_step", step, "raise the Start Area by this much once every Tune-up item is maxed")


def read_exit():
    s = yaml.safe_load((CONFIG / "settings.yaml").read_text(encoding="utf-8"))
    return s.get("exit_early", True) is not False, int(s.get("exit_after_deaths", 1))


def read_stop_key():
    from .keys import normalise
    s = yaml.safe_load((CONFIG / "settings.yaml").read_text(encoding="utf-8"))
    return normalise(s.get("stop_key", "End")) or "End"


def write_stop_key(key):
    write_setting("stop_key", key, "press while the game (or R.A.M.I.) is focused to stop the bot")


def read_keep():
    s = yaml.safe_load((CONFIG / "settings.yaml").read_text(encoding="utf-8"))
    return sessions.keep_count(s or {})


def write_keep(n):
    write_setting("log_keep", n, "session log files to keep in logs/ (older ones are deleted)")


def write_exit(on, deaths):
    write_setting("exit_early", "true" if on else "false",
                  "suspend the run (Suspend -> End Dive) once too many allies have died")
    write_setting("exit_after_deaths", deaths, "...this many (1 = at the first death)")


# ---------------------------------------------------------------- widgets
def small_button(parent, text, command, font=None, tooltip=None):
    return ui.PillButton(parent, text, command, kind="quiet", outer=parent.cget("bg"), font="small",
                         padx=12, pady=4, tooltip=tooltip)


def listbox(parent, font):
    frame = tk.Frame(parent, bg=T.SURFACE, highlightthickness=1, highlightbackground=T.BORDER_HI)
    lb = tk.Listbox(frame, font=font, bg=T.SURFACE, fg=T.TEXT, selectbackground=T.SELECT,
                    selectforeground=T.TEXT, relief="flat", borderwidth=0, highlightthickness=0,
                    activestyle="none", exportselection=False, disabledforeground=T.DISABLED)
    sb = tk.Scrollbar(frame, command=lb.yview, bg=T.SURFACE_HI, troughcolor=T.SURFACE,
                      activebackground=T.BORDER, relief="flat", borderwidth=0, width=10)
    lb.config(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    lb.pack(side="left", fill="both", expand=True, padx=8, pady=6)
    return frame, lb


def spinbox(parent, var, low, high, width=5):
    return tk.Spinbox(parent, from_=low, to=high, textvariable=var, width=width, font=T.font("head"),
                      bg=T.SURFACE_HI, fg=T.TEXT, buttonbackground=T.SURFACE_HI, relief="flat",
                      insertbackground=T.TEXT, highlightthickness=1, highlightbackground=T.BORDER_HI,
                      highlightcolor=T.PINK, justify="center", disabledbackground=T.SURFACE,
                      disabledforeground=T.DISABLED)


def move(items, i, d):
    j = i + d
    if 0 <= i < len(items) and 0 <= j < len(items):
        items[i], items[j] = items[j], items[i]
        return j
    return None


class ReorderList:
    """A list the user orders: drag a row (≡) to move it, Alt+↑/↓ to move the selected one,
    Alt+Home to the top, Delete to remove it (Ctrl+Z brings it back)."""

    def __init__(self, win, parent, attr, render, noun, on_select=None):
        self.win, self.attr, self.render, self.noun, self.on_select = win, attr, render, noun, on_select
        self.frame, self.lb = listbox(parent, T.font("body"))
        self.enabled, self.drag_from, self.dragged = True, None, False
        lb = self.lb
        lb.bind("<ButtonPress-1>", self.press)
        lb.bind("<B1-Motion>", self.drag)
        lb.bind("<ButtonRelease-1>", self.release)
        lb.bind("<Alt-Up>", lambda _: self.move(-1) or "break")
        lb.bind("<Alt-Down>", lambda _: self.move(1) or "break")
        lb.bind("<Alt-Home>", lambda _: self.top() or "break")
        lb.bind("<Delete>", lambda _: self.remove() or "break")
        lb.bind("<<ListboxSelect>>", lambda _: on_select and on_select())
        ui.Tooltip(lb, f"Drag a row to move it · Alt+↑/↓ move · Alt+Home to the top · Delete removes")

    @property
    def items(self):
        return getattr(self.win, self.attr)

    def name(self, i):
        item = self.items[i]
        return item["name"] if isinstance(item, dict) else item

    def fill(self, select=None):
        self.lb.delete(0, "end")
        for i, item in enumerate(self.items, 1):
            self.lb.insert("end", f" ≡   {i:>2}.  {self.render(item)}")
        if select is not None and self.items:
            select = max(0, min(select, len(self.items) - 1))
            self.lb.selection_set(select)
            self.lb.activate(select)
            self.lb.see(select)
            if self.on_select:
                self.on_select()

    def sel(self):
        s = self.lb.curselection()
        return s[0] if s else None

    def set_enabled(self, on):
        self.enabled = on
        self.lb.config(state="normal" if on else "disabled", fg=T.TEXT if on else T.DISABLED,
                       cursor="" if on else "arrow")

    def need_selection(self):
        self.win.note(f"Select a {self.noun} in the list first.", T.PEACH)

    def move(self, d):
        i = self.sel()
        if not self.enabled:
            return
        if i is None:
            return self.need_selection()
        if 0 <= i + d < len(self.items):
            self.win.remember()
            j = move(self.items, i, d)
            self.fill(j)
            self.win.changed(f"Moved {self.name(j)} to #{j + 1}.")

    def top(self):
        i = self.sel()
        if not self.enabled:
            return
        if i is None:
            return self.need_selection()
        if i:
            self.win.remember()
            self.items.insert(0, self.items.pop(i))
            self.fill(0)
            self.win.changed(f"Moved {self.name(0)} to the top.")

    def remove(self):
        i = self.sel()
        if not self.enabled:
            return
        if i is None:
            return self.need_selection()
        self.win.remember()
        name = self.name(i)
        self.items.pop(i)
        self.fill(min(i, len(self.items) - 1) if self.items else None)
        self.win.changed(f"Removed {name}.", undo=True)

    def press(self, event):
        if self.enabled and self.items:
            self.drag_from, self.dragged = self.lb.nearest(event.y), False

    def drag(self, event):
        if self.drag_from is None:
            return
        j = self.lb.nearest(event.y)
        if j != self.drag_from:
            if not self.dragged:
                self.win.remember()
                self.dragged = True
                self.lb.config(cursor="fleur")
            self.items.insert(j, self.items.pop(self.drag_from))
            self.drag_from = j
            self.fill(j)
        return "break"

    def release(self, _):
        if self.dragged:
            self.lb.config(cursor="")
            self.win.changed(f"Moved {self.name(self.drag_from)} to #{self.drag_from + 1}.")
        self.drag_from, self.dragged = None, False


# ---------------------------------------------------------------- window
class SettingsWindow:
    def __init__(self, app):
        self.app = app
        self.top = tk.Toplevel(app.root, bg=T.BG)
        self.top.title("R.A.M.I. · Settings")
        self.top.geometry(f"{T.px(760)}x{T.px(640)}")
        self.top.minsize(T.px(660), T.px(580))
        self.f_body, self.f_small = T.font("body"), T.font("hint")
        self.f_btn, self.f_head = T.font("button"), T.font("head")
        self.restoring = False
        self.undo_stack = []
        self.summaries = {}

        self.relics = read_relics()
        self.shop = read_shop()
        self.units = read_units()
        self.borrow = read_borrow()
        self.step = tk.IntVar(value=read_step())
        self.stop_key = read_stop_key()
        self.capturing = False
        self.exit_on, deaths = read_exit()
        self.deaths = tk.IntVar(value=deaths)
        self.keep = tk.IntVar(value=read_keep())
        self.editing = None   # index of the support unit in the form, None: a new one

        # Section switcher
        nav = tk.Frame(self.top, bg=T.BG)
        nav.pack(fill="x", padx=T.px(20), pady=(T.px(16), T.px(10)))
        tk.Label(nav, text="Settings", font=self.f_head, bg=T.BG, fg=T.TEXT).pack(side="left", padx=(0, T.px(14)))
        self.pages, self.nav = {}, {}
        for name, icon in PAGES:
            b = ui.PillButton(nav, f"{icon} {name}", lambda n=name: self.show(n), kind="ghost", outer=T.BG,
                              font="hint", padx=10, pady=4)
            b.pack(side="left", padx=(0, T.px(4)))
            self.nav[name] = b

        bar = tk.Frame(self.top, bg=T.BG)
        bar.pack(side="bottom", fill="x", padx=T.px(20), pady=T.px(14))
        self.save_btn = ui.PillButton(bar, "Save", self.save, kind="primary", outer=T.BG,
                                      tooltip="Save all pages (Ctrl+S). The bot uses them from the next Start.")
        self.save_btn.pack(side="left")
        ui.PillButton(bar, "Close", self.close, kind="quiet", outer=T.BG,
                      tooltip="Close (Ctrl+W). Asks first if something isn't saved.").pack(side="left", padx=(T.px(10), 0))
        self.toast = ui.Badge(bar, outer=T.BG, font="small", padx=10, pady=3)
        self.status = tk.Label(bar, text="", font=self.f_small, bg=T.BG, fg=T.MUTED, anchor="w", justify="left")
        self.status.pack(side="left", padx=(T.px(14), 0))
        self.undo_lbl = tk.Label(bar, text="Undo (Ctrl+Z)", font=self.f_small, bg=T.BG, fg=T.PINK_SOFT, cursor="hand2")
        self.undo_lbl.bind("<Button-1>", lambda _: self.undo())
        self.status.bind("<Configure>", lambda e: self.status.config(wraplength=max(200, bar.winfo_width() - T.px(330))))

        self.card = ui.Card(self.top, pad=2)
        self.card.pack(fill="both", expand=True, padx=T.px(T.PAD - T.GLOW_SIZE))
        self.body = self.card.body
        self.pages["Relics"] = self.build_relics()
        self.pages["Shop"] = self.build_shop()
        self.pages["Support"] = self.build_support()
        self.pages["Floor step"] = self.build_step()
        self.pages["Exit early"] = self.build_exit()
        self.pages["Stop key"] = self.build_stop_key()
        self.pages["Logs"] = self.build_logs()
        for var in (self.step, self.deaths, self.keep):
            var.trace_add("write", lambda *_: self.changed())

        self.saved = self.canon()
        self.top.protocol("WM_DELETE_WINDOW", self.close)
        self.top.bind("<Control-s>", lambda _: self.save())
        self.top.bind("<Control-w>", lambda _: self.close())
        self.top.bind("<Control-z>", self.undo_key)
        self.show("Relics")
        self.changed()

    # ------------------------------------------------------------ state, undo, unsaved changes
    def state(self):
        """A copy of everything editable (for undo)."""
        return {"relics": list(self.relics),
                "shop": [{**r, "tabs": list(r["tabs"]), "skip": set(r["skip"])} for r in self.shop],
                "units": [dict(u) for u in self.units], "borrow": self.borrow,
                "step": self.var(self.step), "exit_on": self.exit_on, "deaths": self.var(self.deaths),
                "stop_key": self.stop_key, "keep": self.var(self.keep)}

    def canon(self):
        """The state in a comparable form (unsaved changes = it differs from the saved one)."""
        s = self.state()
        s["shop"] = [(r["menu"], r["enabled"], tuple(r["tabs"]), tuple(sorted(r["skip"]))) for r in s["shop"]]
        s["units"] = [tuple(sorted(u.items())) for u in s["units"]]
        return repr(sorted(s.items()))

    @staticmethod
    def var(v):
        try:
            return v.get()
        except (tk.TclError, ValueError):
            return None

    def remember(self):
        """Call before a change: Ctrl+Z goes back to this."""
        self.undo_stack.append(self.state())
        del self.undo_stack[:-50]

    def undo_key(self, event):
        if isinstance(event.widget, (tk.Entry, tk.Spinbox)):
            return None  # the text field's own undo
        self.undo()
        return "break"

    def undo(self):
        if not self.undo_stack:
            self.note("Nothing to undo.")
            return
        s = self.undo_stack.pop()
        self.restoring = True
        self.relics, self.shop, self.units = s["relics"], s["shop"], s["units"]
        self.borrow, self.exit_on, self.stop_key = s["borrow"], s["exit_on"], s["stop_key"]
        for v, key in ((self.step, "step"), (self.deaths, "deaths"), (self.keep, "keep")):
            if s[key] is not None:
                v.set(s[key])
        self.restoring = False
        self.relic_list.fill(None)
        self.shop_draw()
        self.borrow_toggle.set(self.borrow)
        self.editing = None
        self.unit_list.fill(None)
        self.unit_clear()
        self.borrow_draw()
        self.exit_toggle.set(self.exit_on)
        self.exit_draw()
        self.key_draw()
        self.changed("Undone.")

    def dirty(self):
        return self.canon() != self.saved

    def changed(self, message=None, undo=False):
        """After any edit: summaries, the unsaved dot, and a note."""
        if self.restoring:
            return
        for label, text in self.summaries.values():
            label.config(text=text())
        dirty = self.dirty()
        self.save_btn.set_text("Save  •" if dirty else "Save")
        self.top.title("R.A.M.I. · Settings" + ("  • unsaved" if dirty else ""))
        if message is not None:
            self.note(message + ("" if not dirty or undo else "  Not saved yet."), undo=undo)
        elif dirty and not self.status.cget("text"):
            self.note("Not saved yet.")

    def note(self, text, colour=None, undo=False):
        self.status.config(text=text, fg=colour or T.MUTED)
        if undo:
            self.undo_lbl.pack(side="left", padx=(T.px(8), 0))
        else:
            self.undo_lbl.pack_forget()

    def show_toast(self, text):
        self.toast.set(text, T.mix(T.MINT, T.BG, 0.16), T.MINT, edge=T.mix(T.MINT, T.BG, 0.45))
        self.toast.pack(side="left", padx=(T.px(14), 0), before=self.status)
        if getattr(self, "toast_job", None):
            self.top.after_cancel(self.toast_job)
        self.toast_job = self.top.after(3000, self.toast.pack_forget)

    def close(self):
        if self.capturing:
            self.key_capture()
        if self.dirty():
            answer = messagebox.askyesnocancel(
                "Unsaved changes", "Save your changes before closing?\n\n"
                "Yes: save and close · No: close without saving · Cancel: keep editing", parent=self.top)
            if answer is None:
                return
            if answer and not self.save():
                return
        self.top.destroy()

    # ------------------------------------------------------------ pages
    def show(self, name):
        for n, page in self.pages.items():
            page.pack_forget()
            self.nav[n].set_kind("selected" if n == name else "ghost")
        self.pages[name].pack(fill="both", expand=True, padx=T.px(16), pady=T.px(12))
        self.current = name

    def page(self, name, summary, howto):
        """A page: a one-line summary that follows the edits, and a "How this works" section
        (closed by default) with the details."""
        page = tk.Frame(self.body, bg=T.SURFACE)
        top = tk.Frame(page, bg=T.SURFACE)
        top.pack(fill="x", pady=(0, T.px(10)))
        lbl = tk.Label(top, font=self.f_btn, bg=T.SURFACE, fg=T.TEXT, anchor="w", justify="left")
        lbl.pack(side="left", fill="x", expand=True)
        self.summaries[name] = (lbl, summary)
        text = tk.Label(page, text=howto, font=self.f_small, bg=T.SURFACE, fg=T.MUTED, anchor="w",
                        justify="left", wraplength=T.px(640))
        link = tk.Label(top, text="How this works ▸", font=self.f_small, bg=T.SURFACE, fg=T.PINK_SOFT,
                        cursor="hand2", takefocus=1)
        link.pack(side="right")

        def flip(_=None):
            if text.winfo_ismapped():
                text.pack_forget()
                link.config(text="How this works ▸")
            else:
                text.pack(fill="x", pady=(0, T.px(10)), after=top)
                link.config(text="How this works ▾")
        link.bind("<Button-1>", flip)
        link.bind("<KeyPress-Return>", flip)
        link.bind("<KeyPress-space>", flip)
        return page

    # ------------------------------------------------------------ relics
    def build_relics(self):
        page = self.page("Relics",
                         lambda: f"{len(self.relics)} relic{'' if len(self.relics) == 1 else 's'}, best first: on SELECT RELIC the bot takes the "
                                 "highest one offered.",
                         "Names are matched against the card title (typos tolerated). If no listed relic is "
                         "offered, the bot takes the middle card. You can add any name, also ones not "
                         "suggested.")
        add = tk.Frame(page, bg=T.SURFACE)
        add.pack(side="bottom", fill="x", pady=(T.px(10), 0))
        row = tk.Frame(add, bg=T.SURFACE)
        row.pack(fill="x")
        self.relic_field = ui.Field(row, "Add a relic…  type a name, Enter adds", width=34, outer=T.SURFACE,
                                    on_change=self.relic_typed)
        self.relic_field.pack(side="left")
        self.relic_field.entry.bind("<Return>", lambda _: self.relic_add())
        self.relic_field.entry.bind("<Tab>", self.relic_complete)
        small_button(row, "+ Add", self.relic_add, tooltip="Adds it below the selected relic, else at the end "
                                                           "(Enter)").pack(side="left", padx=(T.px(8), 0))
        self.relic_hint = tk.Frame(add, bg=T.SURFACE)
        self.relic_hint.pack(fill="x", pady=(T.px(4), 0))
        row = tk.Frame(page, bg=T.SURFACE)
        row.pack(fill="both", expand=True)
        self.relic_list = ReorderList(self, row, "relics", str, "relic")
        self.relic_list.frame.pack(side="left", fill="both", expand=True)
        side = tk.Frame(row, bg=T.SURFACE)
        side.pack(side="left", fill="y", padx=(T.px(10), 0))
        for text, cmd, tip in (("▲  Up", lambda: self.relic_list.move(-1), "Alt+↑"),
                               ("▼  Down", lambda: self.relic_list.move(1), "Alt+↓"),
                               ("Top", self.relic_list.top, "Alt+Home"),
                               ("Remove", self.relic_list.remove, "Delete · Ctrl+Z brings it back")):
            small_button(side, text, cmd, tooltip=tip).pack(fill="x", pady=(0, T.px(6)))
        self.relic_list.fill()
        self.relic_typed("")
        return page

    def relic_matches(self, text):
        text = text.lower()
        have = {n.lower() for n in self.relics}
        names = [n for n in KNOWN_RELICS if n.lower() not in have]
        return ([n for n in names if n.lower().startswith(text)] +
                [n for n in names if text in n.lower() and not n.lower().startswith(text)])[:4]

    def relic_typed(self, text):
        """While typing: a duplicate warning, or suggestions to click (Tab takes the first)."""
        for w in self.relic_hint.winfo_children():
            w.destroy()
        name = " ".join(text.split())
        if not name:
            return
        same = [i for i, n in enumerate(self.relics) if n.lower() == name.lower()]
        if same:
            tk.Label(self.relic_hint, text=f"▲  Already in the list at #{same[0] + 1}", font=self.f_small,
                     bg=T.SURFACE, fg=T.PEACH).pack(side="left")
            return
        matches = self.relic_matches(name)
        if not matches:
            listed = [(i, n) for i, n in enumerate(self.relics) if name.lower() in n.lower()]
            text = (f"Matches {listed[0][1]}, already at #{listed[0][0] + 1}." if listed else
                    "Not a name R.A.M.I. has seen: fine if it's spelled like the card.")
            tk.Label(self.relic_hint, text=text, font=self.f_small, bg=T.SURFACE, fg=T.MUTED).pack(side="left")
            return
        tk.Label(self.relic_hint, text="Suggestions:", font=self.f_small, bg=T.SURFACE,
                 fg=T.MUTED).pack(side="left", padx=(0, T.px(6)))
        for k, n in enumerate(matches):
            b = small_button(self.relic_hint, n + ("  ⇥" if k == 0 else ""), lambda n=n: self.relic_add(n),
                             tooltip="Tab or click adds it" if k == 0 else "Click adds it")
            b.pack(side="left", padx=(0, T.px(4)))

    def relic_complete(self, _):
        name = self.relic_field.get().strip()
        matches = self.relic_matches(name) if name else []
        if matches:
            self.relic_field.set(matches[0])
            self.relic_field.entry.icursor("end")
            return "break"
        return None

    def relic_add(self, name=None):
        name = " ".join((name or self.relic_field.get()).split())
        if not name:
            self.note("Type a relic name first.", T.PEACH)
            return
        same = [i for i, n in enumerate(self.relics) if n.lower() == name.lower()]
        if same:
            self.note(f"{name} is already in the list (#{same[0] + 1}).", T.PEACH)
            self.relic_list.fill(same[0])
            return
        self.remember()
        i = self.relic_list.sel()
        at = len(self.relics) if i is None else i + 1   # below the selected one, else at the end
        self.relics.insert(at, name)
        self.relic_field.set("")
        self.relic_field.focus()
        self.relic_list.fill(at)
        self.relic_typed("")
        self.changed(f"Added {name} at #{at + 1}.")

    # ------------------------------------------------------------ shop
    def build_shop(self):
        def summary():
            on = [MENUS[r["menu"]] for r in self.shop if r["enabled"]]
            return ("Spends Ore in: " + " → ".join(on)) if on else "Every menu is off: the bot buys nothing."
        page = self.page("Shop", summary,
                         "The Tune-up shop is visited top to bottom (Daily never). A menu's switch turns it off. "
                         "Click a tab to skip it (✕) or buy there again (✓). Drag a tab, or press ◀, to buy "
                         "there earlier. \"Every item maxed\" only counts what's switched on.")
        self.shop_box = tk.Frame(page, bg=T.SURFACE)
        self.shop_box.pack(fill="x")
        self.shop_draw()
        return page

    def shop_draw(self):
        for w in self.shop_box.winfo_children():
            w.destroy()
        for i, r in enumerate(self.shop):
            on = r["enabled"]
            row = tk.Frame(self.shop_box, bg=T.SURFACE_HI, highlightthickness=1,
                           highlightbackground=T.BORDER_HI if on else T.BORDER)
            row.pack(fill="x", pady=(0, T.px(8)))
            sw = ui.Toggle(row, f"{i + 1}. {MENUS[r['menu']]}", command=lambda v, r=r: self.shop_toggle(r),
                           on=on, outer=T.SURFACE_HI, font="button",
                           tooltip="Switch this menu off to never buy in it")
            sw.config(width=T.px(150), anchor="w")
            sw.pack(side="left", padx=(T.px(10), T.px(6)), pady=T.px(10))
            arrows = tk.Frame(row, bg=T.SURFACE_HI)
            arrows.pack(side="right", padx=T.px(10))
            up = small_button(arrows, "▲", lambda i=i: self.shop_move(i, -1), tooltip="Visit this menu earlier")
            up.pack(side="left", padx=(0, T.px(4)))
            down = small_button(arrows, "▼", lambda i=i: self.shop_move(i, 1), tooltip="Visit this menu later")
            down.pack(side="left")
            up.set_enabled(i > 0, "Already first")
            down.set_enabled(i < len(self.shop) - 1, "Already last")
            tabs = tk.Frame(row, bg=T.SURFACE_HI)
            tabs.pack(side="left")
            if not r["tabs"]:
                tk.Label(tabs, text="Funds → Training Report → Technical Report", font=self.f_small,
                         bg=T.SURFACE_HI, fg=T.MUTED if on else T.DISABLED).pack(side="left")
            chips = []
            for k, tab in enumerate(r["tabs"]):
                if k:
                    left = tk.Label(tabs, text="◀", font=self.f_small, bg=T.SURFACE_HI,
                                    fg=T.MUTED if on else T.DISABLED, cursor="hand2" if on else "arrow", padx=4)
                    left.pack(side="left")
                    if on:
                        left.bind("<Button-1>", lambda _, r=r, k=k: self.shop_tab_left(r, k))
                        ui.Tooltip(left, f"Buy in {tab} before {r['tabs'][k - 1]}")
                buy = tab not in r["skip"]
                chip = ui.PillButton(tabs, ("✓ " if buy else "✕ ") + tab, lambda: None,
                                     kind="selected" if buy else "ghost", outer=T.SURFACE_HI, font="small",
                                     padx=10, pady=3,
                                     tooltip=(f"Buying in {tab}: click to skip it · drag to reorder" if buy else
                                              f"Skipping {tab}: click to buy there again · drag to reorder"))
                chip.pack(side="left")
                if not on:
                    chip.set_enabled(False, f"{MENUS[r['menu']]} is switched off")
                else:
                    self.chip_drag(chip, r, k, chips)
                chips.append(chip)

    def chip_drag(self, chip, r, k, chips):
        """Click: buy / skip the tab. Drag sideways: put it somewhere else in the order."""
        drag = {"x": None, "moved": False}

        def press(e):
            drag.update(x=e.x_root, moved=False)
            return "break"

        def motion(e):
            if drag["x"] is not None and abs(e.x_root - drag["x"]) > T.px(8):
                drag["moved"] = True
                chip.config(cursor="fleur")
            return "break"

        def release(e):
            chip.config(cursor="hand2")
            if not drag["moved"]:
                self.shop_tab_toggle(r, r["tabs"][k])
                return "break"
            centres = [c.winfo_rootx() + c.winfo_width() / 2 for c in chips]
            j = sum(1 for idx, c in enumerate(centres) if idx != k and e.x_root > c)
            if j != k:
                self.remember()
                r["tabs"].insert(j, r["tabs"].pop(k))
                self.shop_draw()
                self.changed(f"{MENUS[r['menu']]}: {' → '.join(r['tabs'])}.")
            return "break"
        chip.bind("<ButtonPress-1>", press)
        chip.bind("<B1-Motion>", motion)
        chip.bind("<ButtonRelease-1>", release)

    def shop_toggle(self, r):
        self.remember()
        r["enabled"] = not r["enabled"]
        self.shop_draw()
        self.changed(f"{MENUS[r['menu']]} switched {'on' if r['enabled'] else 'off'}.")

    def shop_move(self, i, d):
        self.remember()
        if move(self.shop, i, d) is not None:
            self.shop_draw()
            self.changed()
        else:
            self.undo_stack.pop()

    def shop_tab_toggle(self, r, tab):
        self.remember()
        r["skip"] ^= {tab}
        self.shop_draw()
        self.changed(f"{MENUS[r['menu']]} · {tab}: {'skipped' if tab in r['skip'] else 'buying'}.")

    def shop_tab_left(self, r, k):
        self.remember()
        r["tabs"][k - 1], r["tabs"][k] = r["tabs"][k], r["tabs"][k - 1]
        self.shop_draw()
        self.changed(f"{MENUS[r['menu']]}: {' → '.join(r['tabs'])}.")

    # ------------------------------------------------------------ support
    def build_support(self):
        def summary():
            if not self.borrow:
                return "Borrowing is off: after a boss the bot always presses Leave."
            return f"{len(self.units)} support unit{'' if len(self.units) == 1 else 's'}, best first." if self.units else \
                "No support units listed: after a boss the bot presses Leave."
        page = self.page("Support", summary,
                         "After a boss, the bot picks the unit's type on \"Select type\", its attribute on "
                         "\"Select attribute\", then joins it by name (the card title) from the first 4 "
                         "helpers. No match: Leave. Owner is optional: empty accepts any owner.")
        self.borrow_toggle = ui.Toggle(page, "Borrow a support unit after boss battles", on=self.borrow,
                                       command=self.borrow_flip, outer=T.SURFACE, font="button")
        self.borrow_toggle.pack(anchor="w", pady=(0, T.px(8)))
        form = tk.Frame(page, bg=T.SURFACE)
        form.pack(side="bottom", fill="x", pady=(T.px(10), 0))
        self.form_title = tk.Label(form, font=self.f_btn, bg=T.SURFACE, fg=T.PINK_SOFT, anchor="w")
        self.form_title.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, T.px(4)))
        self.u_name = ui.Field(form, "Card title, as in the helper list", width=30, outer=T.SURFACE)
        self.u_owner = ui.Field(form, "Any owner", width=18, outer=T.SURFACE)
        self.u_name.entry.bind("<Return>", lambda _: self.unit_submit())
        self.u_owner.entry.bind("<Return>", lambda _: self.unit_submit())
        self.u_rarity = ui.Segmented(form, RARITIES, "Any", outer=T.SURFACE)
        self.u_type = ui.Segmented(form, TYPES, TYPES[0], outer=T.SURFACE)
        self.u_attr = ui.Segmented(form, ATTRIBUTES, ATTRIBUTES[0], outer=T.SURFACE)
        self.form_labels = []
        for r, (label, w) in enumerate((("Name", self.u_name), ("Owner", self.u_owner), ("Rarity", self.u_rarity),
                                        ("Type", self.u_type), ("Attribute", self.u_attr)), 1):
            lbl = tk.Label(form, text=label, font=self.f_small, bg=T.SURFACE, fg=T.MUTED)
            lbl.grid(row=r, column=0, sticky="w", padx=(0, T.px(10)), pady=T.px(2))
            self.form_labels.append(lbl)
            w.grid(row=r, column=1, columnspan=2, sticky="w", pady=T.px(2))
        btns = tk.Frame(form, bg=T.SURFACE)
        btns.grid(row=6, column=0, columnspan=3, sticky="w", pady=(T.px(8), 0))
        self.unit_go = ui.PillButton(btns, "+ Add unit", self.unit_submit, kind="quiet", outer=T.SURFACE,
                                     font="small", padx=12, pady=4)
        self.unit_go.pack(side="left")
        self.unit_new = ui.PillButton(btns, "New unit", self.unit_clear, kind="ghost", outer=T.SURFACE,
                                      font="small", padx=12, pady=4,
                                      tooltip="Stop editing and fill in a new unit instead")
        row = tk.Frame(page, bg=T.SURFACE)
        row.pack(fill="both", expand=True)
        self.unit_list = ReorderList(self, row, "units", self.unit_text, "unit", on_select=self.unit_load)
        self.unit_list.frame.pack(side="left", fill="both", expand=True)
        side = tk.Frame(row, bg=T.SURFACE)
        side.pack(side="left", fill="y", padx=(T.px(10), 0))
        self.unit_side = []
        for text, cmd, tip in (("▲  Up", lambda: self.unit_list.move(-1), "Alt+↑"),
                               ("▼  Down", lambda: self.unit_list.move(1), "Alt+↓"),
                               ("Remove", self.unit_list.remove, "Delete · Ctrl+Z brings it back")):
            b = small_button(side, text, cmd, tooltip=tip)
            b.pack(fill="x", pady=(0, T.px(6)))
            self.unit_side.append(b)
        self.unit_list.fill()
        self.unit_clear()
        self.borrow_draw()
        return page

    @staticmethod
    def unit_text(u):
        who = f" by {u['owner']}" if u["owner"] else ""
        rar = " LR" if u["rarity"] == "LR" else ""
        return f"{u['name']}{rar}{who}   ·  {u['type']} / {u['attribute']}"

    def borrow_flip(self, on):
        self.remember()
        self.borrow = on
        self.borrow_draw()
        self.changed("Borrowing " + ("on." if on else "off: the bot always presses Leave."))

    def borrow_draw(self):
        """With borrowing off, the list and the form don't matter: greyed out, with the reason."""
        on = self.borrow
        why = "Borrowing is off"
        self.unit_list.set_enabled(on)
        for w in self.unit_side + [self.unit_go, self.unit_new]:
            w.set_enabled(on, why)
        for seg in (self.u_rarity, self.u_type, self.u_attr):
            seg.set_enabled(on, why)
        for field in (self.u_name, self.u_owner):
            field.entry.config(state="normal" if on else "disabled", disabledforeground=T.DISABLED)
        for lbl in self.form_labels:
            lbl.config(fg=T.MUTED if on else T.DISABLED)
        self.form_title.config(fg=T.PINK_SOFT if on else T.DISABLED)

    def unit_load(self):
        i = self.unit_list.sel()
        if i is None or not self.borrow:
            return
        u = self.units[i]
        self.editing = i
        self.u_name.set(u["name"])
        self.u_owner.set(u["owner"])
        self.u_rarity.set(u["rarity"] if u["rarity"] in RARITIES else "Any")
        self.u_type.set(u["type"] if u["type"] in TYPES else TYPES[0])
        self.u_attr.set(u["attribute"] if u["attribute"] in ATTRIBUTES else ATTRIBUTES[0])
        self.form_title.config(text=f"✎  Editing #{i + 1} · {u['name']}")
        self.unit_go.set_text(f"✓ Update #{i + 1}")
        self.unit_new.pack(side="left", padx=(T.px(8), 0))

    def unit_clear(self):
        self.editing = None
        self.unit_list.lb.selection_clear(0, "end")
        self.u_name.set("")
        self.u_owner.set("")
        self.u_rarity.set("Any")
        self.u_type.set(TYPES[0])
        self.u_attr.set(ATTRIBUTES[0])
        self.form_title.config(text="＋  New unit")
        self.unit_go.set_text("+ Add unit")
        self.unit_new.pack_forget()

    def unit_form(self):
        name = " ".join(self.u_name.get().split())
        if not name:
            self.note("A support unit needs a name (its card title in the helper list).", T.CORAL)
            self.u_name.focus()
            return None
        return {"name": name, "owner": " ".join(self.u_owner.get().split()),
                "rarity": self.u_rarity.value, "type": self.u_type.value, "attribute": self.u_attr.value}

    def unit_submit(self):
        if not self.borrow:
            return
        u = self.unit_form()
        if not u:
            return
        self.remember()
        if self.editing is None:
            self.units.append(u)
            self.unit_list.fill(len(self.units) - 1)
            self.changed(f"Added {u['name']} as #{len(self.units)}.")
        else:
            i = self.editing
            self.units[i] = u
            self.unit_list.fill(i)
            self.changed(f"Updated #{i + 1} {u['name']}.")

    # ------------------------------------------------------------ floor step
    def build_step(self):
        page = self.page("Floor step",
                         lambda: f"Raises the Start Area by {self.var(self.step) or '?'} floors once the shop "
                                 "is maxed.",
                         "Once every Tune-up item that's switched on is maxed, the bot raises the Start Area on "
                         "the Maze Dive screen by this much (one arrow press per floor). 1 to 200.")
        row = tk.Frame(page, bg=T.SURFACE)
        row.pack(anchor="w")
        tk.Label(row, text="Raise by", font=self.f_body, bg=T.SURFACE, fg=T.TEXT).pack(side="left")
        spinbox(row, self.step, 1, 200).pack(side="left", padx=T.px(10), ipady=2)
        tk.Label(row, text="floors", font=self.f_body, bg=T.SURFACE, fg=T.TEXT).pack(side="left")
        return page

    # ------------------------------------------------------------ exit early
    def build_exit(self):
        def summary():
            if not self.exit_on:
                return "Never exits a run early."
            n = self.var(self.deaths)
            return f"Ends the run early after {n} ally {'death' if n == 1 else 'deaths'}."
        page = self.page("Exit early", summary,
                         "On Select Route, the bot ends the run early (Suspend, then End Dive) once this many "
                         "allies have died in it, counted from the most characters seen in the run (a support "
                         "unit joining doesn't count as a revival). Off: it never exits early.")
        self.exit_toggle = ui.Toggle(page, "Exit a run early when allies die", on=self.exit_on,
                                     command=self.exit_flip, outer=T.SURFACE, font="button")
        self.exit_toggle.pack(anchor="w", pady=(0, T.px(10)))
        row = tk.Frame(page, bg=T.SURFACE)
        row.pack(anchor="w", padx=(T.px(48), 0))
        self.exit_a = tk.Label(row, text="Exit after", font=self.f_body, bg=T.SURFACE)
        self.exit_a.pack(side="left")
        self.deaths_spin = spinbox(row, self.deaths, 1, 4, width=4)
        self.deaths_spin.pack(side="left", padx=T.px(10), ipady=2)
        self.exit_b = tk.Label(row, text="ally deaths", font=self.f_body, bg=T.SURFACE)
        self.exit_b.pack(side="left")
        self.exit_draw()
        return page

    def exit_draw(self):
        on = self.exit_on
        self.deaths_spin.config(state="normal" if on else "disabled")
        for lbl in (self.exit_a, self.exit_b):
            lbl.config(fg=T.TEXT if on else T.DISABLED)

    def exit_flip(self, on):
        self.remember()
        self.exit_on = on
        self.exit_draw()
        self.changed("Exit early " + ("on." if on else "off."))

    # ------------------------------------------------------------ stop key
    def build_stop_key(self):
        from .keys import ALLOWED_TEXT, label
        page = self.page("Stop key", lambda: f"{label(self.stop_key)} stops the bot.",
                         "Press it while the game is the active window, or while this R.A.M.I. window is. It "
                         "works like the Stop button (the bot finishes its current step). "
                         f"Allowed: {ALLOWED_TEXT}.")
        row = tk.Frame(page, bg=T.SURFACE)
        row.pack(anchor="w")
        tk.Label(row, text="Stop key", font=self.f_body, bg=T.SURFACE, fg=T.TEXT).pack(side="left")
        self.key_lbl = tk.Label(row, font=self.f_head, bg=T.SURFACE_HI, fg=T.TEXT, width=14, pady=4,
                                highlightthickness=2, highlightbackground=T.BORDER_HI)
        self.key_lbl.pack(side="left", padx=T.px(10))
        self.key_btn = small_button(row, "Change…", self.key_capture)
        self.key_btn.pack(side="left")
        self.key_help = tk.Label(page, font=self.f_small, bg=T.SURFACE, fg=T.PEACH, anchor="w")
        self.key_help.pack(anchor="w", pady=(T.px(8), 0))
        self.key_draw()
        return page

    def key_draw(self):
        from .keys import label
        if self.capturing:
            self.key_lbl.config(text="press a key…", fg=T.PEACH, highlightbackground=T.PEACH)
            self.key_btn.set_text("Cancel")
            self.key_help.config(text="Listening: press the new stop key now. Esc cancels.")
        else:
            self.key_lbl.config(text=label(self.stop_key), fg=T.TEXT, highlightbackground=T.BORDER_HI)
            self.key_btn.set_text("Change…")
            self.key_help.config(text="")

    def key_capture(self):
        self.capturing = not self.capturing
        if self.capturing:
            self.top.bind("<KeyPress>", self.key_pressed)
            self.top.focus_force()
        else:
            self.top.unbind("<KeyPress>")
        self.key_draw()

    def key_pressed(self, event):
        from .keys import ALLOWED_TEXT, label, normalise
        if event.keysym == "Escape":
            self.key_capture()
            self.note("Stop key unchanged.")
            return "break"
        if event.keysym in ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
                            "Super_L", "Super_R", "Caps_Lock", "Num_Lock"):
            return "break"  # wait for the real key
        key = normalise(event.keysym)
        if not key:
            self.note(f"{event.keysym} can't be the stop key. Use {ALLOWED_TEXT}.", T.CORAL)
            return "break"
        self.remember()
        self.stop_key = key
        self.capturing = False
        self.top.unbind("<KeyPress>")
        self.key_draw()
        self.changed(f"Stop key: {label(key)}.")
        return "break"

    # ------------------------------------------------------------ logs
    def build_logs(self):
        page = self.page("Logs", lambda: f"Keeps the newest {self.var(self.keep) or '?'} session logs.",
                         "Every Start writes its own log file in logs/ (dry runs end in _dry). When there are "
                         "more than this many, the oldest are deleted at the next Start. Other files in logs/ "
                         "(like the old bot.log) are never touched.")
        row = tk.Frame(page, bg=T.SURFACE)
        row.pack(anchor="w")
        tk.Label(row, text="Keep", font=self.f_body, bg=T.SURFACE, fg=T.TEXT).pack(side="left")
        spinbox(row, self.keep, 1, 1000, width=5).pack(side="left", padx=T.px(10), ipady=2)
        tk.Label(row, text="session logs", font=self.f_body, bg=T.SURFACE, fg=T.TEXT).pack(side="left")
        self.logs_info = tk.Label(page, font=self.f_small, bg=T.SURFACE, fg=T.MUTED, anchor="w", justify="left")
        self.logs_info.pack(anchor="w", pady=(T.px(12), T.px(8)))
        small_button(page, "Open logs folder ↗", self.open_logs,
                     tooltip=str(LOG_DIR)).pack(anchor="w")
        self.logs_draw()
        return page

    def logs_draw(self):
        files = sessions.session_files()
        if not files:
            self.logs_info.config(text="No session logs yet.")
            return
        size = sum(p.stat().st_size for p in files)
        size = f"{size / 1e6:.1f} MB" if size >= 1e6 else f"{max(1, round(size / 1e3))} KB"
        oldest = files[-1].name[:10]
        n = len(files)
        self.logs_info.config(text=f"Now: {n} session log{'' if n == 1 else 's'}, {size}, the oldest from {oldest}.")

    def open_logs(self):
        from .logview import open_path
        LOG_DIR.mkdir(exist_ok=True)
        open_path(LOG_DIR)

    # ------------------------------------------------------------ save
    def save(self):
        """Check, write every file, tell the main window. True when saved."""
        try:
            step = int(self.step.get())
        except (tk.TclError, ValueError):
            step = 0
        if not 1 <= step <= 200:
            self.show("Floor step")
            self.note("Floor step must be a whole number from 1 to 200.", T.CORAL)
            return False
        try:
            deaths = int(self.deaths.get())
        except (tk.TclError, ValueError):
            deaths = 0
        if not 1 <= deaths <= 4:
            self.show("Exit early")
            self.note("Deaths must be a whole number from 1 to 4.", T.CORAL)
            return False
        try:
            keep = int(self.keep.get())
        except (tk.TclError, ValueError):
            keep = 0
        if not 1 <= keep <= 1000:
            self.show("Logs")
            self.note("Logs to keep must be a whole number from 1 to 1000.", T.CORAL)
            return False
        if not self.relics:
            self.show("Relics")
            self.note("Keep at least one relic in the list.", T.CORAL)
            return False
        write_relics(self.relics)
        write_shop(self.shop)
        write_units(self.units, self.borrow)
        write_step(step)
        write_exit(self.exit_on, deaths)
        write_stop_key(self.stop_key)
        write_keep(keep)
        self.app.bind_stop_key()
        try:  # the bot checks these the same way when it starts
            from .bot import load_config
            load_config()
        except Exception as err:
            self.note(f"Saved, but the bot would refuse it: {err}", T.CORAL)
            return False
        self.saved = self.canon()
        self.changed()
        running = self.app.proc and self.app.proc.poll() is None
        self.show_toast("✓ Saved")
        self.note("Stop and Start the bot to use them." if running else "The bot uses them from the next Start.")
        return True
