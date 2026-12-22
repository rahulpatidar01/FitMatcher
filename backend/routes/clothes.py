from flask import Blueprint, current_app, g, request

from ai.clothing_detection import analyse
from ai.colour_detection import PALETTE, colour_family
from ai.style_detection import detect_style, formality_label
from config import CATEGORIES, CATEGORIES_BY_GENDER, GENDERS, PATTERNS, STYLES
from extensions import commit, execute, one, query, rate_limit
from models import clothing, outfit, user as users
from services import image_service
from utils import validators as v
from utils.responses import ApiError, ok
from utils.security import login_required

bp = Blueprint("clothes", __name__, url_prefix="/api/clothes")
MAX_ITEMS = 1000
EDITABLE = {"primary_colour": list(PALETTE), "secondary_colour": list(PALETTE) + ["none"],
            "pattern": PATTERNS, "style": STYLES, "texture": ["smooth", "textured"]}


def _store_image(item_id, data, img, sha):
    ref = image_service.save(data)
    execute("INSERT INTO clothing_images (item_id, storage_ref, sha256, width, height, size_bytes, phash) "
            "VALUES (?,?,?,?,?,?,?)", (item_id, ref, sha, img.width, img.height, len(data), image_service.dhash(img)))


def _hashes(user_id):
    return query("SELECT i.sha256, i.phash, a.attr_value AS colour FROM clothing_images i "
                 "JOIN clothing_items c ON c.id=i.item_id "
                 "JOIN clothing_attributes a ON a.item_id=c.id AND a.attr_name='primary_colour' "
                 "WHERE c.user_id=?", (user_id,))


def _item(item_id):
    return clothing.serialise([clothing.owned(item_id, g.user["id"])])[0]


def _forget_recommendations():
    execute("DELETE FROM outfit_recommendations WHERE user_id=?", (g.user["id"],))


def _apply_detection(item_id, attrs, category):
    """Store fresh measurements; values the user set earlier are left alone."""
    mine = {a["attr_name"] for a in query("SELECT attr_name FROM clothing_attributes WHERE item_id=? AND source='user'",
                                          (item_id,))}
    for key, (value, confidence) in attrs.items():
        if key not in mine and key not in ("category", "hints"):
            clothing.set_attribute(item_id, key, value, "detected", confidence)
    if "category" not in mine:
        clothing.set_attribute(item_id, "category", attrs["category"][0], "detected", attrs["category"][1])
    if category:
        clothing.set_attribute(item_id, "category", category)


def _detect(img, category):
    attrs = analyse(img, current_app.config["MODEL_PATH"])
    if category:
        textured = attrs["texture"][0] == "textured"
        attrs["style"] = detect_style(category, attrs["pattern"][0], attrs["primary_colour"][0], textured)
        attrs["formality"] = (formality_label(attrs["style"][0]), 0.4)
    return attrs


@bp.post("/upload")
@login_required
@rate_limit(60, 3600)
def upload():
    """Each upload starts a new set: only these clothes are matched with each other.
    Earlier clothes move to the Old folder. keep=1 adds to the current set instead."""
    files = request.files.getlist("images")
    if not files:
        raise ApiError("required_fields")
    if len(files) > current_app.config["MAX_FILES"]:
        raise ApiError("too_many_files")
    uid = g.user["id"]
    total = one("SELECT COUNT(*) AS n FROM clothing_items WHERE user_id=?", (uid,))["n"]
    if total + len(files) > MAX_ITEMS:
        raise ApiError("wardrobe_full")
    one_for_all = request.form.get("category", "")
    picks = request.form.getlist("categories")
    gender = v.choice(request.form.get("gender", "unisex"), GENDERS, "gender")
    keep = request.form.get("keep") == "1"
    created, errors, status, taken = [], [], 400, set()
    for position, file in enumerate(files):
        label = (file.filename or "")[:100]
        try:
            category = (picks[position] if position < len(picks) else "") or one_for_all
            if category:
                v.choice(category, CATEGORIES_BY_GENDER[gender], "category")  # only types that exist for men / women
            img, data, sha = image_service.read_upload(file)
            known = _hashes(uid)
            old = one("SELECT c.id, c.category, c.is_archived FROM clothing_images i "
                      "JOIN clothing_items c ON c.id=i.item_id WHERE c.user_id=? AND i.sha256=?", (uid, sha))
            if old and (old["id"] in taken or (keep and not old["is_archived"])):
                raise ApiError("duplicate_image", 409)
            attrs = _detect(img, category)
            similar = False
            if old:
                # The same photo again: reuse the item (and its saved outfits) in the new set.
                item_id = old["id"]
                _apply_detection(item_id, attrs, category)
                chosen = one("SELECT attr_value FROM clothing_attributes WHERE item_id=? AND attr_name='category'",
                             (item_id,))["attr_value"]
                execute("UPDATE clothing_items SET is_archived=0, category=?, updated_at=CURRENT_TIMESTAMP "
                        "WHERE id=?", (chosen, item_id))
            else:
                # Shape alone would call two plain shirts "similar", so the colour must match too.
                mark = int(image_service.dhash(img), 16)
                similar = any(h["colour"] == attrs["primary_colour"][0]
                              and bin(mark ^ int(h["phash"], 16)).count("1") <= 3 for h in known)
                item_id = execute("INSERT INTO clothing_items (user_id, name, category, gender) VALUES (?,?,?,?)",
                                  (uid, "", category or attrs["category"][0], gender))
                _apply_detection(item_id, attrs, category)
                _store_image(item_id, data, img, sha)
            taken.add(item_id)
            commit()
            created.append(item_id)
            if similar:
                created[-1] = -item_id
        except ApiError as e:
            errors.append({"file": label, "code": e.code})
            status = e.status
    if not created:
        raise ApiError(errors[0]["code"], status)
    if not keep:
        marks = ",".join("?" * len(taken))
        execute(f"UPDATE clothing_items SET is_archived=1 WHERE user_id=? AND id NOT IN ({marks})", (uid, *taken))
    _forget_recommendations()
    users.log(uid, "uploaded")
    users.notify(uid, "upload_done")
    commit()
    items = [{**_item(abs(i)), "similar": i < 0} for i in created]
    return ok({"items": items, "errors": errors}, 201)


@bp.get("")
@login_required
def listing():
    sql, params = "SELECT * FROM clothing_items WHERE user_id=?", [g.user["id"]]
    category = request.args.get("category")
    if category:
        sql += " AND category=?"
        params.append(v.choice(category, CATEGORIES, "category"))
    if request.args.get("favourite") == "1":
        sql += " AND is_favourite=1"
    search = request.args.get("q", "").strip()[:80]
    if search:
        sql += " AND LOWER(name) LIKE ?"
        params.append(f"%{search.lower()}%")
    order = "ASC" if request.args.get("sort") == "oldest" else "DESC"
    return ok(clothing.serialise(query(sql + f" ORDER BY created_at {order}, id {order}", params)))


@bp.get("/<int:item_id>")
@login_required
def detail(item_id):
    item = _item(item_id)
    rows = query("SELECT o.* FROM outfits o JOIN outfit_items x ON x.outfit_id=o.id "
                 "WHERE x.item_id=? AND o.user_id=? ORDER BY o.id DESC", (item_id, g.user["id"]))
    return ok({**item, "used_in": [outfit.serialise(r) for r in rows]})


@bp.put("/<int:item_id>")
@login_required
def update(item_id):
    clothing.owned(item_id, g.user["id"])
    data = v.body()
    if "name" in data:
        execute("UPDATE clothing_items SET name=? WHERE id=?", (v.text(data, "name", 0, 120), item_id))
    gender = v.choice(data["gender"], GENDERS, "gender") if "gender" in data else None
    if gender:
        execute("UPDATE clothing_items SET gender=? WHERE id=?", (gender, item_id))
    if "is_favourite" in data:
        execute("UPDATE clothing_items SET is_favourite=? WHERE id=?", (1 if data["is_favourite"] else 0, item_id))
    if "is_archived" in data:
        execute("UPDATE clothing_items SET is_archived=? WHERE id=?", (1 if data["is_archived"] else 0, item_id))
    changes = data.get("attributes", {})
    if not isinstance(changes, dict):
        raise ApiError("invalid_request")
    if "category" in data:
        allowed = CATEGORIES_BY_GENDER[gender or one("SELECT gender FROM clothing_items WHERE id=?", (item_id,))["gender"]]
        category = v.choice(data["category"], allowed, "category")
        execute("UPDATE clothing_items SET category=? WHERE id=?", (category, item_id))
        clothing.set_attribute(item_id, "category", category)
    for key, value in changes.items():
        if key not in EDITABLE:
            raise ApiError("invalid_request", field=key)
        before = one("SELECT attr_value FROM clothing_attributes WHERE item_id=? AND attr_name=?", (item_id, key))
        clothing.set_attribute(item_id, key, v.choice(value, EDITABLE[key], key))
        # A new colour name replaces the measured colour; confirming the same one keeps it.
        if key == "primary_colour" and (not before or before["attr_value"] != value):
            clothing.set_attribute(item_id, "colour_hex", PALETTE[value])
            family = colour_family("blue" if value == "lightblue" else value)
            clothing.set_attribute(item_id, "colour_family", family)
        if key == "style":
            clothing.set_attribute(item_id, "formality", formality_label(value))
    execute("UPDATE clothing_items SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (item_id,))
    if changes or {"category", "gender", "is_archived"} & set(data):
        _forget_recommendations()
    commit()
    return ok(_item(item_id))


@bp.post("/<int:item_id>/image")
@login_required
@rate_limit(60, 3600)
def replace_image(item_id):
    clothing.owned(item_id, g.user["id"])
    file = request.files.get("image")
    if not file:
        raise ApiError("required_fields")
    img, data, sha = image_service.read_upload(file)
    old = query("SELECT * FROM clothing_images WHERE item_id=?", (item_id,))
    attrs = analyse(img, current_app.config["MODEL_PATH"])
    # A new photo means new measurements; the category and user-set style stay.
    mine = {a["attr_name"] for a in query("SELECT * FROM clothing_attributes WHERE item_id=? AND source='user'",
                                          (item_id,))}
    keep = {"category", "hints"} | (mine & {"style", "formality"})
    for key, (value, confidence) in attrs.items():
        if key not in keep:
            clothing.set_attribute(item_id, key, value, "detected", confidence)
    execute("DELETE FROM clothing_images WHERE item_id=?", (item_id,))
    _store_image(item_id, data, img, sha)
    _forget_recommendations()
    commit()
    for row in old:
        image_service.delete(row["storage_ref"])
    return ok(_item(item_id))


@bp.delete("/<int:item_id>")
@login_required
def remove(item_id):
    clothing.owned(item_id, g.user["id"])
    refs = clothing.delete(item_id)
    _forget_recommendations()
    users.log(g.user["id"], "item_deleted")
    commit()
    for ref in refs:
        image_service.delete(ref)
    return ok()