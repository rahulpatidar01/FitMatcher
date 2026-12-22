import secrets, time
from functools import wraps

import jwt
from flask import current_app, g, request

from extensions import commit, execute, one
from utils.responses import ApiError


def sign(payload, seconds):
    return jwt.encode({**payload, "exp": int(time.time()) + seconds},
                      current_app.config["SECRET_KEY"], algorithm="HS256")


def unsign(token, kind):
    try:
        data = jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    return data if data.get("kind") == kind else None


# A signed-in device stays signed in while it keeps being used.
SESSION_SECONDS = 365 * 86400


def session_token(user):
    """A signed token bound to a database session, so it can be revoked."""
    now = int(time.time())
    sid = secrets.token_hex(16)
    execute("DELETE FROM auth_sessions WHERE expires_at < ?", (now,))
    execute("INSERT INTO auth_sessions (id, user_id, expires_at) VALUES (?,?,?)", (sid, user["id"], now + SESSION_SECONDS))
    # The database row decides when the session ends; the signature outlives it.
    return sign({"kind": "session", "uid": user["id"], "sid": sid}, 10 * SESSION_SECONDS)


def end_sessions(user_id, keep=""):
    execute("DELETE FROM auth_sessions WHERE user_id=? AND id<>?", (user_id, keep))


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        data = unsign(header[7:], "session") if header.startswith("Bearer ") else None
        session = data and one("SELECT * FROM auth_sessions WHERE id=? AND user_id=?", (data["sid"], data["uid"]))
        user = one("SELECT * FROM users WHERE id=?", (data["uid"],)) if session else None
        if not user:
            raise ApiError("unauthorized", 401)
        now = int(time.time())
        if session["expires_at"] < now:
            raise ApiError("unauthorized", 401)
        if session["expires_at"] - now < SESSION_SECONDS - 86400:
            execute("UPDATE auth_sessions SET expires_at=? WHERE id=?", (now + SESSION_SECONDS, data["sid"]))
            commit()
        g.user, g.sid = user, data["sid"]
        return fn(*args, **kwargs)
    return wrapper
