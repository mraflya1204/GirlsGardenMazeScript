"""Seeing the game: template matching, colour checks and OCR."""
import difflib
import re
from pathlib import Path

import cv2
import numpy as np
import pytesseract

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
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


def find(img, name, region=None, threshold=0.85):
    """Find a template. Returns (x, y) of its centre in full-image coords, or None."""
    score, pos = match(img, name, region)
    return pos if score >= threshold else None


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


def ocr(img, region, invert=False, whitelist=None, psm=7) -> str:
    g = cv2.cvtColor(crop(img, region), cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    _, b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if invert:
        b = 255 - b
    cfg = f"--psm {psm}" + (f" -c tessedit_char_whitelist={whitelist}" if whitelist else "")
    return pytesseract.image_to_string(b, config=cfg).strip()


def ocr_int(img, region, invert=False):
    txt = ocr(img, region, invert=invert, whitelist="0123456789,")
    digits = re.sub(r"\D", "", txt)
    return int(digits) if digits else None


def find_word(img, word, min_ratio=0.8):
    """Find a word anywhere on screen with OCR. Returns its centre or None."""
    data = pytesseract.image_to_data(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), config="--psm 11",
                                     output_type=pytesseract.Output.DICT)
    best, pos = 0.0, None
    for i, txt in enumerate(data["text"]):
        t = re.sub(r"[^a-z]", "", txt.lower())
        if not t:
            continue
        r = difflib.SequenceMatcher(None, t, word.lower()).ratio()
        if r > best:
            best = r
            pos = (data["left"][i] + data["width"][i] // 2, data["top"][i] + data["height"][i] // 2)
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
