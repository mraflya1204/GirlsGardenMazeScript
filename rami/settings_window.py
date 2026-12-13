"""Settings window (opened from the main window): edit the files in config/ without a text editor.

  Relics      config/relic_priority.yaml   pick order; add your own names
  Shop        config/shop_priority.yaml    menu/tab order, switch menus or tabs off
  Support     config/support.yaml          units to rent: name, owner, rarity, type, attribute
  Floor step  config/settings.yaml         area_step: how far the Start Area is raised
  Exit early  config/settings.yaml         exit_early / exit_after_deaths
  Stop key    config/settings.yaml         stop_key: the key that stops the bot

Each file keeps its explanatory comments at the top. The bot reads these files when it
starts, so changes apply from the next Start.
"""
import json
import re
import tkinter as tk
from pathlib import Path

import yaml

from . import gui as g

from .paths import CONFIG_DIR as CONFIG  # noqa: E402
MENUS = {"type_gear": "Type Gear", "artifacts": "Artifacts", "mining": "Mining"}
TABS = ("Physical", "EN", "Agile")
TYPES = ("Physical", "EN", "Agile")
ATTRIBUTES = ("Cute", "Aggressive", "Smart", "Shy")
RARITIES = ("LR", "Any")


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


def write_exit(on, deaths):
    write_setting("exit_early", "true" if on else "false",
                  "suspend the run (Suspend -> End Dive) once too many allies have died")
    write_setting("exit_after_deaths", deaths, "...this many (1 = at the first death)")


# ---------------------------------------------------------------- widgets
class Chip(tk.Label):
    """A small toggle/choice pill."""

    def __init__(self, parent, text, on_click, font):
        super().__init__(parent, text=text, font=font, padx=10, pady=3, cursor="hand2",
                         highlightthickness=1)
        self.bind("<Button-1>", lambda _: on_click())

    def show(self, on):
        self.config(bg=g.ACCENT if on else g.SURFACE_HI, fg="#ffffff" if on else g.MUTED,
                    highlightbackground=g.ACCENT if on else g.BORDER)


class Choice(tk.Frame):
    """Pick one of a few values with chips."""

    def __init__(self, parent, values, font):
        super().__init__(parent, bg=g.SURFACE)
        self.value = values[0]
        self.chips = {}
        for val in values:
            c = Chip(self, val, lambda v=val: self.set(v), font)
            c.pack(side="left", padx=(0, 6))
            self.chips[val] = c
        self.set(values[0])

    def set(self, value):
        self.value = value
        for val, c in self.chips.items():
            c.show(val == value)


def small_button(parent, text, command, font):
    b = g.FlatButton(parent, text, command, g.SURFACE_HI, g.TEXT, g.BORDER, font=font)
    b.config(padx=10, pady=3)
    return b


def listbox(parent, font):
    frame = tk.Frame(parent, bg=g.SURFACE, highlightthickness=1, highlightbackground=g.BORDER)
    lb = tk.Listbox(frame, font=font, bg=g.SURFACE, fg=g.TEXT, selectbackground=g.ACCENT,
                    selectforeground="#ffffff", relief="flat", borderwidth=0, highlightthickness=0,
                    activestyle="none", exportselection=False)
    sb = tk.Scrollbar(frame, command=lb.yview, bg=g.SURFACE_HI, troughcolor=g.SURFACE,
                      activebackground=g.BORDER, relief="flat", borderwidth=0, width=10)
    lb.config(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    lb.pack(side="left", fill="both", expand=True, padx=8, pady=6)
    return frame, lb


def entry(parent, font, width=28):
    return tk.Entry(parent, font=font, width=width, bg=g.SURFACE_HI, fg=g.TEXT,
                    insertbackground=g.TEXT, relief="flat", highlightthickness=1,
                    highlightbackground=g.BORDER, highlightcolor=g.ACCENT)


def move(items, i, d):
    j = i + d
    if 0 <= i < len(items) and 0 <= j < len(items):
        items[i], items[j] = items[j], items[i]
        return j
    return None


# ---------------------------------------------------------------- window
class SettingsWindow:
    def __init__(self, app):
        self.app = app
        self.top = tk.Toplevel(app.root, bg=g.BG)
        self.top.title("R.A.M.I. · Settings")
        self.top.geometry("700x620")
        self.top.minsize(600, 560)
        sans = g.pick_font(self.top, "Noto Sans", "Cantarell", "DejaVu Sans", "Segoe UI")
        self.f_body, self.f_small = (sans, 10), (sans, 9)
        self.f_btn, self.f_head = (sans, 10, "bold"), (sans, 13, "bold")

        self.relics = read_relics()
        self.shop = read_shop()
        self.units = read_units()
        self.borrow = read_borrow()
        self.step = tk.IntVar(value=read_step())
        self.stop_key = read_stop_key()
        self.capturing = False
        self.exit_on, deaths = read_exit()
        self.deaths = tk.IntVar(value=deaths)

        # Section switcher
        nav = tk.Frame(self.top, bg=g.BG)
        nav.pack(fill="x", padx=20, pady=(16, 10))
        tk.Label(nav, text="Settings", font=self.f_head, bg=g.BG, fg=g.TEXT).pack(side="left", padx=(0, 16))
        self.pages, self.nav = {}, {}
        for name in ("Relics", "Shop", "Support", "Floor step", "Exit early", "Stop key"):
            c = Chip(nav, name, lambda n=name: self.show(n), self.f_btn)
            c.pack(side="left", padx=(0, 6))
            self.nav[name] = c

        bar = tk.Frame(self.top, bg=g.BG)
        bar.pack(side="bottom", fill="x", padx=20, pady=14)
        g.FlatButton(bar, "Save", self.save, g.ACCENT, "#ffffff", g.ACCENT_HI, font=self.f_btn).pack(side="left")
        g.FlatButton(bar, "Close", self.top.destroy, g.BG, g.MUTED, g.SURFACE_HI, outline=g.BORDER,
                     font=self.f_btn).pack(side="left", padx=(10, 0))
        self.status = tk.Label(bar, text="", font=self.f_small, bg=g.BG, fg=g.MUTED, anchor="w",
                               justify="left", wraplength=420)
        self.status.pack(side="left", padx=14, fill="x", expand=True)

        self.body = tk.Frame(self.top, bg=g.SURFACE, highlightthickness=1, highlightbackground=g.BORDER)
        self.body.pack(fill="both", expand=True, padx=20)
        self.pages["Relics"] = self.build_relics()
        self.pages["Shop"] = self.build_shop()
        self.pages["Support"] = self.build_support()
        self.pages["Floor step"] = self.build_step()
        self.pages["Exit early"] = self.build_exit()
        self.pages["Stop key"] = self.build_stop_key()
        self.show("Relics")

    def show(self, name):
        for n, page in self.pages.items():
            page.pack_forget()
            self.nav[n].show(n == name)
        self.pages[name].pack(fill="both", expand=True, padx=16, pady=14)

    def note(self, text, colour=None):
        self.status.config(text=text, fg=colour or g.MUTED)

    def hint(self, parent, text):
        tk.Label(parent, text=text, font=self.f_small, bg=g.SURFACE, fg=g.MUTED, anchor="w",
                 justify="left", wraplength=600).pack(fill="x", pady=(0, 10))

    # ------------------------------------------------------------ relics
    def build_relics(self):
        page = tk.Frame(self.body, bg=g.SURFACE)
        self.hint(page, "Pick order on SELECT RELIC, best first. Names are matched against the card "
                        "title (typos tolerated). If none is offered, the bot takes the middle card.")
        add = tk.Frame(page, bg=g.SURFACE)
        add.pack(side="bottom", fill="x", pady=(10, 0))
        self.relic_entry = entry(add, self.f_body)
        self.relic_entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.relic_entry.bind("<Return>", lambda _: self.relic_add())
        small_button(add, "+ Add", self.relic_add, self.f_btn).pack(side="left", padx=(8, 0))
        row = tk.Frame(page, bg=g.SURFACE)
        row.pack(fill="both", expand=True)
        frame, self.relic_lb = listbox(row, self.f_body)
        frame.pack(side="left", fill="both", expand=True)
        side = tk.Frame(row, bg=g.SURFACE)
        side.pack(side="left", fill="y", padx=(10, 0))
        for text, cmd in (("▲  Up", lambda: self.relic_move(-1)), ("▼  Down", lambda: self.relic_move(1)),
                          ("Top", lambda: self.relic_move(-10 ** 6)), ("Remove", self.relic_remove)):
            small_button(side, text, cmd, self.f_btn).pack(fill="x", pady=(0, 6))
        self.relic_fill()
        return page

    def relic_fill(self, select=None):
        self.relic_lb.delete(0, "end")
        for i, n in enumerate(self.relics, 1):
            self.relic_lb.insert("end", f"{i:>2}.  {n}")
        if select is not None:
            self.relic_lb.selection_set(select)
            self.relic_lb.see(select)

    def relic_sel(self):
        s = self.relic_lb.curselection()
        return s[0] if s else None

    def relic_add(self):
        name = " ".join(self.relic_entry.get().split())
        if not name:
            return
        if name.lower() in [n.lower() for n in self.relics]:
            self.note(f"{name} is already in the list.", g.AMBER)
            return
        i = self.relic_sel()
        at = len(self.relics) if i is None else i + 1   # below the selected one, else at the end
        self.relics.insert(at, name)
        self.relic_entry.delete(0, "end")
        self.relic_fill(at)
        self.note(f"Added {name} at #{at + 1} (not saved yet).")

    def relic_move(self, d):
        i = self.relic_sel()
        if i is None:
            return
        if abs(d) > 1:  # to the top
            self.relics.insert(0, self.relics.pop(i))
            self.relic_fill(0)
            return
        j = move(self.relics, i, d)
        if j is not None:
            self.relic_fill(j)

    def relic_remove(self):
        i = self.relic_sel()
        if i is not None:
            name = self.relics.pop(i)
            self.relic_fill(min(i, len(self.relics) - 1) if self.relics else None)
            self.note(f"Removed {name} (not saved yet).")

    # ------------------------------------------------------------ shop
    def build_shop(self):
        page = tk.Frame(self.body, bg=g.SURFACE)
        self.hint(page, "Order the Tune-up shop spends Ore in, top to bottom (Daily is never visited). "
                        "Click a menu's switch to turn it off; click a tab to turn it off; ◀ moves a tab "
                        "earlier. \"Every item maxed\" only counts what's switched on.")
        self.shop_box = tk.Frame(page, bg=g.SURFACE)
        self.shop_box.pack(fill="x")
        self.shop_draw()
        return page

    def shop_draw(self):
        for w in self.shop_box.winfo_children():
            w.destroy()
        for i, r in enumerate(self.shop):
            row = tk.Frame(self.shop_box, bg=g.SURFACE_HI, highlightthickness=1, highlightbackground=g.BORDER)
            row.pack(fill="x", pady=(0, 8))
            on = r["enabled"]
            sw = tk.Label(row, text=("◉  " if on else "○  ") + MENUS[r["menu"]], font=self.f_btn,
                          bg=g.SURFACE_HI, fg=g.TEXT if on else g.FAINT, cursor="hand2", width=14, anchor="w")
            sw.pack(side="left", padx=(12, 6), pady=10)
            sw.bind("<Button-1>", lambda _, r=r: self.shop_toggle(r))
            arrows = tk.Frame(row, bg=g.SURFACE_HI)
            arrows.pack(side="right", padx=10)
            small_button(arrows, "▲", lambda i=i: self.shop_move(i, -1), self.f_btn).pack(side="left", padx=(0, 4))
            small_button(arrows, "▼", lambda i=i: self.shop_move(i, 1), self.f_btn).pack(side="left")
            tabs = tk.Frame(row, bg=g.SURFACE_HI)
            tabs.pack(side="left")
            if not r["tabs"]:
                tk.Label(tabs, text="Funds → Training Report → Technical Report", font=self.f_small,
                         bg=g.SURFACE_HI, fg=g.MUTED if on else g.FAINT).pack(side="left")
            for k, tab in enumerate(r["tabs"]):
                if k:
                    left = tk.Label(tabs, text="◀", font=self.f_small, bg=g.SURFACE_HI, fg=g.MUTED,
                                    cursor="hand2", padx=4)
                    left.pack(side="left")
                    left.bind("<Button-1>", lambda _, r=r, k=k: self.shop_tab_left(r, k))
                chip = Chip(tabs, tab, lambda r=r, tab=tab: self.shop_tab_toggle(r, tab), self.f_small)
                chip.show(on and tab not in r["skip"])
                chip.pack(side="left")

    def shop_toggle(self, r):
        r["enabled"] = not r["enabled"]
        self.shop_draw()

    def shop_move(self, i, d):
        if move(self.shop, i, d) is not None:
            self.shop_draw()

    def shop_tab_toggle(self, r, tab):
        r["skip"] ^= {tab}
        self.shop_draw()

    def shop_tab_left(self, r, k):
        r["tabs"][k - 1], r["tabs"][k] = r["tabs"][k], r["tabs"][k - 1]
        self.shop_draw()

    # ------------------------------------------------------------ support
    def build_support(self):
        page = tk.Frame(self.body, bg=g.SURFACE)
        self.borrow_lbl = tk.Label(page, font=self.f_btn, bg=g.SURFACE, cursor="hand2", anchor="w")
        self.borrow_lbl.pack(fill="x", pady=(0, 6))
        self.borrow_lbl.bind("<Button-1>", lambda _: self.borrow_toggle())
        self.borrow_draw()
        self.hint(page, "Support units to rent after a boss, best first. The bot picks the unit's type "
                        "on \"Select type\", its attribute on \"Select attribute\", then joins it by name "
                        "(the card title) from the first 4 helpers. No match: Leave. With borrowing off, "
                        "it always presses Leave there.")
        form = tk.Frame(page, bg=g.SURFACE)
        form.pack(side="bottom", fill="x", pady=(10, 0))
        self.u_name, self.u_owner = entry(form, self.f_body, 30), entry(form, self.f_body, 18)
        self.u_rarity = Choice(form, RARITIES, self.f_small)
        self.u_type = Choice(form, TYPES, self.f_small)
        self.u_attr = Choice(form, ATTRIBUTES, self.f_small)
        for r, (label, w) in enumerate((("Name", self.u_name), ("Owner", self.u_owner), ("Rarity", self.u_rarity),
                                        ("Type", self.u_type), ("Attribute", self.u_attr))):
            tk.Label(form, text=label, font=self.f_small, bg=g.SURFACE, fg=g.MUTED).grid(
                row=r, column=0, sticky="w", padx=(0, 10), pady=3)
            w.grid(row=r, column=1, columnspan=1 if r == 1 else 2, sticky="w", pady=3,
                   ipady=3 if isinstance(w, tk.Entry) else 0)
        tk.Label(form, text="optional: empty accepts any owner", font=self.f_small, bg=g.SURFACE,
                 fg=g.FAINT).grid(row=1, column=2, sticky="w", padx=(8, 0))
        btns = tk.Frame(form, bg=g.SURFACE)
        btns.grid(row=5, column=0, columnspan=3, sticky="w", pady=(8, 0))
        small_button(btns, "+ Add as new", self.unit_add, self.f_btn).pack(side="left")
        small_button(btns, "Update selected", self.unit_update, self.f_btn).pack(side="left", padx=(8, 0))
        row = tk.Frame(page, bg=g.SURFACE)
        row.pack(fill="both", expand=True)
        frame, self.unit_lb = listbox(row, self.f_body)
        frame.pack(side="left", fill="both", expand=True)
        self.unit_lb.bind("<<ListboxSelect>>", lambda _: self.unit_load())
        side = tk.Frame(row, bg=g.SURFACE)
        side.pack(side="left", fill="y", padx=(10, 0))
        for text, cmd in (("▲  Up", lambda: self.unit_move(-1)), ("▼  Down", lambda: self.unit_move(1)),
                          ("Remove", self.unit_remove)):
            small_button(side, text, cmd, self.f_btn).pack(fill="x", pady=(0, 6))
        self.unit_fill(0 if self.units else None)
        return page

    def borrow_draw(self):
        on = self.borrow
        self.borrow_lbl.config(text=("◉  " if on else "○  ") + "Borrow a support unit after boss battles"
                               + ("" if on else "   (off: always Leave)"),
                               fg=g.TEXT if on else g.AMBER)

    def borrow_toggle(self):
        self.borrow = not self.borrow
        self.borrow_draw()

    def unit_fill(self, select=None):
        self.unit_lb.delete(0, "end")
        for i, u in enumerate(self.units, 1):
            who = f" by {u['owner']}" if u["owner"] else ""
            rar = " LR" if u["rarity"] == "LR" else ""
            self.unit_lb.insert("end", f"{i}.  {u['name']}{rar}{who}   ·  {u['type']} / {u['attribute']}")
        if select is not None and self.units:
            self.unit_lb.selection_set(select)
            self.unit_lb.see(select)
            self.unit_load()

    def unit_sel(self):
        s = self.unit_lb.curselection()
        return s[0] if s else None

    def unit_load(self):
        i = self.unit_sel()
        if i is None:
            return
        u = self.units[i]
        for w, val in ((self.u_name, u["name"]), (self.u_owner, u["owner"])):
            w.delete(0, "end")
            w.insert(0, val)
        self.u_rarity.set(u["rarity"] if u["rarity"] in RARITIES else "Any")
        self.u_type.set(u["type"] if u["type"] in TYPES else TYPES[0])
        self.u_attr.set(u["attribute"] if u["attribute"] in ATTRIBUTES else ATTRIBUTES[0])

    def unit_form(self):
        name = " ".join(self.u_name.get().split())
        if not name:
            self.note("A support unit needs a name (its card title in the helper list).", g.RED)
            return None
        return {"name": name, "owner": " ".join(self.u_owner.get().split()),
                "rarity": self.u_rarity.value, "type": self.u_type.value, "attribute": self.u_attr.value}

    def unit_add(self):
        u = self.unit_form()
        if u:
            self.units.append(u)
            self.unit_fill(len(self.units) - 1)
            self.note(f"Added {u['name']} (not saved yet).")

    def unit_update(self):
        i, u = self.unit_sel(), self.unit_form()
        if i is None:
            self.note("Select a unit in the list to update it, or use Add as new.", g.AMBER)
        elif u:
            self.units[i] = u
            self.unit_fill(i)
            self.note(f"Updated {u['name']} (not saved yet).")

    def unit_move(self, d):
        i = self.unit_sel()
        j = None if i is None else move(self.units, i, d)
        if j is not None:
            self.unit_fill(j)

    def unit_remove(self):
        i = self.unit_sel()
        if i is not None:
            self.units.pop(i)
            self.unit_fill(min(i, len(self.units) - 1) if self.units else None)

    # ------------------------------------------------------------ floor step
    def build_step(self):
        page = tk.Frame(self.body, bg=g.SURFACE)
        self.hint(page, "Once every Tune-up item that's switched on is maxed, the bot raises the Start "
                        "Area on the Maze Dive screen by this much (one arrow press per floor).")
        row = tk.Frame(page, bg=g.SURFACE)
        row.pack(anchor="w")
        tk.Label(row, text="Raise by", font=self.f_body, bg=g.SURFACE, fg=g.TEXT).pack(side="left")
        spin = tk.Spinbox(row, from_=1, to=200, textvariable=self.step, width=5, font=self.f_head,
                          bg=g.SURFACE_HI, fg=g.TEXT, buttonbackground=g.SURFACE_HI, relief="flat",
                          insertbackground=g.TEXT, highlightthickness=1, highlightbackground=g.BORDER,
                          justify="center")
        spin.pack(side="left", padx=10, ipady=2)
        tk.Label(row, text="floors", font=self.f_body, bg=g.SURFACE, fg=g.TEXT).pack(side="left")
        return page

    # ------------------------------------------------------------ exit early
    def build_exit(self):
        page = tk.Frame(self.body, bg=g.SURFACE)
        self.exit_lbl = tk.Label(page, font=self.f_btn, bg=g.SURFACE, cursor="hand2", anchor="w")
        self.exit_lbl.pack(fill="x", pady=(0, 6))
        self.exit_lbl.bind("<Button-1>", lambda _: self.exit_toggle())
        self.hint(page, "On Select Route, the bot ends the run early (Suspend, then End Dive) once this "
                        "many allies have died in it, counted from the most characters seen in the run "
                        "(a support unit joining doesn't count as a revival). Off: it never exits early.")
        row = tk.Frame(page, bg=g.SURFACE)
        row.pack(anchor="w")
        tk.Label(row, text="Exit after", font=self.f_body, bg=g.SURFACE, fg=g.TEXT).pack(side="left")
        self.deaths_spin = tk.Spinbox(row, from_=1, to=4, textvariable=self.deaths, width=4, font=self.f_head,
                                      bg=g.SURFACE_HI, fg=g.TEXT, buttonbackground=g.SURFACE_HI, relief="flat",
                                      insertbackground=g.TEXT, highlightthickness=1,
                                      highlightbackground=g.BORDER, justify="center",
                                      disabledbackground=g.SURFACE, disabledforeground=g.FAINT)
        self.deaths_spin.pack(side="left", padx=10, ipady=2)
        tk.Label(row, text="ally deaths", font=self.f_body, bg=g.SURFACE, fg=g.TEXT).pack(side="left")
        self.exit_draw()
        return page

    def exit_draw(self):
        on = self.exit_on
        self.exit_lbl.config(text=("◉  " if on else "○  ") + "Exit a run early when allies die"
                             + ("" if on else "   (off: never)"), fg=g.TEXT if on else g.AMBER)
        self.deaths_spin.config(state="normal" if on else "disabled")

    def exit_toggle(self):
        self.exit_on = not self.exit_on
        self.exit_draw()

    # ------------------------------------------------------------ stop key
    def build_stop_key(self):
        from .keys import ALLOWED_TEXT
        page = tk.Frame(self.body, bg=g.SURFACE)
        self.hint(page, "Press this key to stop the bot: while the game is the active window, or while "
                        "this R.A.M.I. window is. It works like the Stop button (the bot finishes its "
                        f"current step). Allowed: {ALLOWED_TEXT}.")
        row = tk.Frame(page, bg=g.SURFACE)
        row.pack(anchor="w")
        tk.Label(row, text="Stop key", font=self.f_body, bg=g.SURFACE, fg=g.TEXT).pack(side="left")
        self.key_lbl = tk.Label(row, font=self.f_head, bg=g.SURFACE_HI, fg=g.TEXT, width=12, pady=4,
                                highlightthickness=1, highlightbackground=g.BORDER)
        self.key_lbl.pack(side="left", padx=10)
        self.key_btn = small_button(row, "Change…", self.key_capture, self.f_btn)
        self.key_btn.pack(side="left")
        self.key_draw()
        return page

    def key_draw(self):
        from .keys import label
        if self.capturing:
            self.key_lbl.config(text="press a key…", fg=g.AMBER)
            self.key_btn.config(text="Cancel")
        else:
            self.key_lbl.config(text=label(self.stop_key), fg=g.TEXT)
            self.key_btn.config(text="Change…")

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
        if event.keysym in ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
                            "Super_L", "Super_R", "Caps_Lock", "Num_Lock"):
            return "break"  # wait for the real key
        key = normalise(event.keysym)
        if not key:
            self.note(f"{event.keysym} can't be the stop key. Use {ALLOWED_TEXT}.", g.RED)
            return "break"
        self.stop_key = key
        self.capturing = False
        self.top.unbind("<KeyPress>")
        self.key_draw()
        self.note(f"Stop key: {label(key)} (not saved yet).", g.MUTED)
        return "break"

    # ------------------------------------------------------------ save
    def save(self):
        try:
            step = int(self.step.get())
        except (tk.TclError, ValueError):
            step = 0
        if not 1 <= step <= 200:
            self.show("Floor step")
            self.note("Floor step must be a whole number from 1 to 200.", g.RED)
            return
        try:
            deaths = int(self.deaths.get())
        except (tk.TclError, ValueError):
            deaths = 0
        if not 1 <= deaths <= 4:
            self.show("Exit early")
            self.note("Deaths must be a whole number from 1 to 4.", g.RED)
            return
        if not self.relics:
            self.show("Relics")
            self.note("Keep at least one relic in the list.", g.RED)
            return
        write_relics(self.relics)
        write_shop(self.shop)
        write_units(self.units, self.borrow)
        write_step(step)
        write_exit(self.exit_on, deaths)
        write_stop_key(self.stop_key)
        self.app.bind_stop_key()
        try:  # the bot checks these the same way when it starts
            from .bot import load_config
            load_config()
        except Exception as err:
            self.note(f"Saved, but the bot would refuse it: {err}", g.RED)
            return
        running = self.app.proc and self.app.proc.poll() is None
        self.note("Saved. " + ("Stop and Start the bot to use the new settings."
                               if running else "The bot uses them from the next Start."), g.GREEN)
