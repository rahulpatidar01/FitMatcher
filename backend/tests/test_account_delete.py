"""Deleting an account removes the person, their clothes, their files and their sessions."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extensions  # noqa: E402
from test_app import Client, app, capture_codes, photo, register, upload  # noqa: E402,F401  (fixtures)

URL = "/api/auth/delete-account"


def _count(app, table, where="1=1", params=()):
    conn = extensions.connect(app.config["DATABASE_URL"])
    try:
        return conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}", params).fetchone()[0]
    finally:
        conn.close()


def _files(app):
    folder = Path(app.config["UPLOAD_DIR"])
    return sorted(p.name for p in folder.glob("*")) if folder.exists() else []


def test_delete_needs_login_and_explicit_confirmation(app):
    assert Client(app).post(URL, json={"confirm": True}).status_code == 401
    c = register(app)
    for body in ({}, {"confirm": False}, {"confirm": "yes"}, {"confirm": 1}):
        res = c.post(URL, json=body)
        assert res.status_code == 400 and res.json["error"]["code"] == "invalid_request", body
    assert c.get("/api/auth/profile").status_code == 200  # still signed in, nothing removed


def test_delete_removes_account_data_and_files_but_not_other_people(app):
    other = register(app, "9123456789")
    assert upload(other, [photo((40, 100, 200))], "shirt").status_code == 201
    other_files = _files(app)
    assert len(other_files) == 1

    me = register(app)
    assert upload(me, [photo((200, 30, 40)), photo((15, 15, 15), "pants")], "").status_code == 201
    avatar = me.post("/api/auth/profile/picture", content_type="multipart/form-data",
                     data={"image": (photo((10, 120, 60)), "me.png")})
    assert avatar.status_code == 200
    assert len(_files(app)) == len(other_files) + 3  # 2 clothes + 1 profile picture
    uid = me.data("GET", "/api/auth/profile")["id"]

    assert me.data("POST", URL, json={"confirm": True}) == {}

    assert me.get("/api/auth/profile").status_code == 401  # the session is gone
    for table in ("clothing_items", "user_preferences", "notifications", "user_activity", "auth_sessions"):
        assert _count(app, table, "user_id=?", (uid,)) == 0, table
    assert _count(app, "users", "id=?", (uid,)) == 0
    assert _count(app, "otp_codes", "phone=?", ("+919876543210",)) == 0
    assert _files(app) == other_files  # only the other person's photo is left
    assert len(other.data("GET", "/api/clothes")) == 1  # the other account is untouched


def test_same_number_can_sign_up_again_with_an_empty_wardrobe(app):
    c = register(app)
    assert upload(c, [photo((200, 30, 40))], "shirt").status_code == 201
    old_id = c.data("GET", "/api/auth/profile")["id"]
    c.data("POST", URL, json={"confirm": True})
    again = register(app)
    assert again.data("GET", "/api/clothes") == []
    assert again.data("GET", "/api/auth/profile")["id"] != old_id