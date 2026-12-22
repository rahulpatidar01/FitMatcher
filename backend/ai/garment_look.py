"""What a garment photo tells us about the garment itself.

1. dressiness(): 0 = plain everyday cloth, 1 = heavily worked / festive cloth. Built from visible embroidery
   and fine detail, shine (satin, sequins, gold zari), rich colour and printed patterns.
2. category_hints(): when the photo clearly looks like a different kind of clothing than the one the person
   picked (jeans picked as leggings, a top picked as trousers), say what it looks like. A suggestion only.

Both are measured from pixels (no external service), so they are approximate and always confirmable.
"""
import cv2
import numpy as np

from config import CATEGORIES

PATTERN_WORK = {"plain": 0.0, "stripes": 0.3, "checks": 0.3, "geometric": 0.4, "printed": 0.55, "floral": 0.65}

FAMILY = {
    "top": {"top", "blouse", "tshirt", "shirt", "kurti", "kurta", "polo", "hoodie"},
    "long_bottom": {"jeans", "trousers", "pants", "palazzo", "leggings", "pyjama", "dhoti"},
    "short_bottom": {"shorts", "skirt"},
    "shoes": {"shoes"},
    "full": {"dress", "gown", "saree", "lehenga", "anarkali"},
}
# These sets include trousers or a long top, so a "pants-like" or "shirt-like" photo can be right for them.
UNCHECKED = {"jumpsuit", "coord_set", "suit", "kurta_set", "sherwani", "salwar", "jacket", "coat", "blazer",
             "nehru_jacket", "accessory", "dupatta"}


def _family(category):
    return next((f for f, members in FAMILY.items() if category in members), None)


def dressiness(rgb, mask):
    """Returns (score 0-1, details) or None when the garment could not be cut out reliably."""
    inner = cv2.erode(mask.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0   # the outline is always an edge
    if inner.sum() < 600:
        return None
    gray = cv2.GaussianBlur(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (3, 3), 0)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    hue, sat, val = (hsv[..., i][inner].astype(np.float32) for i in range(3))

    # Embroidery, sequins and heavy work show up as many small edges inside the cloth.
    density = float((cv2.Canny(gray, 50, 130)[inner] > 0).mean())
    detail = float(np.interp(density, [0.02, 0.07, 0.16], [0, 0.5, 1]))

    # Shine: small bright, low-colour glints on a darker cloth, or gold thread on a non-gold cloth.
    glints = float(((val > np.percentile(val, 50) + 55) & (sat < 90)).mean())
    gold = float(((hue >= 12) & (hue <= 30) & (sat >= 70) & (val >= 150)).mean())
    zari = float(np.interp(gold, [0, 0.01, 0.06], [0, 0.5, 1])) if gold <= 0.35 else 0.0
    sheen = max(float(np.interp(glints, [0.005, 0.04, 0.12], [0, 0.5, 1])), zari)

    # Rich, saturated colour (maroon, emerald, royal blue) reads dressier than black, white or grey.
    richness = float(np.interp(float(sat.mean()), [40, 110, 190], [0, 0.5, 1]))
    return detail, sheen, richness


def combine(measured, pattern):
    detail, sheen, richness = measured
    work = PATTERN_WORK.get(pattern, 0.4)
    return round(0.42 * detail + 0.22 * sheen + 0.14 * richness + 0.22 * work, 2)


def leg_ratio(mask):
    """Width near the hem divided by the widest part of the upper body: ~0.6 tapered, ~0.9 straight, 1+ wide."""
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None
    crop = mask[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    h, w = crop.shape
    widths = crop.sum(axis=1) / w
    upper = float(widths[: max(1, int(h * 0.4))].max())
    hem = float(widths[int(h * 0.85): max(int(h * 0.97), int(h * 0.85) + 1)].mean())
    return hem / upper if upper > 0 else None


def category_hints(guess, confidence, denim, ratio):
    """{picked category: what the photo looks like} only where they clearly disagree."""
    if confidence < 0.45:
        return {}
    guess_family = _family(guess)
    legs = guess in ("trousers", "jeans")
    hints = {}
    for picked in CATEGORIES:
        if picked in UNCHECKED or picked == guess:
            continue
        family = _family(picked)
        if family is None:
            continue
        suggest = None
        if family != guess_family:
            weak_pair = guess_family == "short_bottom" and family == "long_bottom"   # capri / skirt look-alikes
            if guess_family in ("top", "long_bottom", "short_bottom", "shoes") and not weak_pair:
                if family != "full" or guess_family in ("long_bottom", "shoes"):
                    suggest = guess
        elif family == "long_bottom" and legs:
            if guess == "jeans" and picked in ("leggings", "palazzo", "pyjama", "dhoti"):
                suggest = "jeans"                      # denim-looking cloth is not leggings or palazzo
            elif ratio is not None and picked == "leggings" and ratio >= 1.05:
                suggest = "palazzo"                    # very wide legs
            elif ratio is not None and picked == "palazzo" and ratio <= 0.6:
                suggest = "leggings"                   # very narrow legs
        if suggest and suggest != picked:
            hints[picked] = suggest
    return hints