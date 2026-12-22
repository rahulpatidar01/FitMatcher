import json

from flask import Blueprint, current_app, g, request

from ai.clothing_detection import analyse
from ai.outfit_evaluator import OCCASIONS, evaluate
from ai.outfit_recommender import recommend
from extensions import commit, execute, query, rate_limit
from models import clothing, outfit, user as users
from services import image_service
from utils import validators as v
from utils.responses import ApiError, ok
from utils.security import login_required

bp = Blueprint("ai", __name__, url_prefix="/api/ai")


def _with_items(wardrobe, results):
    return [{"items": [wardrobe[i] for i in r["item_ids"]], "evaluation": r["evaluation"],
             "outfit_id": r.get("outfit_id")}
            for r in results if all(i in wardrobe for i in r["item_ids"])]


def _remember(user_id, occasion, results):
    """Every combination shown to the user is kept in "My Combinations"."""
    for r in results:
        r["outfit_id"] = outfit.find_same(user_id, r["item_ids"]) or \
            outfit.create(user_id, r["item_ids"], occasion, "recommended", "", r["evaluation"])


@bp.post("/detect-clothing")
@login_required
@rate_limit(120, 3600)
def detect():
    file = request.files.get("image")
    if not file:
        raise ApiError("required_fields")
    img, _data, _sha = image_service.read_upload(file)
    result = analyse(img, current_app.config["MODEL_PATH"])
    return ok({k: {"value": value, "status": "uncertain" if c < clothing.UNCERTAIN_BELOW else "detected"}
               for k, (value, c) in result.items()})


@bp.post("/recommend-outfits")
@login_required
@rate_limit(120, 3600)
def recommend_outfits():
    data = v.body()
    occasion = v.choice(data.get("occasion", "daily"), list(OCCASIONS), "occasion")
    gender = v.choice(data.get("gender", "all"), ["all", "men", "women", "unisex"], "gender")
    folder = v.choice(data.get("folder", "new"), ["new", "old"], "folder")
    wardrobe = {i["id"]: i for i in clothing.all_for(g.user["id"])}
    # New and Old are never mixed: "new" matches the newest set, "old" matches only the Old folder.
    items = [clothing.engine_item(i) for i in wardrobe.values()
             if bool(i["is_archived"]) == (folder == "old") and (gender == "all" or i["gender"] in (gender, "unisex"))]
    found = recommend(items, occasion, current_app.config["SCORING_WEIGHTS"])
    if folder == "old":  # a read-only look at the Old folder: nothing is saved or logged
        return ok({"occasion": occasion, "total_combinations": found["total"],
                   "weights": current_app.config["SCORING_WEIGHTS"],
                   "results": _with_items(wardrobe, found["results"])})
    _remember(g.user["id"], occasion, found["results"])
    execute("DELETE FROM outfit_recommendations WHERE user_id=?", (g.user["id"],))
    for position, r in enumerate(found["results"], 1):
        execute("INSERT INTO outfit_recommendations (user_id, occasion, position, score, payload) VALUES (?,?,?,?,?)",
                (g.user["id"], occasion, position, r["evaluation"]["total"], json.dumps(r)))
    if found["total"]:
        users.log(g.user["id"], "recommended")
    commit()
    return ok({"occasion": occasion, "total_combinations": found["total"],
               "weights": current_app.config["SCORING_WEIGHTS"],
               "results": _with_items(wardrobe, found["results"])})


@bp.get("/recommendations")
@login_required
def last_recommendations():
    rows = query("SELECT * FROM outfit_recommendations WHERE user_id=? ORDER BY position", (g.user["id"],))
    wardrobe = {i["id"]: i for i in clothing.all_for(g.user["id"])}
    return ok({"occasion": rows[0]["occasion"] if rows else None,
               "results": _with_items(wardrobe, [json.loads(r["payload"]) for r in rows])})


@bp.post("/evaluate-outfit")
@login_required
@rate_limit(300, 3600)
def evaluate_outfit():
    data = v.body()
    ids = v.id_list(data.get("item_ids"), "item_ids")
    occasion = v.choice(data.get("occasion", "daily"), list(OCCASIONS), "occasion")
    items = clothing.engine_items(g.user["id"], ids)
    users.log(g.user["id"], "evaluated")
    commit()
    return ok({"evaluation": evaluate(items, occasion, current_app.config["SCORING_WEIGHTS"])})
