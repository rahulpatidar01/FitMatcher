"""Deterministic, explainable outfit scoring. Feedback is returned as translation codes."""
import colorsys

import cv2
import numpy as np

from ai.colour_detection import colour_family, colour_name
from ai.occasion_profile import occasion_fit, reasons
from ai.style_detection import FORMALITY

TOPS = {"shirt", "tshirt", "top", "kurti", "kurta", "polo", "hoodie"}
BLOUSE = {"blouse"}  # worn with saree / lehenga, or with a skirt or palazzo
BOTTOMS = {"jeans", "trousers", "pants", "shorts", "skirt", "palazzo", "leggings", "pyjama", "dhoti"}
WHOLE = {"dress", "gown", "salwar", "sherwani", "lehenga", "saree", "suit", "kurta_set", "anarkali", "jumpsuit",
         "coord_set"}  # one piece or set that is a look on its own (saree also needs a blouse)
OUTER = {"jacket", "coat", "blazer", "nehru_jacket"}
OCCASIONS = {  # target formality, favoured styles
    "college": (2.0, {"casual", "streetwear"}), "office": (4.0, {"formal", "semiformal"}),
    "business": (5.0, {"formal"}), "casual": (2.0, {"casual", "streetwear"}),
    "party": (3.8, {"partywear", "semiformal"}), "wedding": (4.5, {"ethnic", "partywear", "formal"}),
    "festival": (4.0, {"ethnic", "partywear"}), "travel": (1.8, {"casual", "sportswear"}),
    "sports": (1.0, {"sportswear"}), "date": (3.3, {"semiformal", "partywear", "casual"}),
    "formal": (5.0, {"formal"}), "daily": (2.3, {"casual", "semiformal"}),
}


def _look(item):
    """Lightness 0-100, colourfulness and hue of an item's measured colour."""
    h = item["dominant_colour"]
    pixel = np.array([[[int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]]], np.float32)
    light, a, b = (float(v) for v in cv2.cvtColor(pixel, cv2.COLOR_RGB2LAB)[0, 0])
    r, g, bl = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return {"L": light, "C": float(np.hypot(a, b)), "hue": colorsys.rgb_to_hls(r, g, bl)[0] * 360}


def _name(item):
    return colour_name(item["dominant_colour"])


def _is_denim(item):
    blue = _name(item) in ("blue", "lightblue", "navy")
    if item["category"] == "jeans":
        return True
    return blue and item.get("texture") == "textured" and item["category"] in ("shirt", "jacket", "skirt", "shorts")


def _is_neutral(item):
    # Blue denim behaves like a neutral in practice.
    return colour_family(_name(item)) == "neutral" or (_is_denim(item) and _name(item) in ("blue", "lightblue"))


def _temperature(item):
    name = _name(item)
    if name in ("brown", "beige", "red", "orange", "yellow", "maroon", "pink", "olive"):
        return "warm"
    return "cool" if name in ("blue", "lightblue", "navy", "teal", "green", "purple") else "plain"


def _hue_gap(a, b):
    diff = abs(a - b)
    return min(diff, 360 - diff)


def pair_colour(a, b):
    """0-100 from the two measured colours, so different shades give different scores."""
    x, y = _look(a), _look(b)
    gap = _hue_gap(x["hue"], y["hue"])
    contrast = abs(x["L"] - y["L"])
    na, nb = _is_neutral(a), _is_neutral(b)
    if na and nb:
        score = 79.0
    elif na or nb:
        score = 82.0
    else:
        score = float(np.interp(gap, [0, 20, 45, 75, 100, 140, 180], [78, 80, 76, 52, 49, 59, 74]))
        score -= max(0.0, x["C"] + y["C"] - 100) * 0.12  # two very loud colours
    score += float(np.interp(contrast, [0, 6, 14, 28, 45, 60, 100], [-10, -6, 0, 9, 14, 15, 11]))
    if {_temperature(a), _temperature(b)} == {"warm", "cool"} and (na or nb):
        score += 4
    return max(0.0, min(100.0, score))


def pair_note(a, b):
    """One specific observation about two pieces: translation code plus the pieces."""
    x, y = _look(a), _look(b)
    contrast = abs(x["L"] - y["L"])
    same_hue = _hue_gap(x["hue"], y["hue"]) < 30 and min(x["C"], y["C"]) > 8
    if _is_denim(a) and _is_denim(b) and contrast < 22:
        code = "double_denim"
    elif contrast < 12:
        code = "low_contrast"
    elif not _is_neutral(a) and not _is_neutral(b) and 70 < _hue_gap(x["hue"], y["hue"]) < 150:
        code = "clash"
    elif {_temperature(a), _temperature(b)} == {"warm", "cool"}:
        code = "warm_cool"
    elif same_hue:
        code = "tonal"
    elif contrast >= 38:
        code = "high_contrast"
    elif _is_neutral(a) != _is_neutral(b):
        code = "neutral_accent"
    else:
        code = "soft_contrast"
    piece = lambda i: {"colour": _name(i), "category": i["category"]}
    return {"code": code, "a": piece(a), "b": piece(b)}


def formality(item):
    """Style sets the base; dark plain pieces read dressier, denim and prints more relaxed."""
    value = FORMALITY[item["style"]] + float(np.interp(_look(item)["L"], [0, 20, 50, 80, 100], [0.5, 0.35, 0, -0.15, 0]))
    if _is_denim(item):
        value -= 0.25
    if item["pattern"] != "plain":
        value -= 0.2
    return value


def _pairs(items):
    core = TOPS | BOTTOMS | {"dress"}
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            yield a, b, 2 if a["category"] in core and b["category"] in core else 1


def _weighted(items, fn, single):
    values = [(fn(a, b), w) for a, b, w in _pairs(items)]
    return sum(v * w for v, w in values) / sum(w for _, w in values) if values else single


def pair_style(a, b):
    gap = abs(formality(a) - formality(b))
    score = 98 - gap * 15
    if a["style"] != b["style"] and {"ethnic", "sportswear"} & {a["style"], b["style"]}:
        score -= 15
    return max(15, score)


def pair_pattern(a, b):
    pa, pb = a["pattern"], b["pattern"]
    if pa == "plain" and pb == "plain":
        textured = (a.get("texture") == "textured") + (b.get("texture") == "textured")
        return [90, 94, 88][textured]
    if "plain" in (pa, pb):
        return 98
    return 55 if pa == pb else 38


def occasion_score(items, occasion):
    """How right these clothes are for the occasion: by kind of clothing first (a lehenga is a wedding outfit,
    not an office one), then moved by how plain or heavily worked the photo shows the piece to be."""
    return occasion_fit(items, occasion, OCCASIONS)


def balance_score(items):
    loud = sum(1 for i in items if i["pattern"] != "plain" or not _is_neutral(i))
    looks = [_look(i) for i in items]
    spread = max(x["L"] for x in looks) - min(x["L"] for x in looks)
    score = {0: 82, 1: 88, 2: 76}.get(loud, 76 - (loud - 2) * 18)
    if len(items) > 1:
        score += float(np.interp(spread, [0, 8, 20, 40, 60, 100], [-12, -7, 2, 11, 12, 8]))
        # Lighter on top, darker below usually looks grounded.
        top = next((_look(i) for i in items if i["category"] in TOPS), None)
        bottom = next((_look(i) for i in items if i["category"] in BOTTOMS), None)
        if top and bottom:
            score += max(-3.0, min(3.0, (top["L"] - bottom["L"]) * 0.08))
    if sum(_is_denim(i) for i in items) > 1:
        score -= 5
    return max(10, min(100, score))


def shoe_tip(items):
    names = {_name(i) for i in items}
    bottom = next((i for i in items if i["category"] in BOTTOMS), items[-1])
    light = _look(bottom)["L"]
    if light < 25:
        return "shoes_white"
    if names & {"brown", "beige", "olive"}:
        return "shoes_brown"
    return "shoes_white" if light > 50 else "shoes_black"


def evaluate(items, occasion, weights):
    """items: dicts with id, category, dominant_colour, pattern, style and optionally texture."""
    parts = {
        "colour": _weighted(items, pair_colour, 80),
        "style": _weighted(items, pair_style, 80),
        "pattern": _weighted(items, pair_pattern, 85),
        "occasion": occasion_score(items, occasion),
        "balance": balance_score(items),
    }
    categories = {i["category"] for i in items}
    complete = bool(categories & (WHOLE - {"saree"})) or bool(categories & TOPS and categories & BOTTOMS) \
        or bool("saree" in categories and categories & BLOUSE) or bool(categories & BLOUSE and categories & {"skirt", "palazzo"})
    total = sum(parts[k] * weights[k] for k in parts) / sum(weights[k] for k in parts)
    total = min(total, 40 + 0.65 * parts["occasion"])   # clothes that do not suit the occasion cannot rate well
    parts = {k: round(v) for k, v in parts.items()}

    neutrals = sum(_is_neutral(i) for i in items)
    lights = [_look(i)["L"] for i in items]
    spread = max(lights) - min(lights)
    pairs = sorted(_pairs(items), key=lambda p: -p[2])
    notes = [pair_note(a, b) for a, b, _ in pairs[:2]]

    strengths, improvements = [], []
    if len(items) > 1:
        if parts["colour"] >= 88:
            strengths.append("colour_great")
        if neutrals and neutrals < len(items):
            strengths.append("neutral_base")
        if spread > 35:
            strengths.append("contrast")
        if parts["style"] >= 90:
            strengths.append("style_match")
        if parts["pattern"] >= 92:
            strengths.append("pattern_balance")
        if parts["balance"] >= 90:
            strengths.append("balanced")
    if parts["occasion"] >= 80:
        strengths.append("occasion_fit")

    if not complete:
        improvements.append("incomplete")
    if parts["colour"] < 70:
        improvements.append("neutral_swap")
    if len(items) > 1 and spread < 14:
        improvements.append("add_contrast")
    if parts["style"] < 70:
        improvements.append("align_style")
    if sum(i["pattern"] != "plain" for i in items) > 1:
        improvements.append("one_pattern")
    if parts["occasion"] < 70:
        improvements.append("occasion_weak")
    if len(items) - neutrals > 1 and parts["balance"] < 85:
        improvements.append("tone_down")
    if "shoes" not in categories:
        improvements.append(shoe_tip(items))
    if OCCASIONS[occasion][0] >= 3.5 and "accessory" not in categories:
        improvements.append("add_accessory")

    suitable = sorted(OCCASIONS, key=lambda o: -occasion_score(items, o))
    return {"total": round(total), **parts, "notes": notes, "occasion_notes": reasons(items, occasion, OCCASIONS),
            "strengths": strengths, "improvements": improvements,
            "suitable": [o for o in suitable if occasion_score(items, o) >= 60][:4],
            "occasion_code": occasion}