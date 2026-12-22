"""Sign in with a mobile number and a one-time code."""
import hashlib, hmac, re, secrets, time

from flask import Blueprint, current_app, g, request

from extensions import commit, execute, execute_count, one, query, rate_limit
from models import user as users
from services import image_service, sms_service
from utils import validators as v
from utils.responses import ApiError, ok
from utils.security import end_sessions, login_required, session_token

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
CODE_SECONDS, RESEND_SECONDS, MAX_ATTEMPTS = 300, 30, 5


def _hash(phone, code):
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


@bp.post("/request-otp")
@rate_limit(8, 900)
def request_otp():
    phone = v.phone(v.body())
    now = int(time.time())
    row = one("SELECT * FROM otp_codes WHERE phone=?", (phone,))
    if row and now - row["sent_at"] < RESEND_SECONDS:
        raise ApiError("otp_wait", 429)
    code = f"{secrets.randbelow(1_000_000):06d}"
    delivery = sms_service.send_code(phone, code)
    execute("DELETE FROM otp_codes WHERE phone=? OR expires_at < ?", (phone, now - 3600))
    execute("INSERT INTO otp_codes (phone, code_hash, expires_at, sent_at) VALUES (?,?,?,?)",
            (phone, _hash(phone, code), now + CODE_SECONDS, now))
    commit()
    result = {"phone": phone, "delivery": delivery, "resend_after": RESEND_SECONDS}
    if delivery == "console":
        # Test mode only (no SMS provider, not production): show the code so it can be tried without a phone.
        result["test_code"] = code
    return ok(result)


@bp.post("/verify-otp")
@rate_limit(30, 900)
def verify_otp():
    data = v.body()
    phone = v.phone(data)
    code = re.sub(r"\s", "", str(data.get("code", "")))
    row = one("SELECT * FROM otp_codes WHERE phone=?", (phone,))
    if not row or row["expires_at"] < time.time():
        raise ApiError("otp_expired")
    # Count the attempt before comparing, so parallel guesses cannot slip past the limit.
    counted = execute_count("UPDATE otp_codes SET attempts=attempts+1 WHERE phone=? AND attempts < ?",
                            (phone, MAX_ATTEMPTS))
    commit()
    if not counted:
        raise ApiError("otp_attempts", 429)
    if not hmac.compare_digest(row["code_hash"], _hash(phone, code)):
        raise ApiError("otp_wrong", 401)
    execute("DELETE FROM otp_codes WHERE phone=?", (phone,))
    user = users.find_by_phone(phone)
    is_new = user is None
    if is_new:
        user = users.create(phone)
        users.log(user["id"], "registered")
        users.notify(user["id"], "welcome")
    else:
        users.log(user["id"], "login")
    token = session_token(user)
    commit()
    return ok({"token": token, "is_new": is_new, "user": users.public(user)})


@bp.post("/logout")
@login_required
def logout():
    execute("DELETE FROM auth_sessions WHERE id=?", (g.sid,))
    users.log(g.user["id"], "logout")
    commit()
    return ok()


@bp.post("/logout-others")
@login_required
def logout_others():
    end_sessions(g.user["id"], keep=g.sid)
    commit()
    return ok()


@bp.get("/profile")
@login_required
def profile():
    return ok(users.public(g.user))


@bp.put("/profile")
@login_required
def update_profile():
    data = v.body()
    uid = g.user["id"]
    if "full_name" in data:
        execute("UPDATE users SET full_name=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (v.text(data, "full_name", 0, 120), uid))
    if "fashion_preference" in data:
        execute("UPDATE user_preferences SET fashion_category=? WHERE user_id=?",
                (v.choice(data["fashion_preference"], ["men", "women", "unisex"], "fashion_preference"), uid))
    if "style_notes" in data:
        execute("UPDATE user_preferences SET style_notes=? WHERE user_id=?",
                (v.text(data, "style_notes", 0, 500), uid))
    if "notify_inapp" in data:
        execute("UPDATE user_preferences SET notifications_enabled=? WHERE user_id=?",
                (1 if data["notify_inapp"] else 0, uid))
    users.log(uid, "profile_updated")
    commit()
    return ok(users.public(users.get(uid)))


@bp.post("/profile/picture")
@login_required
@rate_limit(20, 3600)
def picture():
    file = request.files.get("image")
    if not file:
        raise ApiError("required_fields")
    _img, data, _sha = image_service.read_upload(file)
    ref = image_service.save(data)
    execute("UPDATE users SET avatar_ref=? WHERE id=?", (ref, g.user["id"]))
    commit()
    image_service.delete(g.user["avatar_ref"])
    return ok(users.public(users.get(g.user["id"])))


@bp.post("/delete-account")
@login_required
@rate_limit(5, 3600)
def delete_account():
    """Permanently remove the signed-in account and everything it owns."""
    if v.body().get("confirm") is not True:
        raise ApiError("invalid_request", field="confirm")
    user = g.user
    uid = user["id"]
    # Collect the stored files first; the database rows below disappear with the account.
    refs = [r["storage_ref"] for r in query(
        "SELECT i.storage_ref FROM clothing_images i JOIN clothing_items c ON c.id = i.item_id "
        "WHERE c.user_id=?", (uid,))]
    if user["avatar_ref"]:
        refs.append(user["avatar_ref"])
    execute("DELETE FROM otp_codes WHERE phone=?", (user["phone"],))
    execute("DELETE FROM users WHERE id=?", (uid,))  # every other table cascades from users
    commit()
    for ref in refs:
        try:
            image_service.delete(ref)
        except Exception:
            current_app.logger.warning("Could not delete a file of a removed account")
    return ok()