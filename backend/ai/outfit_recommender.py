from itertools import product

from ai.outfit_evaluator import BLOUSE, BOTTOMS, TOPS, WHOLE, evaluate

MAX_COMBINATIONS = 5000


def combinations(items):
    """Western: top x bottom. One piece (dress, gown, salwar, sherwani). Saree / lehenga with a blouse
    when the person has one. Blouse with a skirt or palazzo. Dupatta joins lehenga, salwar, anarkali and kurti looks.
    Every base is then paired with each pair of shoes when shoes exist."""
    by = lambda cats: [i for i in items if i["category"] in cats]
    tops, bottoms, blouses = by(TOPS), by(BOTTOMS), by(BLOUSE)
    dupattas, shoes = by({"dupatta"}), by({"shoes"})
    bases = [[t, b] for t, b in product(tops, bottoms)]
    bases += [[b, s] for b, s in product(blouses, [i for i in bottoms if i["category"] in ("skirt", "palazzo")])]
    bases += [[w] for w in by(WHOLE - {"saree", "lehenga"})]
    for piece in by({"saree", "lehenga"}):
        bases += [[piece, b] for b in blouses] if blouses else [[piece]]
    for base in bases:
        cats = {i["category"] for i in base}
        wraps = [[d] for d in dupattas] if dupattas and cats & {"lehenga", "salwar", "kurti", "anarkali"} else [[]]
        for wrap in wraps:
            for shoe in ([[s] for s in shoes] or [[]]):
                yield base + wrap + shoe


def recommend(items, occasion, weights, limit=24):
    results = []
    for count, combo in enumerate(combinations(items)):
        if count >= MAX_COMBINATIONS:
            break
        results.append({"item_ids": [i["id"] for i in combo], "evaluation": evaluate(combo, occasion, weights)})
    results.sort(key=lambda r: (-r["evaluation"]["total"], -r["evaluation"]["occasion"], r["item_ids"]))
    return {"total": len(results), "results": results[:limit]}