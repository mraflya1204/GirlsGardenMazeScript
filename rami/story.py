"""Story mode: Main Quest, node after node (cutscenes and battles), until the user stops it or
one battle has been lost too often.

The loop (screenshots in reference/story/):
  story menu      "Main Quest": Play Scenario (cutscene) or Start Quest (battle), whichever shows
  cutscene        the blue "‹" opens a row of buttons; ⏭ (blue = off, pink = on) plays it fast
  choice          two pink buttons on the right: the top one
  reward          "Obtained reward(s) below:" after a cutscene: OK
  quest prep      Add Helper (Normal mode, wherever the empty slot is), else Deploy
  squad           a helper whose element most of the team shares (no stat-debuff ▼ if
                  possible), then OK
  battle          as in Maze Dive: x3, then Skip
  victory/defeat  Next (a LEVEL UP pop-up over the victory: tap outside it)
Difficulty (Normal / Hard) is the user's: the bot never touches it.
"""
import logging
import re
import time

import cv2
import numpy as np

from . import vision as v

log = logging.getLogger("rami")

TITLE_REGION = (100, 0, 320, 100)            # the screen's name, top left
SCENE_CORNER = (1800, 10, 120, 110)           # the cutscene's "‹" (closed) or ✕ (row open)
SCENE_OPEN_BTN = (1860, 60)
SKIP_ICON = (1282, 38, 44, 44)                # ⏭ in the open row: blue = off, pink = on
SKIP_BTN = (1303, 60)
CHOICE_AREA = (1000, 350, 880, 330)           # where the two pink choice buttons appear
STORY_BUTTON_REGION = (1500, 870, 400, 120)   # Play Scenario / Start Quest
STORY_BUTTON_TEXT = (1510, 880, 330, 100)    # the menu button's text (Start Quest, Play Scenario, CLEAR)
STORY_NODE_REGION = (1560, 838, 220, 56)      # the pink "7-3" above that button
FALLBACK_ELEMENTS = ("Yellow", "Purple")   # helpers to look for when none matches the team
TAP_CONTINUE = (1490, 884)          # the chapter preview's "Tap to continue"
LEVEL_UP_DISMISS = (1750, 130)                # outside the LEVEL UP pop-up
BOTTOM_BUTTONS = (1500, 880, 420, 122)        # Deploy / OK
TEAM_GRID = (90, 560, 890, 320)               # the six girls on the Squad screen
TEAM_ICONS = [(362, 605), (650, 605), (937, 605), (362, 748), (650, 748), (937, 748)]
HELPER_ICON0 = (1176, 320)                    # first helper card's element icon
HELPER_PITCH = (183.6, 187)                   # next card right / next row down
HELPER_COLS, HELPER_ROWS = 4, 2
HELPER_CARD_FROM_ICON = (-64, 63)             # icon -> a safe point inside its card
DEBUFF_FROM_ICON = (-75, -30, 70, 60)         # the red ▼ (stat debuff), left of the icon

# Element icons, by the hue of their coloured disc (OpenCV hue 0-180)
ELEMENTS = [("Red", 160, 180), ("Red", 0, 6), ("Orange", 8, 22), ("Yellow", 23, 38),
            ("Green", 45, 80), ("Blue", 95, 125), ("Purple", 130, 158)]

STORY_OVERLAYS = [
    ("maintenance", "title_maintenance", (0, 60, 1920, 360)),
    ("defeat", "title_defeat", (200, 0, 1520, 300)),
    ("level_up", "title_level_up", (600, 150, 720, 140)),
    ("story_reward", "title_story_reward", (600, 170, 720, 110)),
    ("sale_popup", "btn_popup_x", (1700, 0, 220, 130)),
]
STORY_SCREENS = [
    ("battle", "hud_battle_turn", (1300, 0, 620, 80)),
    # Story battles draw TURN over the sky, not Maze Dive's dark bar: SKIP (lit or locked) says it too
    ("battle", "btn_skip", (1700, 55, 220, 80)),
    ("battle", "btn_skip_locked", (1700, 55, 220, 80)),
    ("victory", "btn_battle_report", (300, 840, 560, 162)),
    ("story_scene", "story_scene_btn", SCENE_CORNER),
    ("story_scene", "story_scene_close", SCENE_CORNER),
    ("story_menu", "title_main_quest", TITLE_REGION),
    ("story_menu", "title_story_event", TITLE_REGION),   # an event's story: the same menu
    ("squad", "title_squad", TITLE_REGION),
    ("quest_prep", "title_quest_preparation", (100, 0, 460, 100)),
    # end of a chapter: a preview of the next one, "Tap to continue"
    ("chapter_preview", "story_tap_continue", (1150, 800, 700, 160)),
    ("chapter_preview", "story_main_story", (1200, 100, 600, 140)),
    ("loading", "sys_loading", (760, 300, 400, 400)),
]
STORY_NAMES = {n for n, _, _ in STORY_OVERLAYS + STORY_SCREENS} | {"story_choice"}

TOP_BAR = (1030, 0, 890, 100)                 # premium-currency "+", home, mail, menu
BACK = (0, 0, 150, 100)
STORY_FORBIDDEN = {
    "story_menu": [TOP_BAR, BACK, (1410, 735, 420, 75), (1660, 100, 240, 65)],  # Rewards, Difficulty, Ranking
    "quest_prep": [TOP_BAR, BACK, (1280, 910, 235, 70), (1610, 650, 210, 230)],  # Winning Form., Power…Auto
    "squad": [TOP_BAR, BACK, (1315, 910, 210, 70), (990, 140, 820, 130)],        # Reset, filters, sort
    "story_scene": [(1380, 20, 410, 85)],                                       # Log, Auto, Settings, Fullscreen
    "victory": [(100, 890, 600, 85)],                                           # Home, Battle Report
    "level_up": [(100, 890, 1720, 90)],
    "defeat": [(100, 890, 600, 85), (1240, 340, 300, 460)],                    # Home, Battle Report, Student Info, Item List                                         # Home, Battle Report, Next
}


def element_of(img, pt):
    """The element of the round icon centred near pt, or None (no icon there)."""
    x, y = pt
    hsv = cv2.cvtColor(img[max(0, y - 14):y + 15, max(0, x - 14):x + 15], cv2.COLOR_BGR2HSV).reshape(-1, 3)
    vivid = hsv[(hsv[:, 1] > 120) & (hsv[:, 2] > 80)]
    if len(vivid) < 250:
        return None
    hue = float(np.median(vivid[:, 0]))
    return next((name for name, lo, hi in ELEMENTS if lo <= hue <= hi), None)


def choice_buttons(img):
    """The pink choice buttons of a cutscene, as the y of each one's middle (top first)."""
    x, y, w, h = CHOICE_AREA
    hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV)
    # pink, or the deeper red of a highlighted (hovered) choice
    pink = (((hsv[..., 0] >= 160) | (hsv[..., 0] <= 5)) & (hsv[..., 1] > 90)
            & (hsv[..., 2] > 200)).mean(axis=1) > 0.4
    bands, start = [], None
    for i, on in enumerate(list(pink) + [False]):
        if on and start is None:
            start = i
        elif not on and start is not None:
            if 40 <= i - start <= 130:   # a button is ~85 px tall (not a red wall)
                bands.append(y + (start + i) // 2)
            start = None
    return bands if len(bands) >= 2 else []


class StoryMixin:
    """The story screens' handlers, for Bot (self.story is True in story mode)."""

    def story_setup(self):
        self.node = None            # the node on the story menu, e.g. "7-3"
        self.node_kind = None       # "scenario" or "battle"
        self.node_played = False    # its button was pressed
        self.nodes_cleared = 0
        self.node_losses = 0        # battles lost on this node in a row
        self.no_helper_for = None   # ("node", n): Squad had no helper for node n: Deploy without

    def story_attempts(self):
        return max(1, int(self.s.get("story_attempts", 10)))

    def identify_story(self, img):
        for name, tpl, region in STORY_OVERLAYS:
            if v.match(img, tpl, region)[0] >= 0.8:
                return name
        # a choice is drawn over a cutscene, whose corner button shows: a pink fade between
        # screens has no corner button
        in_scene = max(v.match(img, t, SCENE_CORNER)[0] for t in ("story_scene_btn", "story_scene_close")) >= 0.8
        if in_scene and choice_buttons(img):
            return "story_choice"
        best, best_score = None, 0.0
        for name, tpl, region in STORY_SCREENS:
            score, _ = v.match(img, tpl, region)
            if score > best_score:
                best, best_score = name, score
        return best if best_score >= 0.8 else None

    def story_handlers(self):
        return {
            "story_menu": self.on_story_menu, "story_scene": self.on_story_scene,
            "story_choice": self.on_story_choice, "story_reward": self.on_story_reward,
            "quest_prep": self.on_story_prep, "squad": self.on_squad,
            "battle": self.on_battle, "victory": self.on_story_victory, "defeat": self.on_story_defeat,
            "level_up": self.on_level_up, "loading": lambda img: True,
            "maintenance": self.on_maintenance,
            "chapter_preview": self.on_chapter_preview,
            "sale_popup": self.on_sale_popup,
        }

    # ------------------------------------------------------------ the story menu
    def read_node(self, img):
        text = v.ocr(img, STORY_NODE_REGION, whitelist="0123456789-")
        m = re.search(r"(\d+)\s*-\s*(\d+)", text)
        return f"{m.group(1)}-{m.group(2)}" if m else None

    def on_story_menu(self, img):
        node = self.read_node(img)
        if node and node != self.node:
            if self.node and self.node_played:
                self.nodes_cleared += 1
                self.runs = self.nodes_cleared   # the session log's "runs"
                log.info("=== node %s cleared · nodes %d ===", self.node, self.nodes_cleared)
            self.node, self.node_played, self.node_losses = node, False, 0
        for kind, tpl, label in (("scenario", "btn_play_scenario", "Play Scenario"),
                                 ("battle", "btn_start_quest", "Start Quest")):
            pos = v.find(img, tpl, STORY_BUTTON_REGION, 0.8)
            if pos:
                self.node_kind = kind
                log.info("story node %s (%s)", self.node or "?", "cutscene" if kind == "scenario" else "battle")
                self.click(pos, "story_menu", label)
                self.node_played = True
                return True
        # The last node open is cleared and the next is still locked ("Unlocks in …"): the
        # button says CLEAR, and there is nothing left to play for now.
        if "CLEAR" in v.ocr(img, STORY_BUTTON_TEXT).upper():
            from .bot import Stop
            raise Stop("every open node is cleared (the next one isn't unlocked yet)", False)
        return False

    # ------------------------------------------------------------ cutscenes
    def skip_on(self, img):
        """True: ⏭ is pink (fast play on); False: blue (off); None: not visible."""
        x, y, w, h = SKIP_ICON
        hsv = cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2HSV).reshape(-1, 3)
        vivid = hsv[(hsv[:, 1] > 100) & (hsv[:, 2] > 120)]
        if len(vivid) < 200:
            return None
        hue = float(np.median(vivid[:, 0]))
        return True if hue >= 150 or hue <= 8 else False if 90 <= hue <= 125 else None

    def on_story_scene(self, img):
        if v.match(img, "story_scene_close", SCENE_CORNER)[0] >= 0.8:   # the row is open
            on = self.skip_on(img)
            if on is False:
                self.click(SKIP_BTN, "story_scene", "Skip (fast play)")
            return True  # on: the scene plays fast by itself
        self.click(SCENE_OPEN_BTN, "story_scene", "the scene menu")
        return True

    def on_story_choice(self, img):
        top = choice_buttons(img)[0]
        text = v.ocr(img, (1020, top - 32, 860, 64)) or "?"
        self.click((1440, top), "story_choice", f'top choice "{text}"')
        return True

    def on_story_reward(self, img):
        pos = v.find(img, "btn_ok_reward", (700, 840, 520, 120), 0.8)
        if not pos:
            return False
        self.click(pos, "story_reward", "OK (reward)")
        return True

    # ------------------------------------------------------------ battles
    def on_story_prep(self, img):
        add = v.find(img, "add_helper", TEAM_GRID, 0.8)
        if add and self.no_helper_for != ("node", self.node):
            self.click(add, "quest_prep", "Add Helper")
            return True
        pos = v.find(img, "btn_deploy", BOTTOM_BUTTONS, 0.8)
        if not pos:
            return False
        self.click(pos, "quest_prep", "Deploy")
        return True

    def story_team_elements(self, img):
        counts = {}
        for pt in TEAM_ICONS:
            e = element_of(img, pt)
            if e:
                counts[e] = counts.get(e, 0) + 1
        return counts

    def story_helper_cards(self, img):
        """[(icon point, element, debuffed)] for each helper card, in the list's order."""
        cards = []
        for row in range(HELPER_ROWS):
            for col in range(HELPER_COLS):
                pt = (round(HELPER_ICON0[0] + col * HELPER_PITCH[0]), round(HELPER_ICON0[1] + row * HELPER_PITCH[1]))
                if pt[1] + 20 > img.shape[0]:
                    continue
                e = element_of(img, pt)
                if not e:
                    continue
                dx, dy, w, h = DEBUFF_FROM_ICON
                debuff = bool(v.find(img, "story_debuff", (pt[0] + dx, pt[1] + dy, w, h), 0.85))
                cards.append((pt, e, debuff))
        return cards

    def story_pick_helper(self, img):
        """The helper whose element most of the team has (girls only); among those, the first
        without the stat-debuff ▼, else the first. No match: a Yellow helper, then a Purple one
        (again the first without the ▼), then the first without the ▼, then the first."""
        team = self.story_team_elements(img)
        cards = self.story_helper_cards(img)
        if not cards:
            return None, team
        for element, _ in sorted(team.items(), key=lambda kv: -kv[1]):
            same = [c for c in cards if c[1] == element]
            if same:
                return next((c for c in same if not c[2]), same[0]), team
        for element in FALLBACK_ELEMENTS:
            same = [c for c in cards if c[1] == element]
            if same:
                return next((c for c in same if not c[2]), same[0]), team
        return next((c for c in cards if not c[2]), cards[0]), team

    def on_squad(self, img):
        if v.find(img, "add_helper", TEAM_GRID, 0.8):
            card, team = self.story_pick_helper(img)
            if card is None:
                log.info("no helper offered — deploying without one")
                self.no_helper_for = ("node", self.node)
            else:
                (x, y), element, debuff = card
                n = [c[0] for c in self.story_helper_cards(img)].index(card[0]) + 1
                log.info("team elements: %s — helper %d (%s%s)", ", ".join(f"{k} {c}" for k, c in team.items()) or "none read",
                         n, element, ", stat debuff" if debuff else "")
                self.click((x + HELPER_CARD_FROM_ICON[0], y + HELPER_CARD_FROM_ICON[1]), "squad", f"helper {n} ({element})")
                return True
        pos = v.find(img, "btn_ok_squad", BOTTOM_BUTTONS, 0.8)
        if not pos:
            return False
        self.click(pos, "squad", "OK (squad)")
        return True

    def on_story_victory(self, img):
        self.node_losses = 0
        return self.on_victory(img)

    def on_story_defeat(self, img):
        # Story's Defeat has Retry where Maze Dive has Next
        label = "Retry"
        pos = v.find(img, "btn_retry", (1450, 850, 470, 152), 0.8)
        if not pos:
            label, pos = "Next (defeat)", v.find(img, "btn_next", (1450, 850, 470, 152), 0.8)
        if not pos:
            return False
        if self.last_action[0] != "defeat" or time.time() - self.last_action[1] > 10:
            self.node_losses += 1
            log.info("battle lost on %s (%d of %d tries)", self.node or "?", self.node_losses, self.story_attempts())
        if self.node_losses >= self.story_attempts():
            from .bot import Stop
            raise Stop(f"lost {self.node or 'this node'} {self.node_losses} times in a row", False)
        self.click(pos, "defeat", label)
        return True

    def on_chapter_preview(self, img):
        self.click(TAP_CONTINUE, "chapter_preview", "Tap to continue (next chapter)")
        return True

    def on_level_up(self, img):
        self.click(LEVEL_UP_DISMISS, "level_up", "outside the LEVEL UP pop-up")
        return True
