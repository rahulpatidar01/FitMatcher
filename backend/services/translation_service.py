import json

from config import LANGUAGES, ROOT

CODES = [x["code"] for x in LANGUAGES]


def translate(code, key):
    """Server-side lookup (used for emails), falling back to English."""
    for lang in (code if code in CODES else "en", "en"):
        path = ROOT / "frontend" / "locales" / f"{lang}.json"
        if path.exists():
            value = json.loads(path.read_text(encoding="utf-8")).get(key)
            if value:
                return value
    return key
