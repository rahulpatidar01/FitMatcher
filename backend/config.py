import json, os, secrets
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
try:
    from dotenv import load_dotenv
    load_dotenv(BASE / ".env")
except ImportError:
    pass

LANGUAGES = [
    {"code": "en", "native": "English", "english": "English"},
    {"code": "hi", "native": "हिन्दी", "english": "Hindi"},
    {"code": "mr", "native": "मराठी", "english": "Marathi"},
    {"code": "bn", "native": "বাংলা", "english": "Bengali"},
    {"code": "gu", "native": "ગુજરાતી", "english": "Gujarati"},
    {"code": "ta", "native": "தமிழ்", "english": "Tamil"},
    {"code": "te", "native": "తెలుగు", "english": "Telugu"},
    {"code": "kn", "native": "ಕನ್ನಡ", "english": "Kannada"},
    {"code": "ml", "native": "മലയാളം", "english": "Malayalam"},
    {"code": "pa", "native": "ਪੰਜਾਬੀ", "english": "Punjabi"},
    {"code": "ur", "native": "اردو", "english": "Urdu", "rtl": True},
    {"code": "or", "native": "ଓଡ଼ିଆ", "english": "Odia"},
]
# Clothing types per fashion category (one source of truth; frontend/js/ui.js mirrors it).
MEN_CATEGORIES = ["suit", "kurta_set", "sherwani",                                  # full outfit
                  "shirt", "tshirt", "polo", "kurta", "hoodie",                      # tops
                  "jeans", "trousers", "pants", "shorts", "pyjama", "dhoti",         # bottoms
                  "jacket", "coat", "blazer", "nehru_jacket", "shoes", "accessory"]  # outerwear and extras
WOMEN_CATEGORIES = ["dress", "gown", "saree", "lehenga", "salwar", "anarkali", "jumpsuit", "coord_set",  # full dress
                    "top", "blouse", "tshirt", "shirt", "kurti",                                          # tops
                    "skirt", "jeans", "trousers", "pants", "palazzo", "leggings", "shorts",               # bottoms
                    "dupatta", "jacket", "coat", "shoes", "accessory"]                                    # extras
CATEGORIES = list(dict.fromkeys(WOMEN_CATEGORIES + MEN_CATEGORIES))
CATEGORIES_BY_GENDER = {"men": MEN_CATEGORIES, "women": WOMEN_CATEGORIES, "unisex": CATEGORIES}
PATTERNS = ["plain", "stripes", "checks", "floral", "printed", "geometric"]
STYLES = ["casual", "formal", "semiformal", "ethnic", "sportswear", "partywear", "streetwear"]
GENDERS = ["men", "women", "unisex"]
TEXTURES = ["unknown", "smooth", "denim", "knit", "leather", "textured"]


def _secret(instance):
    value = os.getenv("SECRET_KEY", "").strip()
    if value:
        return value
    if os.getenv("APP_ENV") == "production":
        raise RuntimeError("SECRET_KEY must be set in production")
    path = instance / "dev_secret"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip()


def load_config(overrides=None):
    o = overrides or {}
    instance = Path(o.get("INSTANCE_DIR") or BASE / "instance")
    instance.mkdir(parents=True, exist_ok=True)
    env = os.getenv
    cfg = {
        "APP_ENV": env("APP_ENV", "development"),
        "INSTANCE_DIR": str(instance),
        "SECRET_KEY": _secret(instance),
        "DATABASE_URL": env("DATABASE_URL") or f"sqlite:///{instance / 'fitmatcher.db'}",
        "CORS_ORIGINS": [x.strip().rstrip("/") for x in env("CORS_ORIGINS", "").split(",") if x.strip()],
        "STORAGE": env("STORAGE", "local"),
        "UPLOAD_DIR": str(instance / "uploads"),
        "MAX_FILE_BYTES": 8 * 1024 * 1024,
        "MAX_FILES": 12,
        "MAX_CONTENT_LENGTH": 100 * 1024 * 1024,
        "SMS_PROVIDER": env("SMS_PROVIDER", "console"),
        "TWILIO_ACCOUNT_SID": env("TWILIO_ACCOUNT_SID", ""),
        "TWILIO_AUTH_TOKEN": env("TWILIO_AUTH_TOKEN", ""),
        "TWILIO_FROM": env("TWILIO_FROM", ""),
        "TRUST_PROXY": env("TRUST_PROXY", "0") == "1",
        "MODEL_PATH": env("MODEL_PATH", ""),
        "RATE_LIMIT": True,
        "SCORING_WEIGHTS": json.loads((BASE / "scoring.json").read_text()),
    }
    cfg.update(o)
    return cfg