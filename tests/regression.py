"""Replay every saved screenshot through the bot, offline, and print what it would do.

    .venv/bin/python tests/regression.py [screenshot.png ...]

For each screenshot (default: all of reference/, reference/story/ in Story mode and
reference/simulation/ in Simulation mode): which screen the bot recognises, then
every click it would make, or the reason it would stop. Nothing touches the game: the
screenshot stands in for the live screen, and clicks are only recorded. Run it before and
after a change and compare the output to see exactly which screens behave differently.
"""
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402

from rami import bot as b  # noqa: E402


class _NoGame:
    def __init__(self, *a, **k):
        pass


class OfflineBot(b.Bot):
    """The real bot, with the screen frozen on one screenshot and clicks recorded."""

    def __init__(self, img, story=False, simulation=False):
        real_game = b.Game
        b.Game = _NoGame  # don't touch the display
        try:
            settings, relics, supports, helpers = b.load_config()
            super().__init__(settings, relics, supports, helpers, story=story, simulation=simulation)
        finally:
            b.Game = real_game
        self.img = img
        self.last_img = img
        self.actions = []

    def look(self):
        self.last_img = self.img
        return self.img

    def shop_look(self):
        return self.look()

    def wait(self, seconds):
        pass

    def check_stop(self):
        pass

    def click(self, pt, screen, label):
        for rect in b.FORBIDDEN.get(screen, []):
            if b.inside(pt, rect):
                raise b.Stop(f"refused to click {label} at {pt}: protected area on {screen}", True)
        self.actions.append(f"click {label} at {tuple(pt)}")
        if len(self.actions) > 200:
            raise b.Stop("more than 200 clicks on one frozen screen", True)


def replay(path):
    img = cv2.imread(str(path))
    if img is None:
        return [f"{path.name}: unreadable"]
    bot = OfflineBot(img, story=path.parent.name == "story",              # reference/story/: Story mode
                     simulation=path.parent.name == "simulation")    # reference/simulation/
    screen = bot.identify(img)
    out = [f"{path.name} -> {screen or 'unknown'}"]
    if screen is None:
        return out
    handler = bot.handlers().get(screen)  # the same table the real main loop uses
    if handler is None:
        return out + ["   (no handler)"]
    try:
        acted = handler(img)
        if not bot.actions:
            out.append("   waits" if acted else "   (does nothing)")
    except b.Stop as stop:
        bot.actions.append(f"STOP: {stop}")
    except b.ScreenChanged:
        bot.actions.append("(screen changed)")
    except Exception as err:  # a crash is a result too
        bot.actions.append(f"ERROR: {type(err).__name__}: {err}")
    # collapse repeats (the frozen shop screen repeats the same click) to keep diffs readable
    prev, n = None, 0
    for a in bot.actions + [None]:
        if a == prev:
            n += 1
            continue
        if prev is not None:
            out.append(f"   {prev}" + (f"  (x{n})" if n > 1 else ""))
        prev, n = a, 1
    return out


def main(paths):
    logging.disable(logging.CRITICAL)
    files = [Path(p) for p in paths] or (sorted((ROOT / "reference").glob("*.png"))
                                         + sorted((ROOT / "reference" / "story").glob("*.png"))
                                         + sorted((ROOT / "reference" / "simulation").glob("*.png")))
    for f in files:
        print("\n".join(replay(f)))


if __name__ == "__main__":
    main(sys.argv[1:])
