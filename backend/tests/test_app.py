import io
import json
import re
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import extensions  # noqa: E402
from app import create_app  # noqa: E402


@pytest.fixture
def app(tmp_path):
    return create_app({"DATABASE_URL": f"sqlite:///{tmp_path}/t.db", "UPLOAD_DIR": str(tmp_path / "up"),
                       "INSTANCE_DIR": str(tmp_path), "RATE_LIMIT": False, "SECRET_KEY": "test-secret" * 4,
                       "APP_ENV": "development", "REQUIRE_EMAIL_VERIFICATION": False, "STORAGE": "local",
                       "SMTP_HOST": "", "CORS_ORIGINS": ["http://front.example"], "MODEL_PATH": ""})


class Client:
    def __init__(self, app, token=None):
        self.c, self.token = app.test_client(), token

    def call(self, method, url, **kw):
        headers = kw.pop("headers", {})
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        return self.c.open(url, method=method, headers=headers, **kw)

    def get(self, url, **kw):
        return self.call("GET", url, **kw)

    def post(self, url, **kw):
        return self.call("POST", url, **kw)

    def put(self, url, **kw):
        return self.call("PUT", url, **kw)

    def delete(self, url, **kw):
        return self.call("DELETE", url, **kw)

    def data(self, method, url, **kw):
        res = self.call(method, url, **kw)
        assert res.status_code < 300, (res.status_code, res.json)
        return res.json["data"]


CODES = {}


@pytest.fixture(autouse=True)
def capture_codes(monkeypatch):
    from services import sms_service
    CODES.clear()
    monkeypatch.setattr(sms_service, "send_code", lambda phone, code: CODES.__setitem__(phone, code) or "console")


def register(app, phone="9876543210"):
    """Signs in (creating the account the first time) with a mobile number and OTP."""
    c = Client(app)
    full = c.data("POST", "/api/auth/request-otp", json={"phone": phone})["phone"]
    c.token = c.data("POST", "/api/auth/verify-otp", json={"phone": phone, "code": CODES[full]})["token"]
    return c


def photo(colour, shape="shirt", stripes=False, checks=False):
    img = Image.new("RGB", (400, 500), (255, 255, 255) if sum(colour) < 600 else (60, 60, 60))
    d = ImageDraw.Draw(img)
    if shape == "pants":
        d.rectangle([130, 40, 270, 130], fill=colour)
        d.rectangle([130, 130, 185, 470], fill=colour)
        d.rectangle([215, 130, 270, 470], fill=colour)
    elif shape == "shoes":
        d.rounded_rectangle([60, 220, 340, 330], 50, fill=colour)
    else:
        d.rectangle([100, 100, 300, 400], fill=colour)
        if stripes or checks:
            for x in range(110, 300, 24):
                d.rectangle([x, 100, x + 8, 400], fill=(235, 235, 235))
        if checks:
            for y in range(110, 400, 24):
                d.rectangle([100, y, 300, y + 8], fill=(235, 235, 235))
    out = io.BytesIO()
    img.save(out, "PNG")
    out.seek(0)
    return out


def upload(c, photos, category="", keep=True):
    """keep=True adds to the current set; keep=False starts a new set (the app's normal upload)."""
    return c.post("/api/clothes/upload", content_type="multipart/form-data", data={
        "images": [(p, f"p{i}.png") for i, p in enumerate(photos)], "category": category, "gender": "unisex",
        "keep": "1" if keep else ""})


def wardrobe(c):
    ids = {}
    for category, shape, colours in [
            ("shirt", "shirt", [(240, 240, 240), (40, 100, 200), (200, 30, 40)]),
            ("trousers", "pants", [(15, 15, 15), (25, 35, 75), (215, 195, 160)]),
            ("shoes", "shoes", [(15, 15, 15), (110, 70, 40)])]:
        res = upload(c, [photo(x, shape) for x in colours], category)
        assert res.status_code == 201, res.json
        ids[category] = [i["id"] for i in res.json["data"]["items"]]
        assert not res.json["data"]["errors"]
    return ids


def test_otp_login_flow(app):
    anon = Client(app)
    assert anon.post("/api/auth/request-otp", json={"phone": "123"}).json["error"]["code"] == "invalid_phone"
    first = anon.data("POST", "/api/auth/request-otp", json={"phone": "98765 43210"})
    assert first["phone"] == "+919876543210" and "code" not in first and first["test_code"] == CODES["+919876543210"]
    assert anon.post("/api/auth/request-otp", json={"phone": "9876543210"}).json["error"]["code"] == "otp_wait"
    bad = anon.post("/api/auth/verify-otp", json={"phone": "9876543210", "code": "000000"})
    assert bad.json["error"]["code"] == "otp_wrong"
    done = anon.data("POST", "/api/auth/verify-otp", json={"phone": "9876543210", "code": CODES["+919876543210"]})
    assert done["is_new"] is True and done["user"]["phone"] == "+919876543210"
    assert anon.post("/api/auth/verify-otp", json={"phone": "9876543210", "code": CODES["+919876543210"]}).status_code == 400
    c = Client(app, done["token"])
    assert c.data("GET", "/api/auth/profile")["phone"] == "+919876543210"
    wardrobe(c)
    again = register(app)  # same number later: same account, same data
    assert len(again.data("GET", "/api/clothes")) == 8
    assert again.data("GET", "/api/auth/profile")["id"] == c.data("GET", "/api/auth/profile")["id"]
    assert register(app, "9123456789").data("GET", "/api/clothes") == []
    c.data("POST", "/api/auth/logout")
    assert c.get("/api/auth/profile").status_code == 401
    assert again.get("/api/auth/profile").status_code == 200


def test_otp_attempt_limit_and_expiry(app):
    anon = Client(app)
    anon.data("POST", "/api/auth/request-otp", json={"phone": "9876543210"})
    for _ in range(5):
        assert anon.post("/api/auth/verify-otp", json={"phone": "9876543210", "code": "111111"}).json["error"]["code"] == "otp_wrong"
    right = CODES["+919876543210"]
    assert anon.post("/api/auth/verify-otp", json={"phone": "9876543210", "code": right}).json["error"]["code"] == "otp_attempts"
    with app.app_context():
        extensions.execute("UPDATE otp_codes SET attempts=0, expires_at=1")
        extensions.commit()
    assert anon.post("/api/auth/verify-otp", json={"phone": "9876543210", "code": right}).json["error"]["code"] == "otp_expired"


def test_session_stays_signed_in(app):
    import time
    c = register(app)
    with app.app_context():
        assert extensions.one("SELECT expires_at FROM auth_sessions")["expires_at"] - time.time() > 300 * 86400
    assert c.get("/api/auth/profile").status_code == 200


def test_basic_protection(app):
    anon = Client(app)
    assert anon.get("/api/nothing").status_code == 404
    assert anon.get("/api/clothes").json["error"]["code"] == "unauthorized"
    assert anon.get("/../backend/config.py").status_code == 404
    assert anon.get("/%2e%2e/backend/config.py").status_code == 404
    assert "Access-Control-Allow-Origin" not in anon.get("/api/languages", headers={"Origin": "http://evil"}).headers
    allowed = anon.call("OPTIONS", "/api/clothes", headers={"Origin": "http://front.example"})
    assert allowed.headers["Access-Control-Allow-Origin"] == "http://front.example"


def test_language_persists(app):
    c = register(app)
    assert len(c.data("GET", "/api/languages")) == 12
    assert c.put("/api/users/language", json={"language": "xx"}).status_code == 400
    c.data("PUT", "/api/users/language", json={"language": "hi"})
    assert register(app).data("GET", "/api/auth/profile")["language"] == "hi"
    c.data("PUT", "/api/users/language", json={"language": "ta"})
    assert c.data("GET", "/api/auth/profile")["language"] == "ta"


def test_detection_correction_and_images(app, tmp_path):
    c = register(app)
    res = upload(c, [photo((200, 30, 40)), photo((25, 35, 75), stripes=True), photo((25, 35, 75), checks=True),
                     photo((15, 15, 15), "pants")])
    items = res.json["data"]["items"]
    a = [i["attributes"] for i in items]
    assert a[0]["primary_colour"]["value"] == "red" and a[0]["pattern"]["value"] == "plain"
    assert a[1]["pattern"]["value"] == "stripes"
    assert a[2]["pattern"]["value"] == "checks"
    assert items[3]["category"] == "trousers" and a[3]["category"]["status"] == "uncertain"
    assert items[3]["needs_review"] is True
    assert upload(c, [photo((200, 30, 40))]).status_code == 409  # exact duplicate
    assert upload(c, [io.BytesIO(b"not an image")]).status_code == 415
    mixed = upload(c, [photo((40, 140, 70)), io.BytesIO(b"x")]).json["data"]
    assert len(mixed["items"]) == 1 and mixed["errors"][0]["code"] == "invalid_image"

    changed = c.data("PUT", f"/api/clothes/{items[3]['id']}",
                     json={"category": "jeans", "attributes": {"primary_colour": "navy"}})
    assert changed["category"] == "jeans"
    assert changed["attributes"]["category"]["status"] == "user"
    assert changed["attributes"]["primary_colour"] == {"value": "navy", "status": "user"}
    assert c.put(f"/api/clothes/{items[3]['id']}", json={"attributes": {"colour_hex": "x"}}).status_code == 400

    assert c.get(items[0]["image_url"]).mimetype == "image/jpeg"
    assert c.get("/api/media/forged").status_code == 404
    new = c.data("POST", f"/api/clothes/{items[0]['id']}/image", content_type="multipart/form-data",
                 data={"image": (photo((120, 40, 160)), "g.png")})
    assert new["attributes"]["primary_colour"]["value"] == "purple"
    files = len(list((tmp_path / "up").iterdir()))
    c.data("DELETE", f"/api/clothes/{items[0]['id']}")
    assert len(list((tmp_path / "up").iterdir())) == files - 1
    assert len(c.data("GET", "/api/clothes")) == 4
    detect = c.data("POST", "/api/ai/detect-clothing", content_type="multipart/form-data",
                    data={"image": (photo((15, 15, 15), "shoes"), "s.png")})
    assert detect["category"]["value"] == "shoes"


def test_recommendations_and_scores(app):
    c = register(app)
    assert c.data("POST", "/api/ai/recommend-outfits", json={})["total_combinations"] == 0
    wardrobe(c)
    data = c.data("POST", "/api/ai/recommend-outfits", json={"occasion": "office"})
    assert data["total_combinations"] == 18
    totals = [r["evaluation"]["total"] for r in data["results"]]
    assert totals == sorted(totals, reverse=True) and len(set(totals)) > 1
    again = c.data("POST", "/api/ai/recommend-outfits", json={"occasion": "office"})
    assert totals == [r["evaluation"]["total"] for r in again["results"]]
    top = data["results"][0]["evaluation"]
    expected = sum(top[k] * w for k, w in data["weights"].items()) / 100
    assert abs(top["total"] - expected) <= 1
    sport = c.data("POST", "/api/ai/recommend-outfits", json={"occasion": "sports"})
    assert sport["results"][0]["evaluation"]["total"] < totals[0]
    assert c.data("GET", "/api/ai/recommendations")["occasion"] == "sports"
    assert c.post("/api/ai/recommend-outfits", json={"occasion": "moon"}).status_code == 400


def test_works_without_shoes_and_with_dress(app):
    c = register(app)
    upload(c, [photo((240, 240, 240))], "shirt")
    upload(c, [photo((15, 15, 15), "pants")], "trousers")
    upload(c, [photo((150, 30, 90))], "dress")
    data = c.data("POST", "/api/ai/recommend-outfits", json={})
    assert data["total_combinations"] == 2
    assert all({"shoes_white", "shoes_brown", "shoes_black"} & set(r["evaluation"]["improvements"]) for r in data["results"])


def test_outfits_favourites_dashboard(app):
    c = register(app)
    ids = wardrobe(c)
    combo = [ids["shirt"][0], ids["trousers"][0], ids["shoes"][0]]
    ev = c.data("POST", "/api/ai/evaluate-outfit", json={"item_ids": combo, "occasion": "office"})["evaluation"]
    assert 0 <= ev["total"] <= 100 and ev["strengths"] and ev["occasion_code"] == "office"
    alone = c.data("POST", "/api/ai/evaluate-outfit", json={"item_ids": combo[:1]})["evaluation"]
    assert "incomplete" in alone["improvements"]
    assert c.post("/api/ai/evaluate-outfit", json={"item_ids": []}).json["error"]["code"] == "select_items"
    saved = c.data("POST", "/api/outfits", json={"item_ids": combo, "occasion": "office", "source": "manual"})
    assert saved["saved_total"] == ev["total"]
    assert c.data("PUT", f"/api/outfits/{saved['id']}", json={"name": "Monday"})["name"] == "Monday"
    fid = c.data("POST", "/api/favourites", json={"outfit_id": saved["id"]})["id"]
    assert c.data("POST", "/api/favourites", json={"outfit_id": saved["id"]})["id"] == fid
    assert c.data("GET", "/api/favourites")[0]["favourite_id"] == fid
    assert c.data("GET", f"/api/clothes/{combo[0]}")["used_in"][0]["name"] == "Monday"
    assert c.data("GET", "/api/dashboard")["counts"] == {"clothes": 8, "old": 0, "outfits": 1, "favourites": 1}
    c.data("DELETE", f"/api/favourites/{fid}")
    c.data("DELETE", f"/api/outfits/{saved['id']}")
    assert c.data("GET", "/api/outfits") == []


def test_users_cannot_touch_each_other(app):
    a = register(app)
    ids = wardrobe(a)
    combo = [ids["shirt"][0], ids["trousers"][0]]
    oid = a.data("POST", "/api/outfits", json={"item_ids": combo})["id"]
    fid = a.data("POST", "/api/favourites", json={"outfit_id": oid})["id"]
    b = register(app, "9123456789")
    assert b.data("GET", "/api/clothes") == []
    assert b.get(f"/api/clothes/{combo[0]}").status_code == 404
    assert b.get(f"/api/outfits/{oid}").status_code == 404
    assert b.put(f"/api/clothes/{combo[0]}", json={"name": "x"}).status_code == 404
    assert b.delete(f"/api/clothes/{combo[0]}").status_code == 404
    assert b.put(f"/api/outfits/{oid}", json={"name": "x"}).status_code == 404
    assert b.delete(f"/api/outfits/{oid}").status_code == 404
    assert b.delete(f"/api/favourites/{fid}").status_code == 404
    assert b.post("/api/favourites", json={"outfit_id": oid}).status_code == 404
    assert b.post("/api/outfits", json={"item_ids": combo}).status_code == 404
    assert b.post("/api/ai/evaluate-outfit", json={"item_ids": combo}).status_code == 404


def test_profile_update_and_picture(app):
    c = register(app)
    p = c.data("PUT", "/api/auth/profile",
               json={"full_name": "New", "fashion_preference": "women", "style_notes": "n", "notify_inapp": False})
    assert (p["full_name"], p["fashion_preference"], p["notify_inapp"]) == ("New", "women", False)
    p = c.data("POST", "/api/auth/profile/picture", content_type="multipart/form-data",
               data={"image": (photo((1, 2, 3)), "p.png")})
    assert c.get(p["profile_image"]).status_code == 200
    other = register(app)
    c.data("POST", "/api/auth/logout-others")
    assert c.get("/api/auth/profile").status_code == 200
    assert other.get("/api/auth/profile").status_code == 401


def test_new_upload_starts_new_set_and_old_ones_wait(app):
    c = register(app)
    old = upload(c, [photo((240, 240, 240)), photo((15, 15, 15), "pants")], "", keep=False).json["data"]["items"]
    old_ids = [i["id"] for i in old]
    new = upload(c, [photo((40, 100, 200)), photo((25, 35, 75), "pants")], "", keep=False).json["data"]["items"]
    new_ids = [i["id"] for i in new]
    allitems = {i["id"]: i for i in c.data("GET", "/api/clothes")}
    assert all(allitems[i]["is_archived"] for i in old_ids) and not any(allitems[i]["is_archived"] for i in new_ids)
    found = c.data("POST", "/api/ai/recommend-outfits", json={})
    used = {i["id"] for r in found["results"] for i in r["items"]}
    assert used <= set(new_ids) and used
    # every combination shown is kept
    assert len(c.data("GET", "/api/outfits")) == found["total_combinations"]
    c.data("POST", "/api/ai/recommend-outfits", json={})
    assert len(c.data("GET", "/api/outfits")) == found["total_combinations"]  # no duplicates
    # bring one old piece back
    c.data("PUT", f"/api/clothes/{old_ids[0]}", json={"is_archived": False})
    assert c.data("GET", "/api/dashboard")["counts"]["old"] == 1
    # same photo again returns it to the new set instead of failing
    again = upload(c, [photo((15, 15, 15), "pants")], "", keep=False)
    assert again.status_code == 201 and again.json["data"]["items"][0]["id"] == old_ids[1]
    assert upload(c, [photo((15, 15, 15), "pants")], "", keep=False).status_code == 201
    assert c.data("GET", "/api/dashboard")["counts"]["clothes"] == 1


def test_ratings_differ_by_colour(app):
    from ai.outfit_evaluator import evaluate
    w = app.config["SCORING_WEIGHTS"]
    def item(i, cat, hexv, texture="smooth"):
        return {"id": i, "category": cat, "dominant_colour": hexv, "pattern": "plain", "style": "casual", "texture": texture}
    jeans_light, jeans_dark = item(2, "jeans", "#95a0b1", "textured"), item(3, "jeans", "#161519", "textured")
    brown, denim = item(1, "shirt", "#764d30", "textured"), item(4, "shirt", "#6d8cad", "textured")
    scores = {evaluate([a, b], "daily", w)["total"] for a in (brown, denim) for b in (jeans_light, jeans_dark)}
    assert len(scores) >= 3
    notes = {evaluate([a, b], "daily", w)["notes"][0]["code"] for a in (brown, denim) for b in (jeans_light, jeans_dark)}
    assert len(notes) >= 3


def test_detects_real_style_photos(app):
    from ai.clothing_detection import analyse
    def cloth(shape, colour, bg=(232, 233, 236)):
        img = Image.new("RGB", (400, 480), bg)
        d = ImageDraw.Draw(img)
        if shape == "jeans":
            d.polygon([(120, 30), (280, 30), (310, 460), (210, 460), (200, 150), (190, 460), (90, 460)], fill=colour)
        else:
            d.polygon([(130, 60), (270, 60), (380, 250), (320, 270), (300, 150), (300, 420), (100, 420), (100, 150), (80, 270), (20, 250)], fill=colour)
        return img
    jeans = analyse(cloth("jeans", (150, 165, 190)))
    assert jeans["category"][0] in ("jeans", "trousers") and jeans["primary_colour"][0] in ("lightblue", "blue")
    black = analyse(cloth("jeans", (30, 30, 34)))
    assert black["primary_colour"][0] == "black" and black["pattern"][0] == "plain"
    shirt = analyse(cloth("shirt", (118, 77, 48)))
    assert shirt["primary_colour"][0] == "brown" and shirt["pattern"][0] == "plain"


def test_cutout_is_transparent_and_private(app):
    c = register(app)
    item = upload(c, [photo((200, 30, 40), "pants")], "trousers").json["data"]["items"][0]
    res = c.get(item["cutout_url"])
    assert res.mimetype == "image/png"
    cut = Image.open(io.BytesIO(res.data))
    assert cut.mode == "RGBA" and min(cut.getchannel("A").getdata()) == 0 and cut.getpixel((cut.width // 4, cut.height // 8))[3] == 255
    assert c.get("/api/cutout/forged").status_code == 404
    assert c.get(item["image_url"].replace("/media/", "/cutout/")).status_code == 404  # tokens are not interchangeable


def test_data_survives_restart(app):
    c = register(app)
    wardrobe(c)
    again = create_app({k: app.config[k] for k in ("DATABASE_URL", "UPLOAD_DIR", "INSTANCE_DIR", "SECRET_KEY")})
    assert len(Client(again, c.token).data("GET", "/api/clothes")) == 8


def test_rate_limit(app):
    app.config["RATE_LIMIT"] = True
    codes = [Client(app).post("/api/auth/request-otp", json={"phone": f"98765432{i:02d}"}).status_code for i in range(12)]
    assert codes[-1] == 429


def test_translations_are_complete():
    folder = ROOT / "frontend" / "locales"
    english = json.loads((folder / "en.json").read_text(encoding="utf-8"))
    files = list(folder.glob("*.json"))
    assert len(files) == 12
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        assert set(data) == set(english), path.name
        for key, value in data.items():
            assert value.strip(), (path.name, key)
            assert sorted(re.findall(r"{\w+}", value)) == sorted(re.findall(r"{\w+}", english[key])), (path.name, key)


def test_every_server_code_has_a_translation():
    from ai.outfit_evaluator import OCCASIONS
    english = json.loads((ROOT / "frontend/locales/en.json").read_text(encoding="utf-8"))
    source = "".join(p.read_text() for p in (ROOT / "backend").rglob("*.py") if "tests" not in p.parts)
    for code in re.findall(r'ApiError\("(\w+)"', source):
        assert "err." + code in english, code
    for prefix, name in [("good", "strengths"), ("tip", "improvements")]:
        for code in re.findall(name + r'\.append\("(\w+)"\)', source):
            assert f"{prefix}.{code}" in english, code
    for action in re.findall(r'users\.log\([^,]+(?:\["id"\])?, "(\w+)"', source):
        assert "act." + action in english, action
    assert all("occ." + o in english for o in OCCASIONS)
    for code in ("shoes_white", "shoes_brown", "shoes_black"):
        assert "tip." + code in english
    for code in re.findall(r'code = "(\w+)"', source):
        assert "pair." + code in english, code


def test_schema_has_required_tables():
    text = (ROOT / "database/schema.sql").read_text()
    for table in ("users user_preferences clothing_items clothing_attributes clothing_images outfits outfit_items "
                  "outfit_scores outfit_recommendations favourites occasions user_activity "
                  "password_reset_tokens notifications").split():
        assert f"CREATE TABLE IF NOT EXISTS {table} (" in text


def test_cloudinary_signature():
    import hashlib
    from services.cloudinary_service import signature
    assert signature({"timestamp": 1, "public_id": "a"}, "s") == hashlib.sha1(b"public_id=a&timestamp=1s").hexdigest()


def test_branding_has_no_banned_word():
    paths = list((ROOT / "frontend").rglob("*.html")) + list((ROOT / "frontend/assets/logo").glob("*.svg"))
    paths.append(ROOT / "frontend/locales/en.json")
    for path in paths:
        assert not re.search(r"\bAI\b", path.read_text(encoding="utf-8")), path


def test_demo_seed_loads(app):
    conn = extensions.connect(app.config["DATABASE_URL"])
    for statement in extensions._statements((ROOT / "database/seed.sql").read_text()):
        conn.execute(statement)
    conn.commit()
    assert conn.execute("SELECT COUNT(*) FROM user_preferences").fetchone()[0] == 1
    conn.close()
