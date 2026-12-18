"""The Maze Dive loop: recognise the current screen and do what the rules say."""
import difflib
import logging
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import yaml

from . import humanize as hz
from . import vision as v
from .config import read_route
from .simulation import SIM_FORBIDDEN, SIM_NAMES, SimulationMixin
from .story import STORY_FORBIDDEN, STORY_NAMES, StoryMixin
from .game import REF_H, Game, GameNotFound, StopKey

from .paths import APP_DIR as ROOT, CONFIG_DIR, PREVIEW_DIR, STOP_FILE, UNKNOWN_DIR  # noqa: E402

STOP_SCRIPT = "stop.bat" if sys.platform == "win32" else "stop.sh"
log = logging.getLogger("rami")


class ScreenChanged(Exception):
    """A click was cancelled because the screen changed just before the press; the main
    loop simply looks again."""


class Stop(Exception):
    """Raised to end the bot. `screenshot` says whether to save the current screen."""

    def __init__(self, reason, screenshot=False):
        super().__init__(reason)
        self.screenshot = screenshot


# ---------------------------------------------------------------- screen recognition
# (screen name, template that identifies it, where to look for it)
PREPARE_REGION = (1480, 760, 440, 130)   # Prepare, on the Maze Dive menu

SCREENS = [
    ("battle", "hud_battle_turn", (1300, 0, 620, 80)),
    # Not the big VICTORY title: the MVP's artwork (e.g. a mech) can cover it.
    ("victory", "btn_battle_report", (300, 840, 560, 162)),
    ("select_relic", "title_select_relic", (650, 0, 620, 110)),
    ("select_route", "title_select_route", (650, 0, 620, 110)),
    ("search_results", "title_search_results", (550, 20, 820, 120)),
    ("shop", "title_tune_up", (100, 0, 320, 100)),
    ("maze_dive", "title_maze_dive", (100, 0, 320, 100)),
    ("quest_prep", "title_quest_preparation", (100, 0, 460, 100)),
    ("loading", "sys_loading", (760, 300, 400, 400)),  # "ZG" logo, as the JP tool's Sys_Loading
    ("support_select", "title_support_select", (850, 200, 680, 130)),     # Physical / EN / Agile
    ("support_select", "title_support_attribute", (820, 200, 740, 130)), # Cute / Aggressive / …
    ("select_helper", "title_select_helper", (100, 0, 400, 100)),
    ("mid_shop", "title_mid_shop", (60, 640, 480, 150)),  # "Choose a Relic to purchase for Ore"
    ("helper_list", "btn_join", (580, 140, 1300, 740)),   # helper cards with Join buttons
    # An event's outcome ("We find 1 Relic…") with Next: the striped right end of its blue
    # title bar, the same whatever the event's name.
    ("event_result", "title_event_result", (1200, 240, 720, 160)),
]

# Dialogs drawn over another screen; checked before SCREENS.
OVERLAYS = [
    # "Under Maintenance": nothing to do until it ends, so the bot shuts down
    ("maintenance", "title_maintenance", (0, 60, 1920, 360)),
    # DEFEAT shares Battle Report + Next with VICTORY, so it must be told apart first.
    ("defeat", "title_defeat", (200, 0, 1520, 300)),
    ("exit_dialog", "title_exit_dialog", (600, 320, 720, 110)),  # after Suspend: "Please choose how to exit."
    # After Done in the Tune-up shop with Ore left: "Quit with Tatsumiya Ore remaining?"
    ("quit_ore_dialog", "title_quit_with_ore", (600, 410, 720, 130)),
    # A sale pop-up ("Flash Relay Sale"…) over the lobby, with a big white X at the top right
    ("sale_popup", "btn_popup_x", (1700, 0, 220, 130)),
]

# "Select type for Support" cards (after a boss battle that isn't the last)
SUPPORT_TITLE_ROW = (620, 375, 1140, 55)   # where the card titles (PHYSICAL TYPE, CUTE, …) are
SUPPORT_CARD_FROM_TITLE = (90, 150)         # title's top-left -> a safe point inside its card

# Helper list (cards with Join), relative to each Join button's centre
HELPER_VIEW = (580, 140, 1300, 740)
HELPER_VIEW_TOP = 150                       # a card's title must be below this to be read
HELPER_TITLE = (-465, -192, 630, 46)
HELPER_OWNER = (-150, -124, 300, 40)
HELPER_BADGE = (-460, -60, 110, 110)

# "Select Helper" formation screen (after Join)
FORMATION_REGION = (100, 575, 870, 290)     # the 6 slots, front row then back row
FORMATION_SLOTS = [(108, 580), (396, 580), (684, 580), (108, 724), (396, 724), (684, 724)]  # top-left of each
HELPER_LIST_REGION = (1000, 280, 900, 600)  # unit cards on the right
SUPPORT_CARD_OFFSET = (47, 52)              # ribbon match centre -> card centre

# Places the bot must never click on a given screen (x, y, w, h): premium-currency "+",
# home/mail/menu, and the bottom navigation bar with Shop and Recruit.
TOP_BAR = (1030, 0, 890, 100)
BOTTOM_NAV = (620, 870, 1300, 132)
FORBIDDEN = {
    "maze_dive": [TOP_BAR, BOTTOM_NAV],
    "quest_prep": [TOP_BAR],
    "popup": [TOP_BAR],
}
VERIFY_ALSO = {"story_choice": {"story_scene"}}   # what the screen may look like under the pointer

for _screen, _rects in STORY_FORBIDDEN.items():   # Story's screens (rami/story.py)
    FORBIDDEN[_screen] = list(dict.fromkeys(FORBIDDEN.get(_screen, []) + _rects))
for _screen, _rects in SIM_FORBIDDEN.items():     # Battle Simulation's (rami/simulation.py)
    FORBIDDEN[_screen] = list(dict.fromkeys(FORBIDDEN.get(_screen, []) + _rects))

# Battle HUD
SKIP_REGION = (1700, 55, 220, 80)
SKIP_BTN = (1809, 93)
SPEED_REGION = (1480, 55, 150, 80)
SPEED_BTN = (1553, 93)
SPEED_LABEL = (1505, 70, 100, 46)   # the "x1" / "x2" / "x3" text on the speed button


def speed_label_mask(img):
    """The white label only: the button is see-through, so the battle background shows through it."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return ((hsv[..., 2] > 215) & (hsv[..., 1] < 60)).astype(np.uint8) * 255


def battle_speed(img):
    """3 when the button shows x3; 1 or 2 when it reads x1 / x2; None when unsure (then don't press)."""
    tmpl = speed_label_mask(v.template("btn_speed_x3"))
    hay = speed_label_mask(v.crop(img, SPEED_REGION))
    if np.nan_to_num(cv2.matchTemplate(hay, tmpl, cv2.TM_CCOEFF_NORMED)).max() >= 0.8:
        return 3
    m = re.search(r"[xX×]\s*([123])", v.ocr(img, SPEED_LABEL, whitelist="xX123"))
    return int(m.group(1)) if m else None

# Relic cards: title text region and where to click each card
RELIC_TITLES = [(290, 200, 440, 45), (792, 200, 440, 45), (1293, 200, 440, 45)]
RELIC_CLICK = [(460, 340), (963, 340), (1465, 340)]

# Party check on the route screen: fewer characters than this left of Info -> Suspend
CHARA_BAR_REGION = (430, 880, 760, 110)
# Sale pop-up: the column of item buttons (Free / Purchase), where lit ones are looked for
SALE_BTN_X0, SALE_BTN_X1, SALE_BTN_Y0, SALE_BTN_Y1 = 1170, 1410, 300, 850

SHOP_FADE_GRACE = 20  # s after leaving the shop in which a shop picture is probably its fade-out

SMALL_WINDOW = 960  # game windows narrower than this get a warning (tested: 800 wide misreads)

MIN_PARTY = 5                             # a full party; deaths are counted from the most seen

# Route map: the ▼SELECT▼ marker sits above the column of nodes you can choose now
ROUTE_MAP_REGION = (100, 80, 1220, 720)
ROUTE_PANEL_REGION = (1350, 130, 480, 80)   # title of the info panel for the highlighted node
ROUTE_PANEL_BATTLE_REGION = (1390, 135, 200, 65)  # tight: "BATTLE" must start the title
ROUTE_COLUMN_HALF_WIDTH = 150

# Shop
ORE_REGION = (1660, 55, 170, 50)
MENU = {"daily": (115, 322), "type_gear": (115, 441), "mining": (115, 560), "artifacts": (115, 679)}
MENUS_SHOWN = {"daily": "Daily", "type_gear": "Type Gear", "mining": "Mining", "artifacts": "Artifacts"}
TYPE_TABS = {"Physical": (412, "gear_tab_physical_active"),   # same tabs in Type Gear and Artifacts
             "EN": (625, "gear_tab_en_active"),
             "Agile": (838, "gear_tab_agile_active")}
MENU_SLOTS = {"type_gear": 4, "artifacts": 5, "mining": 3}      # items per tab
MINING_ITEMS = ("Funds", "Training Report", "Technical Report")  # Mining's items, in slot order
TAB_Y = 173
AREA_DIGITS = (1300, 290, 440, 140)       # Maze Dive "START AREA 010"
AREA_RIGHT = (1812, 352)                  # right arrow: +1 per press
AREA_STEP = 20                            # default; config/settings.yaml area_step overrides
MULTIPLIER_VALUE = (1665, 157, 100, 40)   # "x1" / "x10" / "MAX"
MULTIPLIER_REGION = (1650, 145, 150, 60)  # where the MAX label picture is looked for
MULTIPLIER_BTN = (1793, 176)              # the cycle button right of the value
SLOTS = [(896, 329), (1621, 329), (896, 513), (1621, 513), (896, 697), (1621, 697)]
PREVIEW_SETTLE = 1.5                       # s after a screen appears: its settled picture
PREVIEW_EVERY = 10.0                       # s between pictures of the same screen
PREVIEW_WIDTH = 960
FINAL_TOTAL_REGION = (760, 490, 390, 85)  # right-aligned number: room for 5 digits, clear of "Final Total"


def slot_btn_region(i):
    cx, cy = SLOTS[i]
    return (cx - 140, cy - 48, 280, 96)


def slot_label_region(i):  # the "Purchase" label, top part of a Daily button
    cx, cy = SLOTS[i]
    return (cx - 135, cy - 42, 270, 40)


def slot_lv_region(i):
    cx, cy = SLOTS[i]
    return (505 if cx < 1000 else 1230, cy - 50, 230, 36)


def inside(pt, rect):
    x, y, w, h = rect
    return x <= pt[0] < x + w and y <= pt[1] < y + h


def input_mode(settings) -> str:
    """How the bot presses: "automatic" (touch; the mouse is left free; the default, with the
    mouse cursor as fallback when touch can't work) or "cursor" (moves the mouse)."""
    return "cursor" if str(settings.get("input_mode", "automatic")).strip().lower() == "cursor" else "automatic"


def looks_loading(img):
    """The loading screen even while its logo fades out: near-white all around, and the only
    colour a blue (or faded blue) mark in the middle, or nothing at all between fades. The
    120 s loading watchdog still applies."""
    hsv = cv2.cvtColor(cv2.resize(img, (192, 100)), cv2.COLOR_BGR2HSV)
    centre = np.zeros(hsv.shape[:2], bool)
    centre[30:70, 76:116] = True
    centre[38:62, 180:] = True   # the publisher's badge at the right edge
    white = (hsv[..., 1] < 25) & (hsv[..., 2] > 235)
    if white[~centre].mean() < 0.97:
        return False
    mid = hsv[30:70, 76:116]
    marked = mid[..., 1] >= 25
    return not marked.any() or bool(((mid[..., 0] >= 95) & (mid[..., 0] <= 115))[marked].mean() > 0.8)


class Bot(StoryMixin, SimulationMixin):
    def __init__(self, settings: dict, relic_priority: list[str], support_priority: list[str],
                 helper_priority: list[dict], dry_run=False, story=False, simulation=False):
        self.s = settings
        self.story = story   # Story (Main Quest) instead of Maze Dive: rami/story.py
        self.story_setup()
        self.sim = simulation   # Battle Simulation: rami/simulation.py
        self.sim_setup()
        self.relics = relic_priority
        self.supports = support_priority
        self.helpers = helper_priority
        self.dry = dry_run
        self.game = Game(settings["window_title"], settings.get("x_display", ":0"),
                         fit_window=settings.get("fit_game_window", True),
                         input_mode=input_mode(settings))
        self.runs = 0
        self.ore_log = []
        self.last_img = None
        self.warned_small = False
        self.stop_key = None
        self.helper_placed_at = 0.0
        self.party_peak = 0  # most characters seen in this run (deaths = peak - now)
        self.raise_area = False   # set when every Tune-up item was maxed
        self.relic_wait_since = time.time()
        self.not_maxed = False
        self.last_action = (None, 0.0)
        self.last_press = (None, 0.0, 0)
        self.shop_left_at = 0.0           # when Done / OK last took the bot out of the shop   # (screen, label), when, how many presses in a row
        self.screen_names = {n for n, _, _ in SCREENS} | {n for n, _, _ in OVERLAYS} | {"event_choice"} | STORY_NAMES | SIM_NAMES
        # per-battle state
        self.speed_clicks = 0
        self.last_speed_click = 0.0
        self.end_reason = None  # why run() ended (the session log's footer)

    # ------------------------------------------------------------ basics
    def check_stop(self):
        if STOP_FILE.exists():
            try:  # the window writes why ("app closed"); stop.sh / Stop leave it empty
                why = STOP_FILE.read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                why = ""
            STOP_FILE.unlink(missing_ok=True)
            raise Stop(why or "stop requested (Stop button or stop.sh)")
        if self.stop_key and self.stop_key.pressed.is_set():
            raise Stop(f"{self.stop_key.key} key pressed")

    def save_preview(self, screen, img, now, changed):
        """The window shows what the game looks like: preview/<screen>.jpg, a reduced copy,
        taken when the screen appears (some are left within a second), again PREVIEW_SETTLE s
        later once it has settled, then every PREVIEW_EVERY s while it stays. Written to a temporary file and renamed, so the window
        never reads half a picture. Never logs, never stops the bot."""
        if changed:
            self.preview_due = now
        if not screen or now < getattr(self, "preview_due", 0):
            return
        self.preview_due = now + (PREVIEW_SETTLE if changed else PREVIEW_EVERY)
        try:
            PREVIEW_DIR.mkdir(exist_ok=True)
            h, w = img.shape[:2]
            small = cv2.resize(img, (PREVIEW_WIDTH, round(h * PREVIEW_WIDTH / w)), interpolation=cv2.INTER_AREA)
            ok, data = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 82])
            if ok:
                tmp = PREVIEW_DIR / f"{screen}.jpg.tmp"
                tmp.write_bytes(data.tobytes())
                os.replace(tmp, PREVIEW_DIR / f"{screen}.jpg")
        except Exception:
            pass

    def look(self):
        """Capture the game. If the window vanishes (restart, crash), keep looking for it
        for a while before giving up."""
        self.check_stop()
        deadline = time.time() + self.s.get("window_lost_timeout", 60)
        warned = False
        while True:
            try:
                self.last_img = self.game.capture()
                width = getattr(self.game, "source_width", None)
                v.set_source_width(width)
                if width and width < SMALL_WINDOW and not self.warned_small:
                    self.warned_small = True
                    log.info("the game window is only %d px wide: below %d the bot misreads things "
                             "(e.g. the party size). Make the game window bigger if you can.",
                             width, SMALL_WINDOW)
                return self.last_img
            except Exception as err:
                why = ("the game window isn't visible — minimised or on another desktop?"
                       if "BadMatch" in repr(err) else f"can't capture the game window ({err})")
                if time.time() > deadline:
                    raise GameNotFound(why)
                if not warned:
                    log.info("%s — waiting for it", why)
                    warned = True
                self.wait(2.0)
                try:
                    self.game.find_window()
                except GameNotFound:
                    pass

    def wait(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            self.check_stop()
            time.sleep(min(0.2, max(0.0, end - time.time())))

    def click(self, pt, screen, label):
        for rect in FORBIDDEN.get(screen, []):
            if inside(pt, rect):
                raise Stop(f"refused to click {label} at {pt}: protected area on {screen}", True)
        if self.dry:
            log.info("[dry-run] would click %s at %s", label, pt)
            return
        # Land around the button's centre like a finger does. If this button was just pressed
        # and is being pressed again, the last press didn't take: aim closer to the centre.
        now = time.time()
        last_key, last_at, tries = self.last_press
        tries = tries + 1 if last_key == (screen, label) and now - last_at < 30 else 1
        self.last_press = ((screen, label), now, tries)
        x, y = hz.spot(*pt, hz.spread_for(tries))
        at = (min(max(round(x), 0), 1919), min(max(round(y), 0), REF_H - 1))
        if any(inside(at, rect) for rect in FORBIDDEN.get(screen, [])):
            at = pt  # never let the spread reach a protected area
        log.info("click %s at %s%s", label, pt,
                 f" (pressed {at}{', try %d' % tries if tries > 1 else ''})" if at != pt or tries > 1 else "")
        pt = at
        # Right before pressing, make sure the game still shows the screen this click is for:
        # a click meant for one screen must never land on the next one.
        verify = None
        if screen in self.screen_names:
            # Hovering can change how a button looks: a highlighted choice no longer reads as a
            # choice, but the cutscene behind it is the same screen.
            same = {screen} | VERIFY_ALSO.get(screen, set())
            verify = lambda: self.identify(self.game.capture()) in same
        # Only press when the game itself is under the pointer; if another window covers it,
        # pause until it's uncovered rather than clicking that window.
        deadline = time.time() + self.s.get("covered_timeout", 120)
        warned = False
        while True:
            pressed = self.game.click(*pt, verify=verify)
            if pressed is None:
                log.info("screen changed before the click — cancelled")
                raise ScreenChanged()
            if pressed:
                break
            if not warned:
                log.info("PAUSED: another window is covering the game — bring the game to the front to continue")
                warned = True
            if time.time() > deadline:
                raise Stop("the game stayed covered by another window")
            self.wait(1.0)
        if warned:
            log.info("resumed")
        self.last_action = (screen, time.time())
        self.wait(self.s["after_click_wait"])

    @staticmethod
    def event_options(img):
        """An event's choice buttons ("Take it", "Leave", …): each has a small SELECT label at
        its bottom-right. Two or more stacked straight above each other = an event choice
        (single labels elsewhere, e.g. the route panel, or side by side on relic cards, don't
        count). Their label positions, top first; [] if this isn't an event choice."""
        found = v.find_all(img, "event_option_select", (0, 0, img.shape[1], img.shape[0]), 0.85)
        for x, _ in found:
            col = sorted((p for p in found if abs(p[0] - x) <= 10), key=lambda p: p[1])
            if len(col) >= 2 and all(b[1] - a[1] >= 60 for a, b in zip(col, col[1:])):
                return col
        return []

    def identify(self, img):
        if self.sim:
            return self.identify_sim(img)
        if self.story:
            return self.identify_story(img)
        if self.event_options(img):
            return "event_choice"
        # Dialogs first: the screen dimmed behind them still matches its own title.
        for name, tpl, region in OVERLAYS:
            if v.match(img, tpl, region)[0] >= 0.8:
                return name
        best, best_score = None, 0.0
        for name, tpl, region in SCREENS:
            score, _ = v.match(img, tpl, region)
            if score > best_score:
                best, best_score = name, score
        if best == "shop" and best_score >= 0.8 and v.find(img, "btn_prepare", PREPARE_REGION, 0.8):
            # After the shop's Done the Maze Dive menu can keep the "Tune-up" header: the
            # Prepare button (never in the shop) says which screen it really is.
            return "maze_dive"
        return best if best_score >= 0.8 else None

    @staticmethod
    def is_server_reset_hang(img):
        """The bare cave background with no UI at all: the game hung on a server reset."""
        ref = v.template("screen_server_reset_small")
        ref = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY) if ref.ndim == 3 else ref
        small = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (96, 50), interpolation=cv2.INTER_AREA)
        return float(np.abs(small.astype(np.int16) - ref.astype(np.int16)).mean()) < 8

    def save_screenshot(self, reason):
        if self.last_img is None:
            return None
        UNKNOWN_DIR.mkdir(exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "-", reason.lower()).strip("-")[:40]
        path = UNKNOWN_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{slug}.png"
        cv2.imwrite(str(path), self.last_img)
        return path

    def close_notice(self, img):
        """A notice such as "Daily Exchange Refreshed": press its Close/OK button.
        Returns True if one was closed."""
        words = v.words_on_screen(img)
        notice = v.word_matches(words, "refreshed", 0.8)
        if not notice:
            return False
        nx, ny = notice[0]
        # The button sits under the message. Read the whole screen first, then each
        # button-shaped box there, then the area with button borders erased (dark, then light text).
        area = (200, ny + 15, 1520, min(400, REF_H - ny - 15))
        found = []
        sources = (lambda: words, lambda: v.button_words(img, area),
                   lambda: v.words_in_area(img, area),
                   lambda: v.words_in_area(255 - img, area))  # white text on a coloured button
        for get in sources:
            source = get()
            found = [p for p in (v.word_matches(source, "close", 0.8) + v.word_matches(source, "ok", 1.0)
                                 + v.word_matches(source, "confirm", 0.8)) if p[1] > ny]
            if found:
                break
        if not found:
            raise Stop('a "…Refreshed" notice has no Close/OK button I can find', True)
        pos = min(found, key=lambda b: abs(b[0] - nx) + (b[1] - ny))
        log.info('"Refreshed" notice on screen')
        self.click(pos, "popup", "close the notice")
        return True

    def try_close_popup(self, img):
        pos = v.find_word(img, "close")
        if pos:
            self.click(pos, "popup", '"Close"')
            return True
        return False

    # ------------------------------------------------------------ screen handlers
    # Each returns True if it did something (or is correctly waiting), False if its button wasn't found.
    def on_battle(self, img):
        unlocked, _ = v.match(img, "btn_skip", SKIP_REGION)
        locked, _ = v.match(img, "btn_skip_locked", SKIP_REGION)
        speed = battle_speed(img)
        if speed in (1, 2) and self.speed_clicks < 2 and time.time() - self.last_speed_click > 3:
            self.speed_clicks += 1
            self.last_speed_click = time.time()
            self.click(SPEED_BTN, "battle", f"speed (x{speed}, not x3)")
            return True
        if unlocked > 0.8 and unlocked > locked:
            self.click(SKIP_BTN, "battle", "Skip")
        return True  # Skip locked: just wait for the result

    def on_victory(self, img):
        pos = v.find(img, "btn_next", (1450, 850, 470, 152), 0.8)
        if pos:
            self.click(pos, "victory", "Next")
            return True
        return False

    @staticmethod
    def _cards_readable(texts):
        """All card names have real text: the cards have finished appearing."""
        return all(len(re.sub(r"[^A-Za-z]", "", t)) >= 3 for t in texts)

    def on_select_relic(self, img):
        raw = [v.ocr(img, r) for r in RELIC_TITLES]
        if not self._cards_readable(raw):
            if time.time() - self.relic_wait_since > 8:   # never became readable
                return self.pick_middle_relic(raw)
            return True  # cards still fading in: wait for them
        log.info("relics offered: %s", raw)
        offered = [v.best_name(text, self.relics)[0] for text in raw]
        for wanted in self.relics:
            if wanted in offered:
                i = offered.index(wanted)
                self.click(RELIC_CLICK[i], "select_relic", f'relic "{wanted}"')
                return True
        # Readable but nothing listed: make sure with a second look.
        self.wait(1.5)
        img = self.look()
        again = [v.ocr(img, r) for r in RELIC_TITLES]
        if not self._cards_readable(again) or any(v.best_name(t, self.relics)[0] for t in again):
            return True  # still changing, or now matches: decide on the next pass
        return self.pick_middle_relic(again)

    def pick_middle_relic(self, raw):
        log.info("no relic from the priority list (%s) — taking the middle one", raw)
        self.click(RELIC_CLICK[1], "select_relic", "middle relic")
        return True

    def highlighted_node(self, img):
        """Type of the node the info panel describes: 'risky', 'battle' or 'other'."""
        if v.find(img, "panel_risky_battle", ROUTE_PANEL_REGION, 0.8):
            return "risky"
        if v.find(img, "panel_battle", ROUTE_PANEL_BATTLE_REGION, 0.85):
            return "battle"
        return "other"

    @staticmethod
    def column_tags(img, tpl, marker):
        """Tags of one kind in the selectable column (the one under the ▼SELECT▼ marker)."""
        return [tag for tag in v.find_all(img, tpl, ROUTE_MAP_REGION, 0.85)
                if abs(tag[0] - marker[0]) < ROUTE_COLUMN_HALF_WIDTH]

    @staticmethod
    def is_selected(tag, marker):
        """The marker sits just above the selected node's tag (about 30 px)."""
        return 0 < tag[1] - marker[1] < 80 and abs(tag[0] - marker[0]) < ROUTE_COLUMN_HALF_WIDTH

    def event_selected(self, img):
        marker = v.find(img, "route_select_marker", ROUTE_MAP_REGION, 0.8)
        if not marker:
            return False
        tags = self.column_tags(img, "tag_event", marker)
        # The ▼SELECT▼ marker can stay over the column's top node, so the "SELECT" badge drawn
        # on the node itself (and only on the selected one) also counts.
        return any(self.is_selected(t, marker)
                   or v.find(img, "route_node_select_badge", (t[0] - 80, t[1] + 30, 320, 180), 0.85)
                   for t in tags)

    def on_event_choice(self, img):
        """An event's choices: always the top one (e.g. "Take it" over "Leave")."""
        options = self.event_options(img)
        if not options:
            return False
        x, y = options[0]
        text = v.ocr(img, (x - 850, y - 62, 640, 46)) or "?"
        # The label is at the button's bottom-right; its middle is ~400 px left, ~40 px up.
        self.click((x - 400, y - 39), "event_choice", f'top event option "{text}"')
        return True

    def route_choice(self, img):
        """Rule: the crystal EVENT > RISKY_BATTLE > BATTLE; never pick any other node type while one of
        these is on offer. Returns (where to click, node kind) to change the selection, or
        None to keep the highlighted node."""
        marker = v.find(img, "route_select_marker", ROUTE_MAP_REGION, 0.8)
        if marker:
            events = self.column_tags(img, "tag_event", marker)
            # Only the event whose picture is the glowing crystal (user's choice), not every event.
            events = [t for t in events
                      if v.find(img, "route_event_crystal", (t[0] - 60, t[1] + 30, 260, 180), 0.8)]
            if any(self.is_selected(t, marker) for t in events):
                return None  # the crystal event is already selected
            if events:
                tag = min(events, key=lambda t: t[1])  # the top one if there are several
                return (tag[0], tag[1] + 100), "event"
        current = self.highlighted_node(img)
        marker = v.find(img, "route_select_marker", ROUTE_MAP_REGION, 0.8)
        if not marker:
            return None
        for kind, tpl in (("risky", "tag_risky_battle"), ("battle", "tag_battle")):
            tags = sorted(self.column_tags(img, tpl, marker), key=lambda t: t[1])
            if not tags:
                if kind == current:
                    return None  # the highlighted node is already this kind
                continue
            best = self.best_by_relics(img, tags, tpl, kind)
            if kind == current and (len(tags) == 1 or self.node_selected(img, best, tpl)):
                return None  # already the best node on offer
            # The tag sits on the node's top edge; the node's centre is ~100 px below it.
            return (best[0], best[1] + 100), kind
        return None  # no battle on offer (e.g. only the boss): keep the game's default

    @staticmethod
    def node_left(tag, tpl):
        """Left edge of the node a type tag sits on (tags are drawn from the node's left edge)."""
        return tag[0] - v.template(tpl).shape[1] // 2

    def node_icons(self, img, tag, tpl):
        """The relic icons in the node's bottom-right corner, left to right."""
        left = self.node_left(tag, tpl)
        return v.relic_icons(img, (max(0, left + 100), tag[1] + 110, 210, 90))

    def node_selected(self, img, tag, tpl):
        """The "SELECT" badge is drawn on the selected node (and only that one)."""
        return bool(v.find(img, "route_node_select_badge", (max(0, self.node_left(tag, tpl)), tag[1] + 30, 300, 160), 0.85))

    def best_by_relics(self, img, tags, tpl, kind):
        """Among nodes of one kind (top first), the one whose relic icons rank best by
        route_priority.yaml: most of the first icon, then of the second, … The top one wins a tie
        (and when the setting is off)."""
        route = self.s.get("route_relics") or {}
        if len(tags) == 1 or not route.get("enabled", True):
            return tags[0]
        order = route.get("order") or []
        icons = [self.node_icons(img, t, tpl) for t in tags]
        log.info("route rewards (%s battle): %s", kind,
                 " | ".join(", ".join(i) or "none read" for i in icons))
        rank = [tuple(i.count(name) for name in order) for i in icons]
        return tags[max(range(len(tags)), key=lambda k: (rank[k], -k))]

    def on_support_select(self, img):
        """Type cards (Physical/EN/Agile) or attribute cards (Cute, …), one to three of them,
        laid out differently by count: find the wanted names anywhere in the card-title row.
        With borrowing switched off (support.yaml borrow: false), straight to Leave."""
        if not self.s.get("borrow_support", True):
            pos = v.find(img, "btn_leave_support", (1550, 870, 370, 130), 0.8)
            if not pos:
                return False
            log.info("support borrowing is switched off — leaving")
            self.click(pos, "support_select", "Leave")
            return True
        found = v.find_words(img, SUPPORT_TITLE_ROW, self.supports)
        log.info("support options found: %s", {k: bool(b) for k, b in found.items()})
        for wanted in self.supports:
            box = found.get(wanted)
            if box:
                # The title sits at the card's top-left; the card centre is ~90 px right of
                # where the title starts and ~140 px below it.
                self.click((box[0] + SUPPORT_CARD_FROM_TITLE[0], box[1] + SUPPORT_CARD_FROM_TITLE[1]),
                           "support_select", f'support "{wanted}"')
                return True
        # None of the wanted types: skip the support unit.
        pos = v.find(img, "btn_leave_support", (1550, 870, 370, 130), 0.8)
        if not pos:
            return False
        log.info("none of %s offered — leaving without a support unit", self.supports)
        self.click(pos, "support_select", "Leave")
        return True

    def on_mid_shop(self, img):
        """Relic shop in the middle of a maze: never buy, just Leave."""
        pos = v.find(img, "btn_leave_support", (1550, 870, 370, 130), 0.8)
        if pos:
            self.click(pos, "mid_shop", "Leave")
            return True
        return False

    # ------------------------------------------------------------ helper list (Join)
    @staticmethod
    def _similar(text, wanted):
        a = re.sub(r"[^a-z0-9]", "", text.lower())
        b = re.sub(r"[^a-z0-9]", "", wanted.lower())
        if not a or not b:
            return 0.0
        r = difflib.SequenceMatcher(None, a, b).ratio()
        return max(r, difflib.SequenceMatcher(None, a[:len(b)], b).ratio())  # ignore trailing OCR junk

    def helper_cards(self, img):
        """Fully visible helper cards: (join position, title, owner, is_lr)."""
        cards = []
        for jx, jy in v.find_all(img, "btn_join", HELPER_VIEW, 0.85):
            if jy + HELPER_TITLE[1] < HELPER_VIEW_TOP:
                continue  # title scrolled out of view
            rel = lambda r: (jx + r[0], jy + r[1], r[2], r[3])
            cards.append(((jx, jy), v.ocr(img, rel(HELPER_TITLE)), v.ocr(img, rel(HELPER_OWNER)),
                          v.match(img, "badge_lr", rel(HELPER_BADGE))[0] >= 0.8))
        return cards

    def helper_rank(self, title, owner, is_lr):
        """Index of the first priority entry this card matches, or None."""
        for i, want in enumerate(self.helpers):
            if self._similar(title, want["title"]) < 0.8:
                continue
            if want.get("owner") and self._similar(owner, want["owner"]) < 0.8:
                continue
            if str(want.get("rarity", "")).upper() == "LR" and not is_lr:
                continue
            return i
        return None

    def on_helper_list(self, img):
        """Join the best support unit from config/support.yaml among the first 4 cards
        (the wanted one is always there, so no scrolling), else Leave."""
        best = None
        for pos, title, owner, lr in self.helper_cards(img):
            rank = self.helper_rank(title, owner, lr)
            log.info("helper %r by %r%s -> rank %s", title, owner, " (LR)" if lr else "", rank)
            if rank is not None and (best is None or rank < best[0]):
                best = (rank, pos)
        if best is None:
            pos = v.find(img, "btn_leave_support", (1550, 870, 370, 130), 0.8)
            if not pos:
                return False
            log.info("no wanted helper in the first 4 — leaving")
            self.click(pos, "helper_list", "Leave")
            return True
        want = self.helpers[best[0]]
        self.click(best[1], "helper_list",
                   f"Join {want['title']}" + (f" by {want['owner']}" if want.get("owner") else ""))
        return True

    @staticmethod
    def _color_profile(img):
        """Hue/saturation histogram of the colourful pixels (mostly hair and eyes)."""
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, (0, 60, 60), (180, 255, 255))
        h = cv2.calcHist([hsv], [0, 1], mask, [30, 8], [0, 180, 0, 256])
        cv2.normalize(h, h, 1, 0, cv2.NORM_L1)
        return h

    def identical_slot(self, img, support):
        """The formation slot holding the same character as the SUPPORT unit, judged by
        colour (different card art of one character keeps hair/eye colours).
        Returns (slot, unsure): slot is None with unsure=False when no character matches,
        and with unsure=True when two slots look alike (don't guess)."""
        cx, cy = support[0] + SUPPORT_CARD_OFFSET[0], support[1] + SUPPORT_CARD_OFFSET[1]
        target = self._color_profile(img[cy - 75:cy + 20, cx - 45:cx + 60])
        scores = []
        for x, y in FORMATION_SLOTS:
            box = (x, y, 280, 135)
            if v.find(img, "slot_locked", box, 0.8) or v.find(img, "slot_empty_plus", box, 0.85):
                continue
            prof = self._color_profile(img[y + 8:y + 100, x + 60:x + 230])
            scores.append((cv2.compareHist(target, prof, cv2.HISTCMP_INTERSECT), (x + 140, y + 67)))
        scores.sort(reverse=True)
        log.info("identical-character scores: %s", [round(s, 2) for s, _ in scores])
        if not scores or scores[0][0] < 0.4:
            return None, False
        if len(scores) > 1 and scores[0][0] < 3 * scores[1][0]:
            return None, True  # two slots look alike: don't guess
        return scores[0][1], False

    def place_support(self, slot, support, label):
        """Click a formation slot, then the SUPPORT unit. True if that slot changed."""
        box = (slot[0] - 140, slot[1] - 67, 280, 135)
        before = v.crop(self.last_img, box).astype(np.int16)
        self.click(slot, "select_helper", label)
        card = (support[0] + SUPPORT_CARD_OFFSET[0], support[1] + SUPPORT_CARD_OFFSET[1])
        self.click(card, "select_helper", "SUPPORT unit")
        after = v.crop(self.look(), box).astype(np.int16)
        return self.slot_changed(before, after)

    @staticmethod
    def slot_changed(before, after):
        """Did a formation slot (280x135 crop) change? Replacing a unit with another version of
        the same character barely changes the art, so the rarity badge in the bottom-left
        corner (e.g. SSR -> LR) also counts. The white selection corners don't touch it."""
        if np.abs(after - before).mean() > 8:
            return True
        return np.abs(after[70:135, 0:75] - before[70:135, 0:75]).mean() > 15

    def on_select_helper(self, img):
        """Put the rented SUPPORT unit in an empty slot; if there's none, in place of the
        same character on the team. Then OK."""
        ok = v.find(img, "btn_ok_helper", (1500, 880, 400, 120), 0.8)
        if not ok:
            return False
        if time.time() - self.helper_placed_at < 30:
            self.click(ok, "select_helper", "OK")  # already placed on this visit
            return True
        self.last_img = img
        support = v.find(img, "support_ribbon", HELPER_LIST_REGION, 0.8)
        if not support:
            raise Stop("Select Helper: no SUPPORT unit in the list", True)
        empties = v.find_all(img, "slot_empty_plus", FORMATION_REGION, 0.85)
        placed = False
        if empties:
            slot = min(empties, key=lambda p: (p[1], p[0]))  # front row first, then leftmost
            placed = self.place_support(slot, support, "empty slot")
            if not placed:
                log.info("the support unit didn't go into the empty slot — "
                         "trying the slot with the same character")
                img = self.look()
        if not placed:
            same, unsure = self.identical_slot(img, support)
            if not same and not unsure and not empties:
                # No empty slot and the support unit isn't anyone on the team: keep the team.
                log.info("no empty slot and nobody on the team matches the support unit — "
                         "OK without it")
                self.helper_placed_at = time.time()
                self.click(ok, "select_helper", "OK")
                return True
            if not same:
                raise Stop("Select Helper: no empty slot and no clear match for the same "
                           "character on the team", True)
            placed = self.place_support(same, support, "slot with the same character")
        if not placed:
            raise Stop("Select Helper: the support unit didn't land in the slot", True)
        self.helper_placed_at = time.time()
        self.click(ok, "select_helper", "OK")
        return True

    def party_size(self, img):
        """Characters shown in the CHARA bar, left of the Info button (counts their EX labels)."""
        return len(v.find_all(img, "chara_ex_label", CHARA_BAR_REGION, 0.8))

    def deaths_allowed(self):
        """None if exiting early is switched off, else how many deaths end the run early."""
        if self.s.get("exit_early", True) is False:
            return None
        return max(1, int(self.s.get("exit_after_deaths", 1)))

    def too_many_deaths(self, count):
        limit = self.deaths_allowed()
        if limit is None:
            return False
        peak = max(self.party_peak, count)
        # Fewer characters than a full party also counts, e.g. when the bot is started mid-run.
        return peak - count >= limit or MIN_PARTY - count >= limit

    def suspend_run(self, img, count):
        pos = v.find(img, "btn_suspend", (1300, 850, 280, 130), 0.8)
        if not pos:
            raise Stop(f"only {count} characters left but the Suspend button wasn't found", True)
        log.info("only %d characters left (%d death(s) allowed) — suspending the run",
                 count, self.deaths_allowed())
        self.click(pos, "select_route", "Suspend")
        return True  # the exit dialog comes next; on_exit_dialog presses End Dive

    def on_maintenance(self, img):
        raise Stop("the game is under maintenance", False)

    def on_defeat(self, img):
        pos = v.find(img, "btn_next", (1450, 850, 470, 152), 0.8)
        if pos:
            log.info("battle lost")
            self.click(pos, "defeat", "Next (defeat)")
            return True
        return False

    def on_exit_dialog(self, img):
        """After Suspend: always End Dive (never Suspend Dive or Cancel). The dialog slides in,
        and a press while it's still moving is ignored: wait for it to hold still first."""
        img = self.still_look()
        if self.identify(img) != "exit_dialog":
            return True  # it went away meanwhile: look again
        pos = v.find(img, "btn_end_dive", (1100, 700, 350, 120), 0.8)
        if pos:
            self.click(pos, "exit_dialog", "End Dive")
            return True
        return False

    def on_quit_ore_dialog(self, img):
        """Leaving the Tune-up shop with Ore left (nothing more to buy): OK (never Cancel)."""
        pos = v.find(img, "btn_ok_quit_ore", (950, 700, 340, 120), 0.8)
        if pos:
            self.click(pos, "quit_ore_dialog", '"OK" (quit with Ore remaining)')
            self.left_shop()
            return True
        return False

    def on_select_route(self, img):
        pos = v.find(img, "btn_select_route", (1500, 850, 420, 152), 0.8)
        if not pos:
            return False
        count = self.party_size(img)
        if self.too_many_deaths(count):
            self.wait(1.0)  # re-check on a fresh frame so a passing animation can't trigger it
            img = self.look()
            if self.identify(img) != "select_route":
                return True  # the screen moved on (e.g. fading out after End Dive): look again
            count = self.party_size(img)
            if self.too_many_deaths(count):
                return self.suspend_run(img, count)
        self.party_peak = max(self.party_peak, count)
        choice = self.route_choice(img)
        if choice:
            where, kind = choice
            label = "event node" if kind == "event" else f"{kind} battle node"
            self.click(where, "select_route", label)
            img = self.look()
            ok = self.event_selected(img) if kind == "event" else self.highlighted_node(img) == kind
            if not ok:
                raise Stop(f"clicked the {label} but it didn't get selected", True)
            log.info("%s selected", label)
        else:
            log.info("keeping highlighted node (%s)", self.highlighted_node(img))
        self.click(pos, "select_route", "Select Route")
        return True

    def on_event_result(self, img):
        pos = v.find(img, "btn_next", (1450, 850, 470, 152), 0.8)
        if not pos:
            return False
        self.click(pos, "event_result", "Next (event result)")
        return True

    def on_sale_popup(self, img):
        """Claim an item only if its button is lit up and says Free; otherwise close with X.
        Locked buttons are greyed out; Purchase (paid) is never pressed."""
        col = cv2.cvtColor(img[:, SALE_BTN_X0:SALE_BTN_X1], cv2.COLOR_BGR2HSV)[..., 2].mean(axis=1)
        y = SALE_BTN_Y0
        while y < SALE_BTN_Y1:
            if col[y] < 180:
                y += 1
                continue
            top = y
            while y < SALE_BTN_Y1 and col[y] >= 180:
                y += 1
            if y - top >= 30:  # a lit button: its label sits just above the dark price bar
                lt = max(top, y - 56)
                label = v.ocr(img, (SALE_BTN_X0 + 20, lt, SALE_BTN_X1 - SALE_BTN_X0 - 40, y - lt))
                if re.search(r"\bfree\b", label, re.I):
                    self.click(((SALE_BTN_X0 + SALE_BTN_X1) // 2, (lt + y) // 2), "sale_popup",
                               'the sale item marked "Free"')
                    return True
        pos = v.find(img, "btn_popup_x", (1700, 0, 220, 130), 0.8)
        if not pos:
            return False
        self.click(pos, "sale_popup", "X (close the sale pop-up)")
        return True

    def on_search_results(self, img):
        pos = v.find(img, "btn_next", (1450, 850, 470, 152), 0.8)
        if not pos:
            return False
        ore = v.ocr_int(img, FINAL_TOTAL_REGION)
        self.runs += 1
        self.ore_log.append(ore)
        log.info("=== run %d finished — Tatsumiya Ore final total: %s ===", self.runs, ore)
        self.click(pos, "search_results", "Next")
        return True

    def start_area(self, img):
        txt = re.sub(r"[^0-9]", "", v.ocr(img, AREA_DIGITS, whitelist="0123456789"))
        return int(txt) if txt else None

    @staticmethod
    def area_digits_mask(img):
        """The dark start-area digits as a black/white mask (the greyed leading zeros drop out)."""
        g = cv2.cvtColor(v.crop(img, AREA_DIGITS), cv2.COLOR_BGR2GRAY)
        return g < 110

    def wait_area_change(self, before, timeout=5.0):
        """True once the start-area digits look different from `before` (the game can redraw late)."""
        deadline = time.time() + timeout
        while True:
            now = self.area_digits_mask(self.look())
            if np.count_nonzero(now != before) > 0.05 * max(np.count_nonzero(before), 1):
                return True
            if time.time() > deadline:
                return False
            self.wait(0.3)

    def area_step(self):
        return int(self.s.get("area_step", AREA_STEP))

    def raise_start_area(self, img):
        """Press the right arrow area_step times (+1 each), stopping early if it won't go higher.

        Presses are counted rather than the number read after each one: OCR misreads some of
        this font's digits (e.g. 17, 20, 21), which made the bot stop early. A press counts once
        the digits visibly change; if they don't change within 5 s, the area is at its highest.
        """
        start = self.start_area(img)  # only for the log; the count doesn't depend on it
        step = self.area_step()
        log.info("raising the start area by %d (it reads %s now)", step,
                 start if start is not None else "?")
        raised = 0
        while raised < step:
            before = self.area_digits_mask(self.look())
            self.click(AREA_RIGHT, "maze_dive", f"start area arrow ({raised + 1}/{step})")
            if not self.wait_area_change(before):
                log.info("the start area didn't change — it won't go higher")
                break
            raised += 1
        self.raise_area = False
        end = self.start_area(self.look())
        log.info("start area raised %d times (it reads %s now)", raised,
                 end if end is not None else "?")

    def on_maze_dive(self, img):
        self.party_peak = 0  # a new run starts from here
        pos = v.find(img, "btn_prepare", PREPARE_REGION, 0.8)
        if pos and self.raise_area:
            self.raise_start_area(img)
            return True  # look again before Prepare
        if pos:
            self.click(pos, "maze_dive", "Prepare")
            return True
        return False

    def on_quest_prep(self, img):
        self.party_peak = 0
        pos = v.find(img, "btn_explore", (1500, 880, 420, 122), 0.8)
        if pos:
            self.click(pos, "quest_prep", "Explore")
            return True
        return False

    # ------------------------------------------------------------ shop
    def ore(self, img):
        return v.ocr_int(img, ORE_REGION)

    def still_look(self, tries=10):
        """Look until two pictures half a second apart are the same (an animation finished)."""
        prev, img = None, None
        for _ in range(tries):
            img = self.look()
            small = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (96, 50)).astype(np.int16)
            if prev is not None and np.abs(small - prev).mean() <= 2.0:
                break
            prev = small
            self.wait(0.5)
        return img

    def shop_look(self):
        """Look at the screen, closing pop-ups until the shop is visible again."""
        for _ in range(10):
            img = self.look()
            screen = self.identify(img)
            if screen == "shop":
                return img
            if screen == "maze_dive" and self.just_left_shop():
                log.info("the shop had already closed — carrying on")
                raise ScreenChanged()
            if not self.try_close_popup(img):
                self.wait(1.0)
        raise Stop("left the shop unexpectedly", True)

    def menu_active(self, img, key):
        """The selected menu button on the left is drawn blue (the others are white)."""
        x, y = MENU[key]
        b, g, r = v.mean_bgr(img, (x - 70, y - 40, 140, 80))
        return b > 220 and r < 90

    def open_menu(self, key):
        # The shop can still be fading in when it's first recognised, and a click then is
        # ignored: wait until the picture stops changing before pressing the menu.
        prev = None
        for _ in range(10):
            img = self.shop_look()
            small = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (96, 50)).astype(np.int16)
            if prev is not None and np.abs(small - prev).mean() <= 2.0:
                break
            prev = small
            self.wait(0.5)
        if self.menu_active(self.shop_look(), key):
            return  # already open
        for _ in range(3):
            self.click(MENU[key], "shop", f"menu {key}")
            for _ in range(6):  # give the menu time to switch before touching its tabs
                if self.menu_active(self.shop_look(), key):
                    return
                self.wait(0.5)
        raise Stop(f"could not open the {MENUS_SHOWN.get(key, key)} menu", True)

    def open_type_tab(self, name, x, active_tpl):
        if v.match(self.shop_look(), active_tpl, (300, 140, 660, 70))[0] > 0.8:
            return  # already showing
        for _ in range(3):
            self.click((x, TAB_Y), "shop", f"tab {name}")
            img = self.shop_look()
            if v.match(img, active_tpl, (300, 140, 660, 70))[0] > 0.8:
                return
        raise Stop(f"could not switch to the {name} tab", True)

    def multiplier(self, img):
        """'MAX', '1', '10' or None. MAX is recognised by its picture: the tiny "×1" label is
        often unreadable as text in small windows (e.g. read as 'Ez')."""
        if v.find(img, "multiplier_max", MULTIPLIER_REGION, 0.8):
            return "MAX"
        txt = v.ocr(img, MULTIPLIER_VALUE).upper()
        if "MA" in txt or "AX" in txt:
            return "MAX"
        digits = re.sub(r"[^0-9]", "", txt)
        return digits or None

    def multiplier_max(self):
        """Press the cycle button (×1 -> ×10 -> MAX) until MAX shows: at most 3 presses."""
        if not self.menu_active(self.shop_look(), "type_gear"):
            log.info("Type Gear didn't open — leaving the Multiplier")  # it only changes there
            return
        for _ in range(4):
            m = self.multiplier(self.shop_look())
            if m == "MAX":
                return
            self.click(MULTIPLIER_BTN, "shop", f"Multiplier (x{m or '?'})")
        log.info("Multiplier didn't reach MAX after 4 presses — leaving it")

    def slot_maxed(self, img, i):
        """LvMAX: orange button, or the level reads full (e.g. Lv20/20)."""
        b, g, r = v.mean_bgr(img, slot_btn_region(i))
        if r > 200 and g < 160 and b < 100:  # orange "LvMAX"
            return True
        lv = re.search(r"(\d+)\s*/\s*(\d+)", v.ocr(img, slot_lv_region(i), invert=True,
                                                    whitelist="Lv0123456789/"))
        return bool(lv) and int(lv.group(1)) >= int(lv.group(2))

    def upgrade_menu(self, key, n_slots, tabs=(), slots=None):
        """Type Gear / Artifacts / Mining: press Use or level-up on each item in order
        (`slots`: which items and in what order, default all, first to last).
        Sets self.not_maxed if any item isn't maxed. Returns False once the Ore is gone."""
        self.open_menu(key)
        short = False   # an item said "Not enough materials": the Ore is as good as spent
        for tab in (tabs or [None]):
            if tab:
                self.open_type_tab(tab, *TYPE_TABS[tab])
            for i in (range(n_slots) if slots is None else slots):
                for _ in range(30):  # a gear can need many presses (max is Lv10 or Lv20)
                    img = self.shop_look()
                    if self.slot_maxed(img, i):
                        break
                    ore = self.ore(img)
                    if ore == 0:
                        self.not_maxed = True
                        return False
                    b, g, r = v.mean_bgr(img, slot_btn_region(i))
                    if r < 80 and g > 130 and b > 130:  # teal "Not enough materials"
                        self.not_maxed = True
                        short = True
                        break
                    self.click(SLOTS[i], "shop", f"{key} {tab or ''} item {i + 1} (ore {ore})")
                    after = self.shop_look()
                    if self.ore(after) == ore and np.array_equal(
                            v.crop(after, slot_lv_region(i)), v.crop(img, slot_lv_region(i))):
                        log.info("item %d didn't change after clicking — moving on", i + 1)
                        self.not_maxed = True
                        break
            if short:
                # This tab's other items were checked on the way (no extra taps); switching
                # tabs and menus with too little Ore only wastes time: on to Done.
                log.info("not enough Ore for more — done shopping")
                return False
        return True

    def on_shop(self, img):
        if self.dry:
            log.info("[dry-run] shop: ore=%s — would run %s → Done", self.ore(img),
                     " → ".join(f"{s['menu']} ({', '.join(s['tabs'])})" if s.get("tabs") else
                                f"{s['menu']} ({', '.join(MINING_ITEMS[i] for i in s['slots'])})" if s.get("slots") else s["menu"]
                                for s in self.s["shop_order"]))
            return True
        if self.just_left_shop():
            # Probably the shop just left, still fading out: look again once it has settled.
            self.wait(2.0)
            if self.identify(self.look()) != "shop":
                return False
            img = self.last_img
        ore = self.ore(img)
        log.info("shop: %s Ore to spend", ore)
        self.not_maxed = False
        if ore != 0:
            # The Multiplier can only be changed while Type Gear is open, and it then applies
            # to the whole shop: set it to MAX there first, whatever the shop order is.
            self.open_menu("type_gear")
            self.multiplier_max()
        # Daily is skipped (user's choice).
        # Order from config/shop_priority.yaml. Stops early once the Ore is gone;
        # with no Ore at all, straight to Done.
        if ore != 0 and (all(self.upgrade_menu(step["menu"], MENU_SLOTS[step["menu"]], step.get("tabs", ()),
                                               step.get("slots"))
                for step in self.s["shop_order"])
                and not self.not_maxed):
            log.info("every Tune-up item is maxed — the start area will be raised by %d",
                     self.area_step())
            self.raise_area = True
        img = self.shop_look()
        pos = v.find(img, "btn_done", (1500, 870, 420, 132), 0.8)
        if not pos:
            raise Stop("could not find the Done button", True)
        self.click(pos, "shop", "Done")
        # Leaving with Ore left (everything maxed) asks "Quit with Tatsumiya Ore remaining?";
        # the main loop sees that dialog next and presses OK (which waits the same way).
        self.left_shop()
        return True

    def left_shop(self):
        """Just pressed Done / OK to leave the shop. It takes a while to fade out: wait until
        it's gone, so a last frame of it isn't taken for a new visit."""
        self.shop_left_at = time.time()
        deadline = time.time() + 15
        while time.time() < deadline:
            self.wait(1.0)
            if self.identify(self.look()) != "shop":
                break
        self.shop_left_at = time.time()

    def just_left_shop(self):
        return time.time() - self.shop_left_at < SHOP_FADE_GRACE

    def handlers(self):
        """Which handler each screen uses (the main loop and tests/regression.py share this)."""
        if self.sim:
            return self.sim_handlers()
        if self.story:
            return self.story_handlers()
        return {
            "battle": self.on_battle, "victory": self.on_victory,
            "select_relic": self.on_select_relic, "select_route": self.on_select_route,
            "search_results": self.on_search_results, "shop": self.on_shop,
            "maze_dive": self.on_maze_dive, "quest_prep": self.on_quest_prep,
            "loading": lambda img: True,  # just wait
            "support_select": self.on_support_select,
            "select_helper": self.on_select_helper,
            "mid_shop": self.on_mid_shop,
            "helper_list": self.on_helper_list,
            "exit_dialog": self.on_exit_dialog,
            "defeat": self.on_defeat,
            "maintenance": self.on_maintenance,
            "quit_ore_dialog": self.on_quit_ore_dialog,
            "event_choice": self.on_event_choice,
            "event_result": self.on_event_result,
            "sale_popup": self.on_sale_popup,
        }

    # ------------------------------------------------------------ main loop
    def run(self):
        STOP_FILE.unlink(missing_ok=True)
        from .keys import normalise
        key = normalise(self.s.get("stop_key", "End")) or "End"
        self.game.find_window()
        try:  # on the game's own X display (gamescope's, when the game runs inside it)
            self.stop_key = StopKey(getattr(self.game, "display_name", None) or self.s.get("x_display", ":0"),
                                    key, window_title=self.s["window_title"])
            self.stop_key.start()
        except Exception as err:  # someone else holds the key: stop.sh / Ctrl+C still work
            log.info("couldn't reserve the %s key (%s) — use %s or Ctrl+C", key, err, STOP_SCRIPT)
        if not self.dry:
            log.info("control: %s", self.game.open_input())
        handlers = self.handlers()
        last_screen, since = None, time.time()
        idle_since = time.time()
        last_popup_try = 0.0
        last_notice_check = 0.0
        prev_small, static_since = None, time.time()
        log.info("bot started%s — press %s in the game (or run %s / Ctrl+C) to stop",
                 " (dry run)" if self.dry else "", key, STOP_SCRIPT)
        try:
            while True:
                img = self.look()
                screen = self.identify(img)
                now = time.time()
                self.save_preview(screen, img, now, screen != last_screen)
                if screen != last_screen:
                    log.info("screen: %s", screen or "unknown")
                    if screen == "battle":
                        self.speed_clicks = 0
                    if screen == "select_relic":
                        self.relic_wait_since = now
                    last_screen, since, idle_since = screen, now, now

                # Is the picture still moving (loading animation, transition)? Compare a
                # thumbnail with the previous one.
                small = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (96, 50)).astype(np.int16)
                if prev_small is None or np.abs(small - prev_small).mean() > 2.0:
                    static_since = now
                prev_small = small

                # A notice ("Daily Exchange Refreshed") can sit over any screen and swallow the
                # clicks meant for it: when a screen lingers, look for one every 5 s.
                if (screen != "shop" and now - since > 5 and now - last_notice_check > 5
                        and not self.dry):
                    last_notice_check = now
                    if self.close_notice(img):
                        since = idle_since = time.time()
                        continue

                if screen is None and looks_loading(img):
                    static_since = now   # the fading logo: still loading, however long it looks still
                if screen is None:
                    if now - last_popup_try > 3 and now - since > 2:
                        last_popup_try = now
                        if self.try_close_popup(img):
                            continue
                    # A still, unknown screen (defeat, new pop-up…) stops quickly; a moving one
                    # (loading) gets much longer, like the JP tool's 120 s loading watchdog.
                    if now - static_since > self.s["unknown_timeout"]:
                        if self.is_server_reset_hang(img):
                            raise Stop("the game is stuck on the empty cave (server reset)", False)
                        raise Stop("unrecognised screen (defeat, new pop-up, or something new?)", True)
                    if now - since > self.s.get("loading_timeout", 120):
                        raise Stop("unrecognised screen kept changing for too long", True)
                else:
                    # Don't repeat an action on the same screen while it's still animating away.
                    act_screen, act_time = self.last_action
                    if (screen == act_screen and screen != "shop"
                            and now - act_time < self.s.get("repeat_cooldown", 3)):
                        self.wait(0.5)
                        continue
                    try:
                        acted = handlers[screen](img)
                    except ScreenChanged:
                        continue
                    if acted:
                        idle_since = now
                    elif now - idle_since > 4 and now - last_popup_try > 3:
                        last_popup_try = now
                        self.try_close_popup(img)  # its button may be hidden behind a pop-up
                    limit = {"battle": self.s["battle_timeout"],
                             "loading": self.s.get("loading_timeout", 120),
                             # Maze Dive can sit under a LOADING banner for a while after the shop
                             "maze_dive": self.s.get("loading_timeout", 120),
                             # a cutscene plays for minutes even fast
                             "story_scene": self.s.get("scene_timeout", 900)}.get(screen, self.s["stuck_timeout"])
                    if screen != "shop" and now - since > limit:
                        raise Stop(f"stuck on {screen} for {int(now - since)}s", True)
                    if screen == "shop":
                        since = time.time()
                self.wait(self.s["poll_interval"] if not self.dry else 2.0)
        except Stop as stop:
            path = self.save_screenshot(str(stop)) if stop.screenshot else None
            self.end_reason = str(stop)
            log.info("STOPPED: %s%s", stop, f" — screenshot: {path}" if path else "")
        except KeyboardInterrupt:
            self.end_reason = "Ctrl+C"
            log.info("STOPPED: Ctrl+C")
        except GameNotFound as err:
            self.end_reason = str(err)
            log.info("STOPPED: %s", err)
        finally:
            self.game.close()
            got = [o for o in self.ore_log if o is not None]
            if self.sim:
                log.info("simulation stages cleared: %d", self.stages_cleared)
            elif self.story:
                log.info("story nodes cleared: %d", self.nodes_cleared)
            else:
                log.info("runs completed: %d, Tatsumiya Ore earned: %d", self.runs, sum(got))


SUPPORT_TYPES = ("Physical", "EN", "Agile")
SUPPORT_ATTRIBUTES = ("Cute", "Aggressive", "Smart", "Shy")


def load_config():
    settings = yaml.safe_load((CONFIG_DIR / "settings.yaml").read_text(encoding="utf-8"))
    relics = yaml.safe_load((CONFIG_DIR / "relic_priority.yaml").read_text(encoding="utf-8"))["priority"]
    supports, helpers, borrow = load_support_units()
    settings["borrow_support"] = borrow
    settings["shop_order"] = load_shop_order()
    settings["route_relics"] = read_route()
    return settings, relics, supports, helpers


def load_support_units():
    """config/support.yaml: the support units to rent, best first. From it come
    - the cards to pick on "Select type/attribute for Support": each unit's type and
      attribute, in list order (Physical, Cute, …), and
    - the helpers to Join: each unit's name (card title), owner and rarity."""
    data = yaml.safe_load((CONFIG_DIR / "support.yaml").read_text(encoding="utf-8"))
    borrow = data.get("borrow", True) is not False
    units = data.get("units") or []
    supports, helpers = [], []
    for u in units:
        if not u.get("name"):
            raise ValueError("support.yaml: every unit needs a name")
        if u.get("type") not in SUPPORT_TYPES:
            raise ValueError(f"support.yaml: {u['name']}: type must be one of {', '.join(SUPPORT_TYPES)}")
        if u.get("attribute") not in SUPPORT_ATTRIBUTES:
            raise ValueError(f"support.yaml: {u['name']}: attribute must be one of "
                             f"{', '.join(SUPPORT_ATTRIBUTES)}")
        for card in (u["type"], u["attribute"]):
            if card not in supports:
                supports.append(card)
        helpers.append({"title": u["name"], "owner": u.get("owner") or "",
                        "rarity": u.get("rarity") or ""})
    return supports, helpers, borrow


def load_shop_order():
    """config/shop_priority.yaml, checked so a typo fails at start-up, not mid-shop."""
    order = yaml.safe_load((CONFIG_DIR / "shop_priority.yaml").read_text(encoding="utf-8"))["order"] or []
    active = []
    for step in order:
        menu = step.get("menu")
        if menu not in MENU_SLOTS:
            raise ValueError(f"shop_priority.yaml: unknown menu {menu!r} (use {', '.join(MENU_SLOTS)})")
        tabs = step.get("tabs") or []
        if menu == "mining" and tabs:
            raise ValueError("shop_priority.yaml: mining has no tabs")
        if menu != "mining" and not tabs:
            raise ValueError(f"shop_priority.yaml: {menu} needs tabs, e.g. [EN, Agile, Physical]")
        skip = step.get("skip_tabs") or []
        for tab in list(tabs) + list(skip):
            if tab not in TYPE_TABS:
                raise ValueError(f"shop_priority.yaml: unknown tab {tab!r} (use {', '.join(TYPE_TABS)})")
        items = step.get("items") or []
        skip_items = step.get("skip_items") or []
        if (items or skip_items) and menu != "mining":
            raise ValueError(f"shop_priority.yaml: items / skip_items are for mining only, not {menu}")
        for item in list(items) + list(skip_items):
            if item not in MINING_ITEMS:
                raise ValueError(f"shop_priority.yaml: unknown mining item {item!r} (use {', '.join(MINING_ITEMS)})")
        if step.get("enabled", True) is False:
            continue  # this menu is switched off
        tabs = [tab for tab in tabs if tab not in skip]
        if menu != "mining" and not tabs:
            continue  # every tab switched off
        extra = {}
        if menu == "mining" and (items or skip_items):
            # the order given first, then any item left out of it, minus the skipped ones
            order = list(dict.fromkeys(list(items) + list(MINING_ITEMS)))
            slots = [MINING_ITEMS.index(item) for item in order if item not in skip_items]
            if not slots:
                continue  # every item switched off
            extra["slots"] = slots
        active.append({"menu": menu, **({"tabs": tabs} if tabs else {}), **extra})
    return active
