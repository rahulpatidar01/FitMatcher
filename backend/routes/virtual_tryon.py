"""FitMatcher Virtual Try-On API."""

from io import BytesIO

from flask import Blueprint, request, send_file

from extensions import rate_limit
from services import virtual_tryon_service
from services.virtual_tryon_service import InvalidImageError
from utils.responses import ApiError
from utils.security import login_required

bp = Blueprint(
    "virtual_tryon",
    __name__,
    url_prefix="/api/virtual-tryon"
)

ALLOWED_CATEGORIES = {
    "tops",
    "bottoms",
    "one-pieces"
}

ALLOWED_PHOTO_TYPES = {
    "model",
    "flat-lay"
}

MAX_FILE_BYTES = 30 * 1024 * 1024


@bp.post("/generate")
@rate_limit(5, 3600)
@login_required
def generate():
    """Generate a virtual try-on image."""

    person = request.files.get("person_image")
    garment = request.files.get("garment_image")

    if not person or not garment:
        raise ApiError("required_fields", 400)

    person_bytes = person.read(MAX_FILE_BYTES + 1)
    garment_bytes = garment.read(MAX_FILE_BYTES + 1)

    if not person_bytes or not garment_bytes:
        raise ApiError("invalid_request", 400)

    if (
        len(person_bytes) > MAX_FILE_BYTES
        or len(garment_bytes) > MAX_FILE_BYTES
    ):
        raise ApiError("file_too_large", 413)

    category = request.form.get(
        "category", "tops"
    ).strip().lower()

    photo_type = request.form.get(
        "garment_photo_type", "flat-lay"
    ).strip().lower()

    if category not in ALLOWED_CATEGORIES:
        raise ApiError("invalid_request", 400, "category")

    if photo_type not in ALLOWED_PHOTO_TYPES:
        raise ApiError("invalid_request", 400, "garment_photo_type")

    fast = request.form.get(
        "fast", "true"
    ).lower() in ("true", "1", "yes")

    try:
        image_bytes = virtual_tryon_service.generate(
            person_bytes=person_bytes,
            garment_bytes=garment_bytes,
            category=category,
            garment_photo_type=photo_type,
            fast=fast
        )

        return send_file(
            BytesIO(image_bytes),
            mimetype="image/jpeg",
            download_name="fitmatcher-tryon.jpg"
        )

    except InvalidImageError:
        raise ApiError("invalid_request", 400)

    except Exception:
        from flask import current_app

        current_app.logger.exception(
            "FitMatcher virtual try-on failed"
        )
        raise ApiError("tryon_generation_failed", 502)