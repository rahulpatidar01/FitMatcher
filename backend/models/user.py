from extensions import execute, one
from services.image_service import media_url


def find_by_phone(phone):
    return one("SELECT * FROM users WHERE phone=?", (phone,))


def get(user_id):
    return one("SELECT * FROM users WHERE id=?", (user_id,))


def create(phone):
    # email and password_hash are required columns from the first version; neither can be used to sign in.
    uid = execute("INSERT INTO users (full_name, email, password_hash, phone, is_verified) VALUES (?,?,?,?,1)",
                  ("", f"p{phone.lstrip('+')}@phone.invalid", "!otp", phone))
    execute("INSERT INTO user_preferences (user_id) VALUES (?)", (uid,))
    return get(uid)


def log(user_id, action, detail=""):
    execute("INSERT INTO user_activity (user_id, action, detail) VALUES (?,?,?)", (user_id, action, detail[:190]))


def notify(user_id, code):
    pref = one("SELECT notifications_enabled FROM user_preferences WHERE user_id=?", (user_id,))
    if pref and pref["notifications_enabled"]:
        execute("INSERT INTO notifications (user_id, code) VALUES (?,?)", (user_id, code))


def public(user):
    pref = one("SELECT * FROM user_preferences WHERE user_id=?", (user["id"],)) or {}
    return {
        "id": user["id"], "full_name": user["full_name"], "phone": user["phone"],
        "language": user["language"], "profile_image": media_url(user["avatar_ref"]),
        "created_at": str(user["created_at"]),
        "fashion_preference": pref.get("fashion_category", "unisex"),
        "style_notes": pref.get("style_notes", ""),
        "notify_inapp": bool(pref.get("notifications_enabled", 1)),
    }
