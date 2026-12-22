from extensions import execute, one, query
from models import outfit


def add(user_id, outfit_id):
    """Returns (id, created)."""
    row = one("SELECT id FROM favourites WHERE user_id=? AND outfit_id=?", (user_id, outfit_id))
    if row:
        return row["id"], False
    return execute("INSERT INTO favourites (user_id, outfit_id) VALUES (?,?)", (user_id, outfit_id)), True


def list_for(user_id):
    rows = query("SELECT o.* FROM outfits o JOIN favourites f ON f.outfit_id=o.id "
                 "WHERE f.user_id=? ORDER BY f.id DESC", (user_id,))
    return outfit.serialise_all(user_id, rows)
