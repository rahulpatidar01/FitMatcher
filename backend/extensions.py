"""Database access (parameterised SQL for SQLite and MySQL) and a small rate limiter."""
import re, sqlite3, time
from collections import defaultdict, deque
from functools import wraps
from pathlib import Path
from urllib.parse import unquote, urlparse

from flask import current_app, g, request

from utils.responses import ApiError

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "database"


def _is_mysql(url):
    return url.startswith("mysql")


def connect(url):
    if _is_mysql(url):
        import pymysql
        u = urlparse(url)
        return pymysql.connect(host=u.hostname, port=u.port or 3306, user=unquote(u.username or ""),
                               password=unquote(u.password or ""), database=u.path.lstrip("/"),
                               charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor,
                               init_command="SET time_zone = '+00:00'")
    conn = sqlite3.connect(url.replace("sqlite:///", "", 1), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE_URL"])
    return g.db


def _run(sql, params):
    cur = db().cursor()
    if _is_mysql(current_app.config["DATABASE_URL"]):
        sql = sql.replace("?", "%s")
    cur.execute(sql, tuple(params))
    return cur


def query(sql, params=()):
    return [dict(r) for r in _run(sql, params).fetchall()]


def one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    return _run(sql, params).lastrowid


def execute_count(sql, params=()):
    return _run(sql, params).rowcount


def commit():
    db().commit()


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.rollback()  # anything not explicitly committed is discarded
        conn.close()


def to_sqlite(sql):
    sql = sql.replace("INT AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
    return sql.replace(" ON UPDATE CURRENT_TIMESTAMP", "")


def _statements(text):
    text = re.sub(r"^\s*--.*$", "", text, flags=re.M)
    return [s.strip() for s in text.split(";") if s.strip()]


def migrate(url):
    """Apply database/schema.sql once, then each database/migrations/NNN_*.sql once."""
    conn = connect(url)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version VARCHAR(100) PRIMARY KEY)")
    cur.execute("SELECT version FROM schema_migrations")
    done = {r["version"] for r in cur.fetchall()}
    files = [("000_base", SCHEMA_DIR / "schema.sql")]
    files += [(p.stem, p) for p in sorted((SCHEMA_DIR / "migrations").glob("*.sql"))]
    mark = "%s" if _is_mysql(url) else "?"
    for version, path in files:
        if version in done:
            continue
        text = path.read_text(encoding="utf-8")
        for statement in _statements(text if _is_mysql(url) else to_sqlite(text)):
            cur.execute(statement)
        cur.execute(f"INSERT INTO schema_migrations (version) VALUES ({mark})", (version,))
        conn.commit()
    conn.close()


_hits = defaultdict(deque)


def rate_limit(limit, seconds):
    """Per-IP sliding window, kept in memory (per server process)."""
    def decorate(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if current_app.config["RATE_LIMIT"]:
                now = time.time()
                bucket = _hits[(request.remote_addr, fn.__name__)]
                while bucket and bucket[0] < now - seconds:
                    bucket.popleft()
                if len(bucket) >= limit:
                    raise ApiError("too_many_requests", 429)
                bucket.append(now)
            return fn(*args, **kwargs)
        return wrapper
    return decorate
