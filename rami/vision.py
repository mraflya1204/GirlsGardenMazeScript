"""Seeing the game: template matching, colour checks and OCR."""
import difflib
import re
from pathlib import Path

import cv2
import numpy as np
import pytesseract

from .config import RELIC_ICONS
from .paths import TEMPLATE_DIR  # noqa: E402
_cache: dict[str, np.ndarray] = {}
_masks: dict[str, np.ndarray | None] = {}


def template(name: str) -> np.ndarray:
    if name not in _cache:
        img = cv2.imread(str(TEMPLATE_DIR / f"{name}.png"))
        if img is None:
            raise FileNotFoundError(TEMPLATE_DIR / f"{name}.png")
        _cache[name] = img
        # Optional <name>_mask.png: white = pixels that must match, black = ignore
        # (e.g. the SUPPORT ribbon, drawn over a different character every time).
        mask_path = TEMPLATE_DIR / f"{name}_mask.png"
        m = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE) if mask_path.exists() else None
        _masks[name] = None if m is None else cv2.merge([m, m, m])
    return _cache[name]


def _match_map(hay, name):
    tpl = template(name)
    mask = _masks.get(name)
    res = cv2.matchTemplate(hay, tpl, cv2.TM_CCOEFF_NORMED, mask=mask)
    return np.nan_to_num(res, nan=0.0, posinf=0.0, neginf=0.0)


def crop(img, region):
    x, y, w, h = region
    return img[y:y + h, x:x + w]


# ---------------------------------------------------------------- relic icons on the route map
_ICON_NAVY = np.array([91, 55, 37])   # the icon boxes' dark navy inside (BGR)


def icon_boxes(strip):
    """The relic-icon boxes in a strip of the screen: (x, y, w, h), left to right. Found by
    their navy inside (about 44 px square), which stays one shape whatever the glyph is."""
    d = np.abs(strip.astype(int) - _ICON_NAVY).sum(axis=2)
    n, _, st, _ = cv2.connectedComponentsWithStats((d < 45).astype(np.uint8))
    return sorted(tuple(int(a) for a in st[i][:4]) for i in range(1, n)
                  if 36 <= st[i][2] <= 50 and 36 <= st[i][3] <= 50 and st[i][4] > 500)


def relic_icons(img, region):
    """Names of the relic icons in region, left to right. An icon that isn't clearly one of
    RELIC_ICONS (best match under 0.85, or too close to the runner-up) is left out."""
    strip = crop(img, region)
    names = []
    for x, y, w, h in icon_boxes(strip):
        box = cv2.resize(strip[y:y + h, x:x + w], (44, 44), interpolation=cv2.INTER_AREA)
        scores = sorted(((float(cv2.matchTemplate(box, template(f"relic_{n.lower()}")[4:40, 4:40],
                                                  cv2.TM_CCOEFF_NORMED).max()), n) for n in RELIC_ICONS), reverse=True)
        if scores[0][0] >= 0.85 and scores[0][0] - scores[1][0] >= 0.06:
            names.append(scores[0][1])
    return names


RESCALES = (0.96, 1.04, 0.94, 1.06, 0.92, 1.08)  # tried only when the normal size fails


def find(img, name, region=None, threshold=0.85):
    """Find a template. Returns (x, y) of its centre in full-image coords, or None.
    Buttons are sometimes drawn a little smaller or bigger (pressed / pulsing), so if the
    normal size doesn't match, slightly rescaled copies of the template are tried."""
    score, pos = match(img, name, region)
    if score >= threshold:
        return pos
    tpl, mask = template(name), _masks.get(name)
    hay = crop(img, region) if region else img
    ox, oy = (region[0], region[1]) if region else (0, 0)
    for s in RESCALES:
        t2 = cv2.resize(tpl, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        if t2.shape[0] > hay.shape[0] or t2.shape[1] > hay.shape[1]:
            continue
        m2 = None if mask is None else cv2.resize(mask, (t2.shape[1], t2.shape[0]), interpolation=cv2.INTER_NEAREST)
        res = np.nan_to_num(cv2.matchTemplate(hay, t2, cv2.TM_CCOEFF_NORMED, mask=m2), nan=0.0, posinf=0.0, neginf=0.0)
        _, best, _, loc = cv2.minMaxLoc(res)
        if best >= threshold:
            return (ox + loc[0] + t2.shape[1] // 2, oy + loc[1] + t2.shape[0] // 2)
    return None


def match(img, name, region=None):
    """Best match score (0..1) and centre position of a template."""
    tpl = template(name)
    ox, oy = 0, 0
    hay = img
    if region:
        ox, oy = region[0], region[1]
        hay = crop(img, region)
    if hay.shape[0] < tpl.shape[0] or hay.shape[1] < tpl.shape[1]:
        return 0.0, None
    res = _match_map(hay, name)
    _, score, _, loc = cv2.minMaxLoc(res)
    th, tw = tpl.shape[:2]
    return float(score), (ox + loc[0] + tw // 2, oy + loc[1] + th // 2)


def find_all(img, name, region=None, threshold=0.85):
    """Every place a template appears (centres), strongest first, without near-duplicates."""
    tpl = template(name)
    ox, oy = (region[0], region[1]) if region else (0, 0)
    hay = crop(img, region) if region else img
    if hay.shape[0] < tpl.shape[0] or hay.shape[1] < tpl.shape[1]:
        return []
    res = _match_map(hay, name)
    th, tw = tpl.shape[:2]
    ys, xs = np.where(res >= threshold)
    hits = sorted(zip(res[ys, xs], xs, ys), reverse=True)
    out = []
    for _, x, y in hits:
        c = (ox + int(x) + tw // 2, oy + int(y) + th // 2)
        if all(abs(c[0] - p[0]) > tw // 2 or abs(c[1] - p[1]) > th // 2 for p in out):
            out.append(c)
    return out


def mean_bgr(img, region):
    return crop(img, region).reshape(-1, 3).mean(0)


def mean_brightness(img, region):
    return float(cv2.cvtColor(crop(img, region), cv2.COLOR_BGR2GRAY).mean())


# Width of the game window the current picture was captured from. Pictures from a smaller
# window are scaled up to 1920 wide and come out soft; text is then sharpened before reading
# (tested on the saved screens shrunk to 1280/1080/960/800 wide). Full-size reading is unchanged.
REF_WIDTH = 1920
source_width = REF_WIDTH
SHARPEN_BELOW = 0.87  # sharpen when the window is narrower than this share of REF_WIDTH


def set_source_width(width):
    global source_width
    source_width = width or REF_WIDTH


def ocr(img, region, invert=False, whitelist=None, psm=7) -> str:
    g = cv2.cvtColor(crop(img, region), cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    cfg = f"--psm {psm}" + (f" -c tessedit_char_whitelist={whitelist}" if whitelist else "")

    def read(gray):
        _, b = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        return pytesseract.image_to_string(255 - b if invert else b, config=cfg).strip()

    if source_width < REF_WIDTH * SHARPEN_BELOW:  # unsharp mask for an upscaled (soft) picture
        text = read(cv2.addWeighted(g, 3.0, cv2.GaussianBlur(g, (0, 0), 3), -2.0, 0))
        if text:
            return text  # sharpening can wipe out tiny labels (e.g. "x1"): then read as before
    return read(g)


def ocr_int(img, region, invert=False):
    txt = ocr(img, region, invert=invert, whitelist="0123456789,")
    digits = re.sub(r"\D", "", txt)
    return int(digits) if digits else None


def words_on_screen(img):
    """Every word OCR finds on the whole screen, as (lowercase letters, centre)."""
    data = pytesseract.image_to_data(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), config="--psm 11",
                                     output_type=pytesseract.Output.DICT)
    out = []
    for i, txt in enumerate(data["text"]):
        t = re.sub(r"[^a-z]", "", txt.lower())
        if t:
            out.append((t, (data["left"][i] + data["width"][i] // 2,
                            data["top"][i] + data["height"][i] // 2)))
    return out


def words_in_area(img, region):
    """Like words_on_screen, for one area, read enlarged with button borders erased first
    (Tesseract skips text that sits inside a box)."""
    c = crop(img, region)
    g = cv2.cvtColor(c, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(g, 40, 120)
    lines = (cv2.morphologyEx(edges, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (60, 1)))
             | cv2.morphologyEx(edges, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40))))
    c = cv2.inpaint(c, cv2.dilate(lines, np.ones((7, 7), np.uint8)), 5, cv2.INPAINT_TELEA)
    g = cv2.resize(cv2.cvtColor(c, cv2.COLOR_BGR2GRAY), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    data = pytesseract.image_to_data(g, config="--psm 11", output_type=pytesseract.Output.DICT)
    out = []
    for i, txt in enumerate(data["text"]):
        t = re.sub(r"[^a-z]", "", txt.lower())
        if t:
            out.append((t, (region[0] + (data["left"][i] + data["width"][i] // 2) // 2,
                            region[1] + (data["top"][i] + data["height"][i] // 2) // 2)))
    return out


def button_words(img, region):
    """Find button-shaped boxes in an area and read each one on its own (tight crops read
    reliably, whatever the button colour). Returns (lowercase text, centre) per button."""
    c = crop(img, region)
    edges = cv2.Canny(cv2.cvtColor(c, cv2.COLOR_BGR2GRAY), 40, 120)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if 120 <= w <= 600 and 45 <= h <= 150 and w > 1.5 * h:
            if not any(abs(x - bx) < 15 and abs(y - by) < 15 for bx, by, _, _ in boxes):
                boxes.append((x, y, w, h))
    out = []
    for x, y, w, h in boxes:
        inner = c[y + 8:y + h - 8, x + 10:x + w - 10]
        g = cv2.cvtColor(inner, cv2.COLOR_BGR2GRAY)
        _, th = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        if (th == 0).mean() < 0.5:  # mostly light: text is dark already
            pass
        else:
            th = 255 - th                # light text on a coloured button -> dark on white
        th = cv2.copyMakeBorder(th, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
        txt = re.sub(r"[^a-z]", "", pytesseract.image_to_string(th, config="--psm 7").lower())
        if txt:
            out.append((txt, (region[0] + x + w // 2, region[1] + y + h // 2)))
    return out


def word_matches(words, word, min_ratio=0.8):
    """Centres of the words similar enough to `word` (1.0 = exact)."""
    return [pos for t, pos in words
            if difflib.SequenceMatcher(None, t, word.lower()).ratio() >= min_ratio]


def find_word(img, word, min_ratio=0.8):
    """Find a word anywhere on screen with OCR. Returns its centre or None."""
    best, pos = 0.0, None
    for t, p in words_on_screen(img):
        r = difflib.SequenceMatcher(None, t, word.lower()).ratio()
        if r > best:
            best, pos = r, p
    return pos if best >= min_ratio else None


def find_words(img, region, words, min_ratio=0.8):
    """OCR a region; for each wanted word, the box (left, top, w, h) of its best match
    in full-image coordinates, or None."""
    x0, y0 = region[0], region[1]
    g = cv2.cvtColor(crop(img, region), cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    data = pytesseract.image_to_data(g, config="--psm 11", output_type=pytesseract.Output.DICT)
    out = {}
    for word in words:
        best, box = 0.0, None
        for i, txt in enumerate(data["text"]):
            t = re.sub(r"[^a-z]", "", txt.lower())
            if not t:
                continue
            r = difflib.SequenceMatcher(None, t, word.lower()).ratio()
            if r > best:
                best = r
                box = (x0 + data["left"][i] // 2, y0 + data["top"][i] // 2,
                       data["width"][i] // 2, data["height"][i] // 2)
        out[word] = box if best >= min_ratio else None
    return out


def best_name(text, names, min_ratio=0.75):
    """Fuzzy-match OCR text against a list of names. Returns (name, ratio) or (None, best)."""
    t = re.sub(r"[^a-z ]", "", text.lower()).strip()
    best, best_r = None, 0.0
    for n in names:
        r = difflib.SequenceMatcher(None, t, n.lower()).ratio()
        # OCR often appends junk after the title; also compare against the same-length prefix
        r = max(r, difflib.SequenceMatcher(None, t[:len(n)], n.lower()).ratio())
        if r > best_r:
            best, best_r = n, r
    return (best, best_r) if best_r >= min_ratio else (None, best_r)
