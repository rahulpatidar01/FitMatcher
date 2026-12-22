from flask import Blueprint, g

from extensions import commit, execute, one
from models import favourite, outfit, user as users
from utils import validators as v
from utils.responses import ApiError, ok
from utils.security import login_required

bp = Blueprint("favourites", __name__, url_prefix="/api/favourites")


@bp.post("")
@login_required
def add():
    oid = v.body().get("outfit_id")
    if not isinstance(oid, int):
        raise ApiError("invalid_request", field="outfit_id")
    outfit.owned(oid, g.user["id"])
    fid, created = favourite.add(g.user["id"], oid)
    if created:
        users.log(g.user["id"], "favourited")
    commit()
    return ok({"id": fid}, 201 if created else 200)


@bp.get("")
@login_required
def listing():
    return ok(favourite.list_for(g.user["id"]))


@bp.delete("/<int:fid>")
@login_required
def remove(fid):
    if not one("SELECT id FROM favourites WHERE id=? AND user_id=?", (fid, g.user["id"])):
        raise ApiError("not_found", 404)
    execute("DELETE FROM favourites WHERE id=?", (fid,))
    commit()
    return ok()
