"""The garment alone on a transparent background, used to dress the mannequin.

The pixels are the user's own photo; only the background is made transparent.
"""
import io
from pathlib import Path

import cv2
import numpy as np
from flask import current_app
from PIL import Image

from ai.segmentation import segment
from services import image_service

MAX_SIDE = 900


def _cache(ref):
    stem = Path(ref.replace("cld:", "")).stem
    return Path(current_app.config["UPLOAD_DIR"]) / f"{stem}.cut1.png"


def make(jpeg):
    """Returns PNG bytes cropped to the garment."""
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    small = img.copy()
    small.thumbnail((480, 480))
    mask, _reliable = segment(np.array(small))
    alpha = cv2.resize(mask.astype(np.float32), img.size, interpolation=cv2.INTER_LINEAR)
    # Pull the edge in slightly so no rim of wall colour remains, then soften it.
    hard = cv2.erode((alpha > 0.5).astype(np.uint8), np.ones((3, 3), np.uint8))
    alpha = cv2.GaussianBlur(hard.astype(np.float32) * 255, (0, 0), 0.8).astype(np.uint8)
    out = img.convert("RGBA")
    out.putalpha(Image.fromarray(alpha))
    box = Image.fromarray(hard * 255).getbbox()
    if box:
        out = out.crop(box)
    buffer = io.BytesIO()
    out.save(buffer, "PNG")
    return buffer.getvalue()


def get(ref):
    path = _cache(ref)
    if path.exists():
        return path.read_bytes()
    data = make(image_service.load(ref))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data


def forget(ref):
    if ref:
        _cache(ref).unlink(missing_ok=True)
