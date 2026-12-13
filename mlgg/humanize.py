"""Random variations so presses look like a person's finger, not a machine's.

Every press lands somewhere around the button's centre rather than on it (Bot.click picks the
spot), is held a slightly different time, with a slightly different fingertip size and
pressure, and the finger drifts by a pixel while down. If a press didn't take, the bot presses
again aiming closer to the centre each time (see spread_for).
"""
import random

SPREAD = 12.0         # reference px: how far off a button's centre a first press may land


def spread_for(attempt: int) -> float:
    """How far off the centre press number `attempt` (1, 2, …) of the same button may land: the
    full spread first, half on the second try, the exact centre from the third on."""
    return SPREAD if attempt <= 1 else SPREAD / 2 if attempt == 2 else 0.0


def spot(x, y, spread=SPREAD):
    """The point a finger actually lands on: around (x, y), most often within half the spread,
    never further than the spread."""
    if spread <= 0:
        return x, y
    dx = max(-spread, min(spread, random.gauss(0, spread / 2.2)))
    dy = max(-spread, min(spread, random.gauss(0, spread / 2.2)))
    return x + dx, y + dy


def hold():
    """How long a tap stays down (s): a quick tap is 60-120 ms."""
    return random.uniform(0.06, 0.12)


def gap(lo=0.008, hi=0.02):
    """A short random pause (s)."""
    return random.uniform(lo, hi)


def pressure(lo, hi):
    return random.randint(lo, hi)


def tip():
    """Fingertip contact radius in px."""
    return random.randint(2, 4)


def drift(x, y):
    """Where a resting finger is a moment later: it wobbles by up to a pixel."""
    return x + random.choice((-1, 0, 0, 1)), y + random.choice((-1, 0, 0, 1))
