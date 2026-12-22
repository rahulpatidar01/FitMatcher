from ai.colour_detection import PALETTE
from extensions import execute, one, query
from services import image_service
from utils.responses import ApiError

UNCERTAIN_BELOW = 0.65
REVIEW_KEYS = ("category", "primary_colour", "pattern", "style")


def owned(item_id, user_id):
    row = one("SELECT * FROM clothing_items WHERE id=? AND user_id=?", (item_id, user_id))
    if not row:
        raise ApiError("not_found", 404)  # same answer for "missing" and "not yours"
    return row


def set_attribute(item_id, name, value, source="user", confidence=1):
    row = one("SELECT id FROM clothing_attributes WHERE item_id=? AND attr_name=?", (item_id, name))
    if row:
        execute("UPDATE clothing_attributes SET attr_value=?, source=?, confidence=?, updated_at=CURRENT_TIMESTAMP "
                "WHERE id=?", (value, source, confidence, row["id"]))
    else:
        execute("INSERT INTO clothing_attributes (item_id, attr_name, attr_value, source, confidence) "
                "VALUES (?,?,?,?,?)", (item_id, name, value, source, confidence))


def serialise(rows):
    """Attach attributes and image URL to clothing_items rows."""
    if not rows:
        return []
    ids = [r["id"] for r in rows]
    marks = ",".join("?" * len(ids))
    attrs = {}
    for a in query(f"SELECT * FROM clothing_attributes WHERE item_id IN ({marks})", ids):
        status = "user" if a["source"] == "user" else \
            "uncertain" if float(a["confidence"]) < UNCERTAIN_BELOW else "detected"
        attrs.setdefault(a["item_id"], {})[a["attr_name"]] = {"value": a["attr_value"], "status": status}
    refs = {i["item_id"]: i["storage_ref"] for i in
            query(f"SELECT * FROM clothing_images WHERE item_id IN ({marks})", ids)}
    result = []
    for r in rows:
        detail = attrs.get(r["id"], {})
        result.append({
            "id": r["id"], "name": r["name"], "category": r["category"], "gender": r["gender"],
            "is_favourite": bool(r["is_favourite"]), "is_archived": bool(r["is_archived"]), "created_at": str(r["created_at"]),
            "image_url": image_service.media_url(refs.get(r["id"])),
            "cutout_url": image_service.media_url(refs.get(r["id"]), "cutout"), "attributes": detail,
            "needs_review": any(detail.get(k, {}).get("status") == "uncertain" for k in REVIEW_KEYS),
        })
    return result


def all_for(user_id):
    return serialise(query("SELECT * FROM clothing_items WHERE user_id=? ORDER BY id DESC", (user_id,)))


def engine_item(item):
    a = item["attributes"]
    hex_value = a.get("colour_hex", {}).get("value") or PALETTE.get(a["primary_colour"]["value"], "#8a8a8a")
    return {"id": item["id"], "category": item["category"], "gender": item["gender"],
            "dominant_colour": hex_value, "pattern": a["pattern"]["value"], "style": a["style"]["value"],
            "texture": a.get("texture", {}).get("value", "smooth"),
            "dressiness": float(a["dressiness"]["value"]) if "dressiness" in a else None}


def engine_items(user_id, ids):
    """Scoring input for the chosen items; every id must belong to the user."""
    owned_items = {i["id"]: i for i in all_for(user_id)}
    if any(i not in owned_items for i in ids):
        raise ApiError("not_found", 404)
    return [engine_item(owned_items[i]) for i in ids]


def delete(item_id):
    """Remove an item and any outfit that used it. Returns image refs to delete after commit."""
    refs = [r["storage_ref"] for r in query("SELECT storage_ref FROM clothing_images WHERE item_id=?", (item_id,))]
    for row in query("SELECT outfit_id FROM outfit_items WHERE item_id=?", (item_id,)):
        execute("DELETE FROM outfits WHERE id=?", (row["outfit_id"],))
    execute("DELETE FROM clothing_items WHERE id=?", (item_id,))
    return refs