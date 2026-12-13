"""Small random variations so presses look like a person's finger, not a machine's.

Every press lands a pixel or two off the exact spot, is held a slightly different time, with
a slightly different fingertip size and pressure, and the finger drifts by a pixel while down.
The spread is kept small so even the smallest buttons the bot presses are never missed.
"""
import random

SPREAD = 2.0          # px (screen): how far off the exact spot a press may land


def spot(x, y, spread=SPREAD):
    """The point a finger actually lands on: near (x, y), most often very near."""
    dx = max(-spread, min(spread, random.gauss(0, spread / 2)))
    dy = max(-spread, min(spread, random.gauss(0, spread / 2)))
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
