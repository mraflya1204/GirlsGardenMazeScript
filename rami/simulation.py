"""Simulation mode: Battle Simulation, every open simulation in turn, until each one is out of
attempts for today or has lost one stage too often.

The loop (screenshots in reference/simulation/):
  menu         "Battle Simulation" with five cards: All Attributes, Aggressive, Smart, Shy, Cute.
               A closed one is dark ("Unlocks on …"). The bot enters the first open one it hasn't
               finished.
  stage        that simulation's stages, "N attempts left today" and Ready (every battle, won or
               lost, uses an attempt; 10 a day for each element). 0 left, or the same stage lost
               sim_attempts times in a row: Back to the menu, and on to the next simulation.
  quest prep   Deploy (Add Helper if the game offers one)
  battle       as in Maze Dive: x3, then Skip
  victory      Next: back to the stage screen, the next stage current
  defeat       Retry (the screen has no Next; never Exercises, Student Info, Item List, Home or
               Battle Report); at the limit Retry too, and Quest Preparation then goes Back
Every open simulation done: the bot stops.
"""
import logging
import re

import cv2

from . import vision as v
from .story import BACK, BOTTOM_BUTTONS, STORY_FORBIDDEN, TEAM_GRID, TITLE_REGION, TOP_BAR

log = logging.getLogger("rami")

# The menu's cards, top to bottom, left to right: (name, card area, where to press)
# In play order: the four elemental simulations first, All Attributes (the top card) last
SIM_CARDS = [
    ("Aggressive", (130, 528, 800, 135), (912, 595)),
    ("Smart", (990, 528, 800, 135), (1772, 595)),
    ("Shy", (130, 705, 800, 135), (912, 775)),
    ("Cute", (990, 705, 800, 135), (1772, 775)),
    ("All Attributes", (130, 225, 1600, 260), (1580, 425)),   # its NEXT STAGE box (the edge strip didn't open it)
]
SIM_KEYS = {"all": "All Attributes", "aggressive": "Aggressive", "smart": "Smart", "shy": "Shy", "cute": "Cute"}
OPEN_BRIGHTNESS = 140            # an open card is bright (~215); a closed one dark (~75)
BACK_BTN = (78, 52)              # the pink "‹" at the top left
READY_REGION = (1500, 860, 420, 142)
STAGE_ATTEMPTS = (1650, 874, 215, 30)       # "9 attempts left today", above Ready
PREP_ATTEMPTS = (1580, 872, 215, 34)        # the same above Deploy
STAGE_NUMBER = (225, 318, 150, 62)          # the CURRENT STAGE hexagon's number
PREP_TITLE = (1050, 198, 700, 54)
SIM_TITLE = (100, 0, 460, 100)              # "Battle Simulation" (longer than Story's titles)           # "Smart Simulation STAGE 91"

SIM_OVERLAYS = [
    ("maintenance", "title_maintenance", (0, 60, 1920, 360)),
    ("defeat", "title_defeat", (200, 0, 1520, 300)),
    ("level_up", "title_level_up", (600, 150, 720, 140)),
    ("sale_popup", "btn_popup_x", (1700, 0, 220, 130)),
]
SIM_SCREENS = [
    ("battle", "hud_battle_turn", (1300, 0, 620, 80)),
    ("battle", "btn_skip", (1700, 55, 220, 80)),
    ("battle", "btn_skip_locked", (1700, 55, 220, 80)),
    ("victory", "btn_battle_report", (300, 840, 560, 162)),
    ("squad", "title_squad", TITLE_REGION),
    ("sim_prep", "title_quest_preparation", (100, 0, 460, 100)),
    ("loading", "sys_loading", (760, 300, 400, 400)),
]
SIM_NAMES = {n for n, _, _ in SIM_OVERLAYS + SIM_SCREENS} | {"sim_menu", "sim_stage"}

BOTTOM_BAR = (620, 880, 1210, 110)          # Home … Recruit, Shop
SIM_FORBIDDEN = {
    "sim_menu": [TOP_BAR, BACK, BOTTOM_BAR, (1610, 135, 225, 62), (95, 895, 475, 80)],  # Ranking, chat
    "sim_stage": [TOP_BAR],                                                            # Back is allowed
    "sim_prep": [TOP_BAR, (1280, 910, 235, 70), (1610, 650, 210, 230)],               # Winning Form., Power…Auto
}
# the screens Story shares (Squad, Victory, Defeat, LEVEL UP) keep Story's rules
for _screen in ("squad", "victory", "defeat", "level_up"):
    SIM_FORBIDDEN.setdefault(_screen, STORY_FORBIDDEN[_screen])


def card_open(img, area):
    x, y, w, h = area
    return float(cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)[..., 2].mean()) > OPEN_BRIGHTNESS


def ready_dimmed(img):
    """Ready is greyed out (bright ~250 when it can be pressed, ~100 at 0 attempts)."""
    return float(cv2.cvtColor(img[915:975, 1630:1880], cv2.COLOR_BGR2HSV)[..., 2].mean()) < 170


def attempts_left(img, region):
    m = re.search(r"(\d+)\s*attempts?", v.ocr(img, region))
    return int(m.group(1)) if m else None


class SimulationMixin:
    """Battle Simulation's screens, for Bot (self.sim is True in simulation mode)."""

    def sim_setup(self):
        self.sim_current = None     # the simulation being played, e.g. "Smart"
        self.sim_entered = None     # the card pressed last on the menu
        self.sim_stage = None       # its current stage number
        self.sim_done = {}          # name -> why it's finished for today
        self.sim_losses = 0         # battles lost on this stage in a row
        self.sim_result_seen = False  # this battle's win or loss is counted
        self.stages_cleared = 0

    def sim_attempts(self):
        return max(1, int(self.s.get("sim_attempts", 5)))

    def identify_sim(self, img):
        for name, tpl, region in SIM_OVERLAYS:
            if v.match(img, tpl, region)[0] >= 0.8:
                return name
        if v.match(img, "title_battle_sim", SIM_TITLE)[0] >= 0.8:
            if v.match(img, "btn_ranking", (1560, 110, 360, 110))[0] >= 0.8:
                return "sim_menu"
            if (v.match(img, "sim_banner", (560, 120, 480, 100))[0] >= 0.8
                    or v.match(img, "btn_ready", READY_REGION)[0] >= 0.8):
                return "sim_stage"
            return None
        best, best_score = None, 0.0
        for name, tpl, region in SIM_SCREENS:
            score, _ = v.match(img, tpl, region)
            if score > best_score:
                best, best_score = name, score
        return best if best_score >= 0.8 else None

    def sim_handlers(self):
        return {
            "sim_menu": self.on_sim_menu, "sim_stage": self.on_sim_stage, "sim_prep": self.on_sim_prep,
            "squad": self.on_squad, "battle": self.on_battle, "victory": self.on_sim_victory,
            "defeat": self.on_sim_defeat, "level_up": self.on_level_up, "loading": lambda img: True,
            "maintenance": self.on_maintenance, "sale_popup": self.on_sale_popup,
        }

    @property
    def sim_label(self):
        name = self.sim_current or self.sim_entered or "?"
        return f"{name} {self.sim_stage}" if self.sim_stage else name

    def sim_finish(self, reason):
        name = self.sim_current or self.sim_entered or "?"
        if name not in self.sim_done:
            self.sim_done[name] = reason
            log.info("simulation %s: done (%s)", name, reason)

    def sim_leaving(self, left):
        """Why this simulation is finished for now, or None to keep playing it."""
        name = self.sim_current or self.sim_entered
        if name in self.sim_done:
            return self.sim_done[name]
        if left == 0:
            return "no attempts left today"
        if self.sim_losses >= self.sim_attempts():
            return f"lost stage {self.sim_stage or '?'} {self.sim_losses} times in a row"
        return None

    # ------------------------------------------------------------ the menu
    def on_sim_menu(self, img):
        self.sim_current, self.sim_stage = None, None
        for name, area, press in SIM_CARDS:
            if name in self.sim_done:
                continue
            if name == "All Attributes" and self.s.get("sim_all_attributes", True) is False:
                self.sim_done[name] = "skipped"
                log.info("simulation %s: skipped (switched off)", name)
                continue
            if not card_open(img, area):
                self.sim_done[name] = "closed"
                log.info("simulation %s: closed today", name)
                continue
            tries = getattr(self, "sim_menu_tries", 0) + 1 if self.sim_entered == name else 1
            if tries > 3:   # pressed 3 times and the menu is still here: it doesn't open
                self.sim_done[name] = "done"
                log.warning("simulation %s: done (it didn't open after 3 presses)", name)
                continue
            self.sim_entered, self.sim_losses, self.sim_menu_tries = name, 0, tries
            self.click(press, "sim_menu", f"{name} simulation")
            return True
        from .bot import Stop
        raise Stop("every open simulation is done", False)

    # ------------------------------------------------------------ one simulation
    def on_sim_stage(self, img):
        self.sim_menu_tries = 0
        stage = re.sub(r"\D", "", v.ocr(img, STAGE_NUMBER, whitelist="0123456789"))
        if stage:
            if self.sim_stage and stage != self.sim_stage:
                self.sim_losses = 0
            self.sim_stage = stage
        left = attempts_left(img, STAGE_ATTEMPTS)
        if left is None and ready_dimmed(img):
            left = 0   # the count didn't read, but Ready is greyed out: none left
        reason = self.sim_leaving(left)
        if reason:
            self.sim_finish(reason)
            self.click(BACK_BTN, "sim_stage", "Back (to the simulations)")
            return True
        pos = v.find(img, "btn_ready", READY_REGION, 0.8)
        if not pos:
            return False
        log.info("simulation %s (%s attempts left)", self.sim_label, "?" if left is None else left)
        self.sim_result_seen = False
        self.click(pos, "sim_stage", "Ready")
        return True

    def on_sim_prep(self, img):
        m = re.search(r"(all|aggressive|smart|shy|cute)\w*.*?stage\s*(\d+)", v.ocr(img, PREP_TITLE), re.I)
        if m:
            self.sim_current = SIM_KEYS[m.group(1).lower()]
            self.sim_entered = self.sim_current
            if self.sim_stage and m.group(2) != self.sim_stage:
                self.sim_losses = 0
            self.sim_stage = m.group(2)
        reason = self.sim_leaving(attempts_left(img, PREP_ATTEMPTS))
        if reason:
            self.sim_finish(reason)
            self.click(BACK_BTN, "sim_prep", "Back (leave this simulation)")
            return True
        self.node = self.sim_label   # Squad remembers "no helper offered" by node
        add = v.find(img, "add_helper", TEAM_GRID, 0.8)
        if add and self.no_helper_for != ("node", self.node):
            self.click(add, "sim_prep", "Add Helper")
            return True
        pos = v.find(img, "btn_deploy", BOTTOM_BUTTONS, 0.8)
        if not pos:
            return False
        self.sim_result_seen = False
        self.click(pos, "sim_prep", "Deploy")
        return True

    def on_sim_victory(self, img):
        if not self.sim_result_seen:
            self.sim_result_seen = True
            self.sim_losses = 0
            self.stages_cleared += 1
            self.runs = self.stages_cleared   # the session log's "runs"
            log.info("=== stage %s cleared · stages %d ===", self.sim_label, self.stages_cleared)
        return self.on_victory(img)

    def on_sim_defeat(self, img):
        if not self.sim_result_seen:
            self.sim_result_seen = True
            self.sim_losses += 1
            log.info("battle lost on %s (%d of %d tries)", self.sim_label, self.sim_losses, self.sim_attempts())
        retry = v.find(img, "btn_retry", (1450, 850, 470, 152), 0.8)
        nxt = v.find(img, "btn_next", (1450, 850, 470, 152), 0.8)
        at_limit = self.sim_losses >= self.sim_attempts()
        if nxt and (at_limit or not retry):
            self.click(nxt, "defeat", "Next (defeat)")
        elif retry:
            self.sim_result_seen = False   # Retry may go straight into the next battle
            self.click(retry, "defeat", "Retry")
        else:
            return False
        return True
