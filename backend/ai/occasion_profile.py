"""How suitable each kind of clothing is for each occasion (0-100).

The table is what a stylist would say about the garment itself: a lehenga is for weddings and festivals and wrong
for the office, a T-shirt is for daily wear and wrong for a wedding. The photo then moves the score a little:
a plainer or heavier piece than usual for its type (see ai/garment_look.py).
"""
import numpy as np

from ai.style_detection import DEFAULT, FORMALITY

ORDER = ["college", "office", "business", "casual", "party", "wedding", "festival", "travel", "sports", "date", "formal", "daily"]
DRESSY = {"party", "wedding", "festival"}          # heavier work helps here
HALF_DRESSY = {"date", "formal"}
EVERYDAY = {"college", "casual", "travel", "sports", "daily"}   # heavier work hurts here
WORKDAY = {"office", "business"}

# category: (usual dressiness, [college, office, business, casual, party, wedding, festival, travel, sports, date, formal, daily])
TABLE = {
    # full dress / sets
    "lehenga":      (0.85, [12, 3, 2, 6, 62, 100, 86, 4, 1, 45, 38, 5]),
    "saree":        (0.60, [28, 42, 25, 20, 66, 94, 86, 12, 1, 60, 58, 28]),
    "gown":         (0.80, [8, 12, 8, 6, 90, 78, 55, 4, 1, 72, 78, 4]),
    "anarkali":     (0.70, [22, 18, 8, 14, 72, 88, 90, 8, 1, 58, 45, 15]),
    "salwar":       (0.50, [60, 55, 35, 45, 58, 78, 88, 45, 4, 50, 40, 70]),
    "dress":        (0.45, [62, 48, 30, 62, 82, 40, 40, 52, 6, 86, 45, 62]),
    "jumpsuit":     (0.50, [55, 52, 35, 58, 78, 30, 35, 55, 8, 80, 40, 58]),
    "coord_set":    (0.40, [74, 58, 38, 78, 62, 22, 30, 74, 20, 66, 32, 76]),
    "kurta_set":    (0.55, [45, 40, 25, 40, 66, 88, 94, 25, 3, 56, 55, 50]),
    "sherwani":     (0.90, [4, 4, 3, 3, 55, 100, 75, 2, 1, 35, 55, 2]),
    "suit":         (0.80, [18, 94, 100, 12, 70, 62, 30, 10, 1, 62, 96, 14]),
    # tops
    "top":          (0.30, [90, 62, 40, 92, 66, 16, 30, 78, 40, 82, 25, 94]),
    "tshirt":       (0.10, [96, 25, 12, 98, 38, 4, 14, 92, 70, 58, 4, 98]),
    "shirt":        (0.30, [82, 92, 88, 78, 62, 30, 38, 62, 12, 78, 82, 82]),
    "polo":         (0.20, [90, 55, 35, 92, 44, 8, 18, 82, 55, 66, 12, 92]),
    "hoodie":       (0.10, [92, 8, 3, 94, 20, 2, 6, 88, 62, 36, 2, 94]),
    "kurti":        (0.40, [78, 70, 42, 72, 48, 45, 72, 60, 6, 48, 30, 90]),
    "kurta":        (0.40, [70, 58, 35, 62, 50, 70, 92, 52, 5, 50, 40, 78]),
    "blouse":       (0.50, [50, 30, 18, 40, 62, 78, 80, 25, 2, 56, 30, 40]),
    # bottoms
    "jeans":        (0.15, [96, 42, 20, 98, 64, 8, 20, 92, 28, 82, 10, 98]),
    "trousers":     (0.30, [72, 96, 94, 62, 62, 38, 38, 66, 10, 72, 94, 72]),
    "pants":        (0.30, [78, 80, 70, 76, 58, 24, 30, 76, 14, 70, 62, 82]),
    "shorts":       (0.10, [66, 3, 2, 90, 28, 1, 8, 84, 76, 32, 1, 80]),
    "skirt":        (0.35, [82, 66, 42, 76, 80, 26, 40, 58, 8, 90, 38, 74]),
    "palazzo":      (0.30, [78, 58, 30, 80, 50, 38, 72, 78, 5, 54, 26, 88]),
    "leggings":     (0.05, [86, 6, 3, 88, 14, 2, 8, 94, 72, 28, 2, 94]),
    "pyjama":       (0.05, [38, 3, 2, 70, 4, 2, 10, 70, 30, 6, 1, 74]),
    "dhoti":        (0.50, [18, 8, 4, 12, 40, 80, 88, 4, 2, 30, 40, 12]),
    # outer layers, shoes, extras
    "jacket":       (0.30, [88, 72, 58, 86, 66, 18, 24, 90, 20, 78, 40, 86]),
    "coat":         (0.50, [60, 90, 88, 54, 62, 44, 30, 84, 4, 70, 86, 58]),
    "blazer":       (0.60, [42, 96, 96, 36, 66, 48, 30, 36, 2, 72, 96, 40]),
    "nehru_jacket": (0.60, [30, 60, 42, 30, 66, 90, 92, 16, 2, 58, 66, 30]),
    "shoes":        (0.30, [88, 80, 74, 88, 78, 70, 72, 88, 60, 82, 72, 90]),
    "dupatta":      (0.55, [50, 35, 20, 40, 60, 80, 82, 40, 3, 50, 35, 50]),
    "accessory":    (0.50, [70, 70, 70, 70, 86, 86, 86, 70, 40, 80, 74, 70]),
}
MAIN = {"lehenga", "saree", "gown", "anarkali", "salwar", "dress", "jumpsuit", "coord_set", "kurta_set", "sherwani", "suit",
        "top", "tshirt", "shirt", "polo", "hoodie", "kurti", "kurta", "blouse",
        "jeans", "trousers", "pants", "shorts", "skirt", "palazzo", "leggings", "pyjama", "dhoti"}
WEIGHT = {"outer": 1.5, "dupatta": 1.0, "shoes": 1.0, "accessory": 0.5}
OUTER = {"jacket", "coat", "blazer", "nehru_jacket"}


def _formality_fit(item, target, favoured):
    value = 100 - abs(FORMALITY.get(item["style"], 2.0) - target) * 20
    return value + (10 if item["style"] in favoured else 0)


def item_fit(item, occasion, targets):
    """0-100 for one piece. targets: {occasion: (formality, favoured styles)} used only when the person
    (or the checks / prints rule) gave the piece a style other than the usual one for its type."""
    usual, row = TABLE.get(item["category"], (0.4, [50] * len(ORDER)))
    score = float(row[ORDER.index(occasion)])

    d = item.get("dressiness")
    if d is not None:
        gap = float(np.clip(float(d) - usual, -0.5, 0.5))
        if occasion in DRESSY:
            score += gap * 36
        elif occasion in HALF_DRESSY:
            score += gap * 18
        elif occasion in WORKDAY:
            score -= gap * 18
        elif occasion in EVERYDAY:
            score -= gap * 36
    if item["category"] == "shoes" and item["style"] == "formal":   # black / brown leather
        score += {"office": 10, "business": 10, "formal": 10, "wedding": 10, "party": 8, "sports": -30,
                  "travel": -10, "daily": -5, "college": -6}.get(occasion, 0)
    if item["style"] != DEFAULT.get(item["category"], item["style"]) and item["category"] != "shoes":
        score = 0.65 * score + 0.35 * _formality_fit(item, *targets[occasion])
    return float(np.clip(score, 2, 100))


def occasion_fit(items, occasion, targets):
    """Overall 0-100. The main pieces decide; one badly matched main piece pulls the result down hard."""
    scored = [(i, item_fit(i, occasion, targets)) for i in items]
    weights = [3.0 if i["category"] in MAIN else WEIGHT.get("outer" if i["category"] in OUTER else i["category"], 1.0)
               for i, _ in scored]
    mean = sum(w * s for w, (_, s) in zip(weights, scored)) / sum(weights)
    main = [s for i, s in scored if i["category"] in MAIN]
    return 0.7 * mean + 0.3 * min(main) if main else mean


def reasons(items, occasion, targets):
    """Short, specific reasons as translation codes: which piece, and why it helps or hurts."""
    notes, idx = [], ORDER.index(occasion)
    for item in items:
        if item["category"] not in MAIN:
            continue
        usual, row = TABLE.get(item["category"], (0.4, [50] * len(ORDER)))
        score = item_fit(item, occasion, targets)
        d = item.get("dressiness")
        gap = None if d is None else float(d) - usual
        kind = None
        if score < 40:
            if max(row[ORDER.index(o)] for o in DRESSY) >= 80 and row[idx] < 40:
                kind = "too_dressy"
            elif row[ORDER.index("daily")] >= 70 and occasion not in EVERYDAY:
                kind = "too_casual"
            else:
                kind = "not_ideal"
        elif gap is not None and gap > 0.25 and occasion in (EVERYDAY | WORKDAY) and score < 75:
            kind = "too_heavy"
        elif gap is not None and gap < -0.3 and occasion in DRESSY and score < 85:
            kind = "too_plain"
        elif score >= 90:
            kind = "perfect_for"
        if kind:
            notes.append({"code": kind, "category": item["category"], "occasion": occasion, "score": round(score)})
    notes.sort(key=lambda n: (n["code"] == "perfect_for", n["score"]))   # problems first, best last
    return notes[:3]