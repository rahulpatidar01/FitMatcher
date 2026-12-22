from flask import Blueprint

from config import LANGUAGES
from utils.responses import ok

bp = Blueprint("languages", __name__, url_prefix="/api")


@bp.get("/languages")
def languages():
    return ok(LANGUAGES)
