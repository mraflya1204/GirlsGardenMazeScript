"""R.A.M.I.'s look in one place: colours, shapes, spacing and fonts (design tokens).

Widgets never use colour codes or font names of their own: they take them from here.
The palette and the rules behind it are in DESIGN_NOTES.md; `python -m rami.theme` prints
the contrast of every text/background pair that is used (WCAG 2.2 AA: 4.5:1 for text,
3:1 for large text and for the edges of controls).

Tk has no see-through widgets and no blur, so the "glass" cards are pre-blended: the card
tint mixed over the plum background at the alpha below, with a thin light edge and a soft
pink glow drawn by Pillow (rami/ui.py). The contrast is checked on the blended colour.
"""
import ctypes
import ctypes.util
import sys
import tkinter as tk
from tkinter import font as tkfont

from .paths import ASSET_DIR


# ---------------------------------------------------------------- colour helpers
def hex_rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def rgb_hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in rgb)


def mix(top, bottom, alpha):
    """`top` at `alpha` (0–1) over `bottom`: what a see-through layer looks like."""
    t, b = hex_rgb(top), hex_rgb(bottom)
    return rgb_hex([t[i] * alpha + b[i] * (1 - alpha) for i in range(3)])


def luminance(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in hex_rgb(c))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# ---------------------------------------------------------------- palette
# Base: deep plum-black, raised "glass" layers
BG = "#0f0a12"
CARD_TINT = "#291d33"            # the glass tint…
CARD_ALPHA = 0.42                # …at this opacity over BG
SURFACE = mix(CARD_TINT, BG, CARD_ALPHA)  # cards: the glass, pre-blended (#1a1220)
SURFACE_HI = "#241830"           # raised parts inside cards, inputs, hover
SURFACE_LO = "#140e19"           # sunken areas (the log)

# Pinks
PINK = "#ff5fa2"                 # primary buttons, active tab, focus ring
PINK_HI = "#ff7db4"              # its hover
PINK_LO = "#e2468a"              # its pressed state
PINK_SOFT = "#ffb3d1"            # highlights, sparkles
PINK_HOT = "#ff2e88"             # one focal point per screen at most

# Accents
LAVENDER = "#b79cff"
SKY = "#7fd8ff"                  # information, screen changes

# Meaning
MINT = "#6ee7b7"                 # running / success
PEACH = "#ffb86b"                # paused / warning
CORAL = "#ff6b81"                # stopped with a problem / error

# Text
TEXT = "#f8eef6"                 # main text
MUTED = "#c4b1c9"                # labels, secondary text
FAINT = "#a08ca6"                # timestamps, hints (still AA on every surface)
DISABLED = "#8a7890"             # disabled controls (readable, clearly "off")
ON_PINK = "#24081a"              # text on pink buttons (dark: white on pink fails AA)
ON_SEMANTIC = "#1a0d14"          # text on mint/peach/coral fills

# Edges and glow
BORDER = mix(PINK_SOFT, SURFACE, 0.16)       # thin light edge of cards
BORDER_HI = mix(PINK_SOFT, SURFACE, 0.5)     # edges of inputs and outlined buttons (3:1)
GLOW = PINK                                  # soft glow around cards…
GLOW_ALPHA = 0.16                            # …this strong at its brightest
SELECT = mix(PINK, SURFACE_LO, 0.35)         # selected text / list rows
SELECTED_FILL = mix(PINK, BG, 0.2)           # the active tab / filter chip (pink edge, soft-pink text)

# Old names (still used by settings_window.py until it is reworked)
ACCENT, ACCENT_HI = PINK, PINK_HI
GREEN, RED, AMBER = MINT, CORAL, PEACH


# ---------------------------------------------------------------- shape and spacing (px at 100 %)
RADIUS_CARD = 16
RADIUS_PILL = 999                # fully round ends
RADIUS_INPUT = 10
GLOW_SIZE = 10                   # how far the glow reaches outside a card
PAD = 20                         # window edge
GAP = 10                         # between cards
CARD_PAD = 14                    # inside a card

# Motion
ANIM_MS = 200                    # hover / press / pop (150–250 ms)
ANIM_STEP_MS = 16


# ---------------------------------------------------------------- fonts
FONT_FILES = ("MPLUSRounded1c-Regular.ttf", "MPLUSRounded1c-Bold.ttf",
              "MPLUSRounded1c-ExtraBold.ttf", "MochiyPopOne-Regular.ttf")
BODY_FAMILIES = ("Rounded Mplus 1c", "M PLUS Rounded 1c", "Zen Maru Gothic", "Nunito",
                 "Noto Sans", "Cantarell", "DejaVu Sans", "Segoe UI")
HEAVY_FAMILIES = ("Rounded Mplus 1c ExtraBold", "M PLUS Rounded 1c ExtraBold")
TITLE_FAMILIES = ("Mochiy Pop One",)
# role: (size in points, bold, which families) — a little larger than before: rounded
# letters look smaller than Noto Sans at the same size
FONT_ROLES = {
    "body":   (11, False, "body"),
    "small":  (9, True, "body"),     # card labels, chips (bold, upper case)
    "hint":   (9, False, "body"),
    "button": (11, True, "body"),
    "log":    (10, False, "body"),
    "head":   (14, True, "heavy"),
    "value":  (20, True, "heavy"),   # big numbers on the cards
    "title":  (21, False, "title"),  # "R.A.M.I." only
}
fonts = {}                       # role -> tkfont.Font, after init()
scale = 1.0                      # display scaling (1.0 = 96 dpi)


def load_font_files():
    """Make the bundled fonts usable by this process only (nothing is installed).
    Must run before the first tk.Tk(). Returns how many files were loaded."""
    folder = ASSET_DIR / "fonts"
    files = [folder / f for f in FONT_FILES if (folder / f).exists()]
    loaded = 0
    try:
        if sys.platform == "win32":
            add = ctypes.windll.gdi32.AddFontResourceExW
            add.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_void_p]
            for f in files:
                loaded += add(str(f), 0x10, None) > 0  # FR_PRIVATE
        else:
            try:  # the usual name first: find_library runs ldconfig, which is slow
                fc = ctypes.CDLL("libfontconfig.so.1")
            except OSError:
                fc = ctypes.CDLL(ctypes.util.find_library("fontconfig") or "libfontconfig.so")
            fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
            for f in files:
                loaded += bool(fc.FcConfigAppFontAddFile(None, str(f).encode()))
    except (OSError, AttributeError):
        pass  # no fontconfig/gdi: the fallbacks below are used
    return loaded


def px(n):
    """A size in pixels at 100 %, scaled for this display."""
    return max(1, round(n * scale))


def init(root):
    """Pick the fonts and the display scale. Call once, right after tk.Tk()."""
    global scale
    # Tk's own scale (pixels per point; Windows sets it from the display's DPI): shapes then
    # grow with the text. 96 dpi = 100 %.
    scale = max(1.0, float(root.tk.call("tk", "scaling")) * 72 / 96)
    have = set(tkfont.families(root))
    pick = {"body": next((f for f in BODY_FAMILIES if f in have), "TkDefaultFont")}
    heavy = next((f for f in HEAVY_FAMILIES if f in have), None)  # Windows lists ExtraBold by name
    pick["heavy"] = heavy or pick["body"]                           # Linux: the Bold file instead
    pick["title"] = next((f for f in TITLE_FAMILIES if f in have), pick["heavy"])
    for role, (size, bold, fam) in FONT_ROLES.items():
        # the ExtraBold and Mochiy families are already heavy: no synthetic bold on top
        weight = "bold" if bold and (fam == "body" or (fam == "heavy" and not heavy)) else "normal"
        if role in fonts:
            fonts[role].configure(family=pick[fam], size=size, weight=weight)
        else:
            fonts[role] = tkfont.Font(root, name=f"rami_{role}", family=pick[fam], size=size, weight=weight)
    root.option_add("*Font", fonts["body"])
    return pick


def font(role):
    return fonts[role]


# ---------------------------------------------------------------- reduced motion
def reduced_motion():
    """True if the desktop asks for less animation (Windows: client-area animations off;
    KDE: animation speed "instant"; GNOME: animations off). RAMI_MOTION=1 / 0 overrides it."""
    import os
    if os.environ.get("RAMI_MOTION") in ("0", "1"):
        return os.environ["RAMI_MOTION"] == "0"
    try:
        if sys.platform == "win32":
            on = ctypes.c_int(1)
            ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)  # SPI_GETCLIENTAREAANIMATION
            return not on.value
        import configparser
        from pathlib import Path
        kde = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "kdeglobals"
        if kde.exists():
            cp = configparser.ConfigParser(strict=False, interpolation=None)
            cp.read(kde, encoding="utf-8")
            if cp.has_option("KDE", "AnimationDurationFactor"):
                return float(cp.get("KDE", "AnimationDurationFactor")) == 0
        import subprocess
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"],
                             capture_output=True, text=True, timeout=2).stdout.strip()
        return out == "false"
    except Exception:
        return False


# ---------------------------------------------------------------- contrast report
# (foreground, background, minimum, what it is)
PAIRS = [
    (TEXT, BG, 4.5, "text on the window"),
    (MUTED, BG, 4.5, "secondary text on the window"),
    (FAINT, BG, 4.5, "hints on the window"),
    (TEXT, SURFACE, 4.5, "text on cards"),
    (MUTED, SURFACE, 4.5, "labels on cards"),
    (FAINT, SURFACE, 4.5, "hints on cards"),
    (TEXT, SURFACE_HI, 4.5, "text on raised parts / inputs"),
    (MUTED, SURFACE_HI, 4.5, "labels on raised parts"),
    (FAINT, SURFACE_LO, 4.5, "log timestamps"),
    (TEXT, SURFACE_LO, 4.5, "log text"),
    (DISABLED, BG, 3.0, "disabled controls (readable)"),
    (DISABLED, SURFACE, 3.0, "disabled controls on cards"),
    (ON_PINK, PINK, 4.5, "button text on pink"),
    (ON_PINK, PINK_HI, 4.5, "button text on pink (hover)"),
    (ON_PINK, PINK_LO, 4.5, "button text on pink (pressed)"),
    (PINK, BG, 3.0, "pink edges / focus ring on the window"),
    (PINK, SURFACE, 3.0, "pink edges / focus ring on cards"),
    (PINK_SOFT, SURFACE, 4.5, "soft-pink text on cards"),
    (PINK_HOT, BG, 3.0, "hot-pink focal shape"),
    (LAVENDER, SURFACE_LO, 4.5, "lavender log text"),
    (SKY, SURFACE_LO, 4.5, "sky log text (screens)"),
    (MINT, SURFACE, 4.5, "mint text (running)"),
    (PEACH, SURFACE, 4.5, "peach text (paused)"),
    (CORAL, SURFACE, 4.5, "coral text (error)"),
    (MINT, SURFACE_LO, 4.5, "mint log text"),
    (PEACH, SURFACE_LO, 4.5, "peach log text"),
    (CORAL, SURFACE_LO, 4.5, "coral log text"),
    (ON_SEMANTIC, MINT, 4.5, "text on mint"),
    (ON_SEMANTIC, PEACH, 4.5, "text on peach"),
    (ON_SEMANTIC, CORAL, 4.5, "text on coral"),
    (TEXT, SELECT, 4.5, "selected text"),
    (PINK_SOFT, SELECTED_FILL, 4.5, "active tab / chip text"),
    (MUTED, BG, 4.5, "inactive tab / chip text"),
    (PEACH, mix(PEACH, SURFACE, 0.12), 4.5, "peach banner title (paused)"),
    (CORAL, mix(CORAL, SURFACE, 0.12), 4.5, "coral banner title (stopped with a problem)"),
    (TEXT, mix(CORAL, SURFACE, 0.12), 4.5, "banner text"),
    (PINK_SOFT, mix(PEACH, SURFACE, 0.12), 4.5, "banner action links"),
    (ON_PINK, PINK, 3.0, "switch knob on its track (on)"),
    (MUTED, SURFACE_HI, 3.0, "switch knob on its track (off)"),
    (LAVENDER, BG, 4.5, "dry-run status text"),
    (BORDER_HI, SURFACE, 3.0, "edges of inputs / outlined buttons on cards"),
    (BORDER_HI, BG, 3.0, "edges of outlined buttons on the window"),
]


def report():
    worst = None
    rows = []
    for fg, bg, need, what in PAIRS:
        c = contrast(fg, bg)
        ok = c >= need
        rows.append(f"{'ok ' if ok else 'LOW'}  {c:5.2f}:1 (needs {need}:1)  {fg} on {bg}  {what}")
        if not ok:
            worst = worst or what
    return rows, worst is None


if __name__ == "__main__":
    lines, ok = report()
    print("\n".join(lines))
    print("\nall pairs pass" if ok else "\nSOME PAIRS FAIL")
    print(f"glass check: {CARD_TINT} at {CARD_ALPHA} over {BG} = {mix(CARD_TINT, BG, CARD_ALPHA)} (SURFACE {SURFACE})")
    sys.exit(0 if ok else 1)
