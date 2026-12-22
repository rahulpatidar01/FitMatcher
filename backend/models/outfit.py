import json

from flask import current_app

from ai.outfit_evaluator import evaluate
from extensions import execute, one, query
from models import clothing
from utils.responses import ApiError


def owned(outfit_id, user_id):
    row = one("SELECT * FROM outfits WHERE id=? AND user_id=?", (outfit_id, user_id))
    if not row:
        raise ApiError("not_found", 404)
    return row


def item_ids(outfit_id):
    return [r["item_id"] for r in query("SELECT item_id FROM outfit_items WHERE outfit_id=?", (outfit_id,))]


def score(user_id, ids, occasion):
    return evaluate(clothing.engine_items(user_id, ids), occasion, current_app.config["SCORING_WEIGHTS"])


def write(outfit_id, ids, result):
    """Store the outfit's items and the rating it received when saved."""
    execute("DELETE FROM outfit_items WHERE outfit_id=?", (outfit_id,))
    for item_id in ids:
        execute("INSERT INTO outfit_items (outfit_id, item_id) VALUES (?,?)", (outfit_id, item_id))
    execute("DELETE FROM outfit_scores WHERE outfit_id=?", (outfit_id,))
    execute("INSERT INTO outfit_scores (outfit_id, overall, colour, style, pattern, occasion, balance, feedback) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (outfit_id, result["total"], result["colour"], result["style"], result["pattern"],
             result["occasion"], result["balance"], json.dumps(result)))


def find_same(user_id, ids):
    """The saved outfit made of exactly these items, if any."""
    wanted = set(ids)
    marks = ",".join("?" * len(ids))
    rows = query("SELECT DISTINCT o.id FROM outfits o JOIN outfit_items x ON x.outfit_id=o.id "
                 f"WHERE o.user_id=? AND x.item_id IN ({marks}) ORDER BY o.id", (user_id, *ids))
    return next((r["id"] for r in rows if set(item_ids(r["id"])) == wanted), None)


def create(user_id, ids, occasion, source, name, result):
    oid = execute("INSERT INTO outfits (user_id, name, occasion, source) VALUES (?,?,?,?)",
                  (user_id, name, occasion, source))
    write(oid, ids, result)
    return oid


def serialise(row, wardrobe=None):
    ids = item_ids(row["id"])
    if wardrobe is None:
        wardrobe = {i["id"]: i for i in clothing.all_for(row["user_id"])}
    saved = one("SELECT * FROM outfit_scores WHERE outfit_id=?", (row["id"],))
    fav = one("SELECT id FROM favourites WHERE outfit_id=? AND user_id=?", (row["id"], row["user_id"]))
    items = [wardrobe[i] for i in sorted(ids)]
    return {"id": row["id"], "name": row["name"], "occasion": row["occasion"], "source": row["source"],
            "created_at": str(row["created_at"]), "favourite_id": fav["id"] if fav else None,
            "items": items,
            # current rating reflects later attribute corrections; saved_total is the original one
            "evaluation": evaluate([clothing.engine_item(i) for i in items], row["occasion"],
                                   current_app.config["SCORING_WEIGHTS"]),
            "saved_total": saved["overall"] if saved else None}


def serialise_all(user_id, rows):
    wardrobe = {i["id"]: i for i in clothing.all_for(user_id)}
    return [serialise(r, wardrobe) for r in rows]
