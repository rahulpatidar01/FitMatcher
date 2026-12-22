"""Validate, normalise and store images."""
import hashlib, io, uuid, warnings
from pathlib import Path

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

from services import cloudinary_service
from utils.responses import ApiError
from utils.security import sign

Image.MAX_IMAGE_PIXELS = 40_000_000
ALLOWED = {"JPEG", "PNG", "WEBP"}


def read_upload(storage):
    """Return (PIL image, jpeg bytes, sha256 of the original file)."""
    raw = storage.read(current_app.config["MAX_FILE_BYTES"] + 1)
    if len(raw) > current_app.config["MAX_FILE_BYTES"]:
        raise ApiError("file_too_large", 413)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            img = Image.open(io.BytesIO(raw))
            if img.format not in ALLOWED:
                raise ApiError("invalid_image", 415)
            img = ImageOps.exif_transpose(img)
            img.load()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError,
            Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ApiError("invalid_image", 415)
    if min(img.size) < 64:
        raise ApiError("image_too_small")
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        flat = Image.new("RGB", img.size, "white")
        flat.paste(img, mask=img.getchannel("A"))
        img = flat
    img = img.convert("RGB")
    img.thumbnail((1400, 1400))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)  # re-encoding drops EXIF/GPS data
    return img, out.getvalue(), hashlib.sha256(raw).hexdigest()


def dhash(img):
    """64-bit difference hash, used to point out near-identical photos."""
    small = list(img.convert("L").resize((9, 8)).tobytes())
    bits = "".join("1" if small[r * 9 + c] > small[r * 9 + c + 1] else "0" for r in range(8) for c in range(8))
    return f"{int(bits, 2):016x}"


def _local(ref):
    return Path(current_app.config["UPLOAD_DIR"]) / Path(ref).name


def save(data):
    name = uuid.uuid4().hex
    if current_app.config["STORAGE"] == "cloudinary":
        return "cld:" + cloudinary_service.upload(data, "fitmatcher/" + name)
    Path(current_app.config["UPLOAD_DIR"]).mkdir(parents=True, exist_ok=True)
    _local(name + ".jpg").write_bytes(data)
    return name + ".jpg"


def delete(ref):
    if not ref:
        return
    from services import cutout_service  # imported late: it reads images through this module
    cutout_service.forget(ref)
    if ref.startswith("cld:"):
        try:
            cloudinary_service.delete(ref[4:])
        except Exception:
            current_app.logger.warning("Could not delete remote image")
    else:
        _local(ref).unlink(missing_ok=True)


def load(ref):
    if ref.startswith("cld:"):
        return cloudinary_service.fetch(ref[4:])
    path = _local(ref)
    if not path.exists():
        raise ApiError("not_found", 404)
    return path.read_bytes()


def media_url(ref, kind="media"):
    """Short-lived signed path usable in <img src>; the file itself is never public."""
    return f"/api/{kind}/" + sign({"kind": kind, "ref": ref}, 6 * 3600) if ref else None
