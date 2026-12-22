from flask import Blueprint, g

from extensions import commit, execute, one, query
from services.translation_service import CODES
from utils import validators as v
from utils.responses import ok
from utils.security import login_required

bp = Blueprint("users", __name__, url_prefix="/api")


@bp.put("/users/language")
@login_required
def set_language():
    code = v.choice(v.body().get("language"), CODES, "language")
    execute("UPDATE users SET language=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (code, g.user["id"]))
    commit()
    return ok({"language": code})


@bp.get("/dashboard")
@login_required
def dashboard():
    uid = g.user["id"]

    def count(table):
        return one(f"SELECT COUNT(*) AS n FROM {table} WHERE user_id=?", (uid,))["n"]

    old = one("SELECT COUNT(*) AS n FROM clothing_items WHERE user_id=? AND is_archived=1", (uid,))["n"]
    categories = query("SELECT category, COUNT(*) AS n FROM clothing_items WHERE user_id=? AND is_archived=0 "
                       "GROUP BY category ORDER BY n DESC", (uid,))
    activity = query("SELECT action, created_at FROM user_activity WHERE user_id=? ORDER BY id DESC LIMIT 8", (uid,))
    return ok({"counts": {"clothes": count("clothing_items") - old, "old": old, "outfits": count("outfits"),
                          "favourites": count("favourites")},
               "categories": {r["category"]: r["n"] for r in categories},
               "activity": [{"action": a["action"], "at": str(a["created_at"])} for a in activity]})


@bp.get("/notifications")
@login_required
def notifications():
    rows = query("SELECT code, is_read, created_at FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 20",
                 (g.user["id"],))
    return ok([{"message_key": r["code"], "is_read": bool(r["is_read"]), "at": str(r["created_at"])} for r in rows])


@bp.put("/notifications/read")
@login_required
def read_notifications():
    execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (g.user["id"],))
    commit()
    return ok()
