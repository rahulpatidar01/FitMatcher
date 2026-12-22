from flask import Blueprint, g

from ai.outfit_evaluator import OCCASIONS
from extensions import commit, execute, query
from models import outfit, user as users
from utils import validators as v
from utils.responses import ok
from utils.security import login_required

bp = Blueprint("outfits", __name__, url_prefix="/api/outfits")


def _result(oid, status=200):
    return ok(outfit.serialise(outfit.owned(oid, g.user["id"])), status)


@bp.post("")
@login_required
def create():
    data = v.body()
    ids = v.id_list(data.get("item_ids"), "item_ids")
    occasion = v.choice(data.get("occasion", "daily"), list(OCCASIONS), "occasion")
    source = v.choice(data.get("source", "manual"), ["manual", "recommended"], "source")
    name = v.text(data, "name", 0, 120, default="")
    result = outfit.score(g.user["id"], ids, occasion)  # also enforces ownership
    same = outfit.find_same(g.user["id"], ids)
    if same:
        # Already in "My Combinations": keep one copy, updated with what the user just chose.
        row = outfit.owned(same, g.user["id"])
        execute("UPDATE outfits SET name=?, occasion=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (name or row["name"], occasion, same))
        if occasion != row["occasion"]:
            outfit.write(same, ids, result)
        commit()
        return _result(same)
    oid = outfit.create(g.user["id"], ids, occasion, source, name, result)
    users.log(g.user["id"], "outfit_saved")
    commit()
    return _result(oid, 201)


@bp.get("")
@login_required
def listing():
    rows = query("SELECT * FROM outfits WHERE user_id=? ORDER BY id DESC", (g.user["id"],))
    return ok(outfit.serialise_all(g.user["id"], rows))


@bp.get("/<int:oid>")
@login_required
def detail(oid):
    return _result(oid)


@bp.put("/<int:oid>")
@login_required
def update(oid):
    row = outfit.owned(oid, g.user["id"])
    data = v.body()
    name = v.text(data, "name", 0, 120, default=row["name"])
    occasion = v.choice(data.get("occasion", row["occasion"]), list(OCCASIONS), "occasion")
    execute("UPDATE outfits SET name=?, occasion=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (name, occasion, oid))
    # Re-rate only when the outfit itself changes; renaming keeps the original rating.
    if "item_ids" in data or occasion != row["occasion"]:
        ids = v.id_list(data["item_ids"], "item_ids") if "item_ids" in data else outfit.item_ids(oid)
        outfit.write(oid, ids, outfit.score(g.user["id"], ids, occasion))
    commit()
    return _result(oid)


@bp.delete("/<int:oid>")
@login_required
def remove(oid):
    outfit.owned(oid, g.user["id"])
    execute("DELETE FROM outfits WHERE id=?", (oid,))
    commit()
    return ok()
