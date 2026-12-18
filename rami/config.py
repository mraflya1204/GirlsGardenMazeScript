"""Reading and writing the files in config/, for the window (no Tk here).

  relic_priority.yaml   priority: relic names, best first
  shop_priority.yaml    order: menus, their tabs (or mining items), what's skipped
  support.yaml          borrow, units to rent
  route_priority.yaml   enabled, order: relic icons that break ties between routes
  settings.yaml         area_step, exit_early, exit_after_deaths, stop_key, log_keep, input_mode,
                        story_attempts, sim_attempts, sim_all_attributes

Each file keeps its explanatory comments at the top when it is rewritten, and settings.yaml
keeps every line it isn't asked to change.

The R.A.M.I. window calls this through the bot program, as JSON:
  rami-bot config get          print every setting
  rami-bot config set          read settings from stdin (any subset of `get`), write them
From source: python -m rami config get|set
"""
import json
import re
import sys

import yaml

from . import sessions
from .keys import normalise
from .paths import CONFIG_DIR as CONFIG

MENUS = {"type_gear": "Type Gear", "artifacts": "Artifacts", "mining": "Mining"}
TABS = ("Physical", "EN", "Agile")
MINING_ITEMS = ("Funds", "Training Report", "Technical Report")
TYPES = ("Physical", "EN", "Agile")
ATTRIBUTES = ("Cute", "Aggressive", "Smart", "Shy")
RARITIES = ("LR", "Any")
# The relic icons under a battle on the route map, in the default order (best first)
RELIC_ICONS = ("Jewel", "Skull", "Boots", "Heart", "Sword", "Flash", "Shield")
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


def _settings():
    return yaml.safe_load((CONFIG / "settings.yaml").read_text(encoding="utf-8")) or {}


def read_relics():
    return list(yaml.safe_load((CONFIG / "relic_priority.yaml").read_text(encoding="utf-8"))["priority"] or [])


def write_relics(names):
    path = CONFIG / "relic_priority.yaml"
    path.write_text(header(path) + "priority:\n" + "".join(f"  - {q(n)}\n" for n in names), encoding="utf-8")


def read_shop():
    """Rows in visiting order: menu, enabled, tabs (all three, in order), skip (a set), and for
    mining items (all three, in order) and skip_items."""
    order = yaml.safe_load((CONFIG / "shop_priority.yaml").read_text(encoding="utf-8"))["order"] or []
    rows = []
    for step in order:
        menu = step["menu"]
        tabs = list(step.get("tabs") or [])
        items = list(step.get("items") or [])
        rows.append({"menu": menu, "enabled": step.get("enabled", True) is not False,
                     "tabs": tabs + [t for t in TABS if t not in tabs] if menu != "mining" else [],
                     "skip": set(step.get("skip_tabs") or []),
                     "items": items + [i for i in MINING_ITEMS if i not in items] if menu == "mining" else [],
                     "skip_items": list(step.get("skip_items") or [])})
    for menu in MENUS:  # a menu missing from the file is shown, switched off
        if menu not in [r["menu"] for r in rows]:
            rows.append({"menu": menu, "enabled": False,
                         "tabs": list(TABS) if menu != "mining" else [], "skip": set(),
                         "items": list(MINING_ITEMS) if menu == "mining" else [], "skip_items": []})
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
        items = r.get("items") or []
        if items and list(items) != list(MINING_ITEMS):  # the usual order needs no line
            out.append(f"    items: [{', '.join(items)}]")
        skip_items = [i for i in (items or MINING_ITEMS) if i in (r.get("skip_items") or [])]
        if skip_items:
            out.append(f"    skip_items: [{', '.join(skip_items)}]")
        if not r["enabled"]:
            out.append("    enabled: false")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


ROUTE_HEADER = """\
# Route rewards: the relic icons shown under each battle on the Select Route screen.
# The route type always comes first (the crystal Event, then Risky Battle, then Battle).
# Between routes of the same type, the one with more of the first icon below wins; if they
# have as many, the second icon decides, and so on. So 2 Jewels beat 1 Jewel and anything else.
# enabled: false keeps the game's highlighted route (or the top one) instead.
"""


def read_route():
    """{"enabled", "order"}: every icon once, best first (missing file or icons: the defaults)."""
    path = CONFIG / "route_priority.yaml"
    data = (yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None) or {}
    order = [n for n in dict.fromkeys(str(x).capitalize() for x in (data.get("order") or [])) if n in RELIC_ICONS]
    return {"enabled": data.get("enabled", True) is not False,
            "order": order + [n for n in RELIC_ICONS if n not in order]}


def write_route(enabled, order):
    path = CONFIG / "route_priority.yaml"
    head = header(path) if path.exists() else ROUTE_HEADER
    path.write_text(head + f"enabled: {'true' if enabled else 'false'}\norder: [{', '.join(order)}]\n",
                    encoding="utf-8")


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
    return int(_settings().get("area_step", 20))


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
    s = _settings()
    return s.get("exit_early", True) is not False, int(s.get("exit_after_deaths", 1))


def read_stop_key():
    return normalise(_settings().get("stop_key", "End")) or "End"


def write_stop_key(key):
    write_setting("stop_key", key, "press while the game (or R.A.M.I.) is focused to stop the bot")


def read_keep():
    return sessions.keep_count(_settings())


def write_keep(n):
    write_setting("log_keep", n, "session log files to keep in logs/ (older ones are deleted)")


def write_exit(on, deaths):
    write_setting("exit_early", "true" if on else "false",
                  "suspend the run (Suspend -> End Dive) once too many allies have died")
    write_setting("exit_after_deaths", deaths, "...this many (1 = at the first death)")


def read_mode():
    return "cursor" if str(_settings().get("input_mode", "automatic")).lower() == "cursor" else "automatic"


def write_mode(mode):
    write_setting("input_mode", mode, "cursor: the bot moves your mouse | automatic: touch, your mouse stays free")


# ---------------------------------------------------------------- JSON, for the window
def get_all():
    on, deaths = read_exit()
    return {
        "relics": read_relics(),
        "known_relics": KNOWN_RELICS,
        "shop": [{**r, "skip": [t for t in r["tabs"] if t in r["skip"]]} for r in read_shop()],
        "route": read_route(),
        "borrow": read_borrow(),
        "units": read_units(),
        "area_step": read_step(),
        "exit_early": on,
        "exit_after_deaths": deaths,
        "stop_key": read_stop_key(),
        "log_keep": read_keep(),
        "input_mode": read_mode(),
        "check_updates": _settings().get("check_updates", True) is not False,
        "story_attempts": int(_settings().get("story_attempts", 10)),
        "sim_attempts": int(_settings().get("sim_attempts", 5)),
        "sim_all_attributes": _settings().get("sim_all_attributes", True) is not False,
    }


def _int(data, key, low, high):
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{key} must be a whole number from {low} to {high}")
    return value


def set_all(data):
    """Write the settings given (any subset of get_all). Everything is checked before
    anything is written, so a bad value changes nothing."""
    writes = []
    if "relics" in data:
        names = [str(n).strip() for n in data["relics"]]
        if any(not n for n in names):
            raise ValueError("a relic name is empty")
        if len({n.lower() for n in names}) != len(names):
            raise ValueError("a relic is in the list twice")
        writes.append(lambda: write_relics(names))
    if "shop" in data:
        rows = []
        for r in data["shop"]:
            menu = r.get("menu")
            if menu not in MENUS:
                raise ValueError(f"unknown shop menu {menu!r}")
            tabs = list(r.get("tabs") or []) if menu != "mining" else []
            items = list(r.get("items") or []) if menu == "mining" else []
            if menu != "mining" and sorted(tabs) != sorted(TABS):
                raise ValueError(f"{MENUS[menu]} needs each of {', '.join(TABS)} once")
            if menu == "mining" and items and sorted(items) != sorted(MINING_ITEMS):
                raise ValueError(f"Mining needs each of {', '.join(MINING_ITEMS)} once")
            rows.append({"menu": menu, "enabled": bool(r.get("enabled", True)), "tabs": tabs,
                         "skip": set(r.get("skip") or []) & set(TABS),
                         "items": items, "skip_items": [i for i in (r.get("skip_items") or []) if i in MINING_ITEMS]})
        if sorted(r["menu"] for r in rows) != sorted(MENUS):
            raise ValueError("the shop needs each menu once")
        writes.append(lambda: write_shop(rows))
    if "route" in data:
        r = data["route"] or {}
        order = [str(n) for n in (r.get("order") or [])]
        if sorted(order) != sorted(RELIC_ICONS):
            raise ValueError(f"the route icons need each of {', '.join(RELIC_ICONS)} once")
        enabled = bool(r.get("enabled", True))
        writes.append(lambda: write_route(enabled, order))
    if "units" in data or "borrow" in data:
        units = data["units"] if "units" in data else read_units()
        borrow = bool(data["borrow"]) if "borrow" in data else read_borrow()
        clean = []
        for u in units:
            name = str(u.get("name") or "").strip()
            if not name:
                raise ValueError("a support unit has no name")
            if u.get("type") not in TYPES or u.get("attribute") not in ATTRIBUTES or u.get("rarity") not in RARITIES:
                raise ValueError(f"{name}: type, attribute or rarity isn't one the game has")
            clean.append({"name": name, "owner": str(u.get("owner") or "").strip(), "rarity": u["rarity"],
                          "type": u["type"], "attribute": u["attribute"]})
        writes.append(lambda: write_units(clean, borrow))
    if "area_step" in data:
        step = _int(data, "area_step", 1, 200)
        writes.append(lambda: write_step(step))
    if "exit_early" in data or "exit_after_deaths" in data:
        cur_on, cur_deaths = read_exit()
        on = bool(data.get("exit_early", cur_on))
        deaths = _int(data, "exit_after_deaths", 1, 4) if "exit_after_deaths" in data else cur_deaths
        writes.append(lambda: write_exit(on, deaths))
    if "stop_key" in data:
        key = normalise(data["stop_key"])
        if not key:
            raise ValueError(f"{data['stop_key']!r} can't be the stop key")
        writes.append(lambda: write_stop_key(key))
    if "log_keep" in data:
        keep = _int(data, "log_keep", 1, 1000)
        writes.append(lambda: write_keep(keep))
    if "story_attempts" in data:
        tries = _int(data, "story_attempts", 1, 999)
        writes.append(lambda: write_setting("story_attempts", tries,
                                            "Story: stop after losing one battle this many times in a row"))
    if "sim_attempts" in data:
        sim_tries = _int(data, "sim_attempts", 1, 10)
        writes.append(lambda: write_setting("sim_attempts", sim_tries,
                                            "Simulation: move on after losing one stage this many times in a row"))
    if "sim_all_attributes" in data:
        if not isinstance(data["sim_all_attributes"], bool):
            raise ValueError("sim_all_attributes is true or false")
        play_all = "true" if data["sim_all_attributes"] else "false"
        writes.append(lambda: write_setting("sim_all_attributes", play_all,
                                            "Simulation: also play All Attributes (false: only the elemental ones)"))
    if "input_mode" in data:
        mode = data["input_mode"]
        if mode not in ("automatic", "cursor"):
            raise ValueError("input_mode is automatic or cursor")
        writes.append(lambda: write_mode(mode))
    for write in writes:
        write()


def cli(args):
    """`config get` / `config set` (JSON on stdin). Prints JSON; exit code 1 on an error."""
    out = sys.stdout
    if hasattr(out, "reconfigure"):
        out.reconfigure(encoding="utf-8")
    try:
        if args == ["get"]:
            result = get_all()
        elif args == ["set"]:
            set_all(json.loads(sys.stdin.buffer.read().decode("utf-8")))
            result = {"ok": True}
        else:
            raise ValueError("use: config get | config set (JSON on stdin)")
    except Exception as err:
        out.write(json.dumps({"error": str(err)}) + "\n")
        return 1
    out.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0
