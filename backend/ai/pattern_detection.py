"""Tells plain, stripes, checks and 'printed' apart. Fine fabric grain (denim, linen),
washes, creases and seams are deliberately ignored. Floral and geometric prints
cannot be separated reliably this way, so users confirm those."""
import cv2
import numpy as np


def _detail(rgb, mask):
    """Mid-scale colour variation inside the garment, with grain and shading removed."""
    lab = cv2.cvtColor(rgb.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    weight = mask.astype(np.float32)

    def blur(sigma):
        total = cv2.GaussianBlur(lab * weight[..., None], (0, 0), sigma)
        return total / np.maximum(cv2.GaussianBlur(weight, (0, 0), sigma), 1e-3)[..., None]

    return blur(1.6) - blur(12)


def analyse_pattern(rgb, mask):
    """Returns (pattern, confidence, textured)."""
    inner = cv2.erode(mask, np.ones((13, 13), np.uint8)) > 0
    if inner.sum() < 400:
        return "plain", 0.3, False
    band = _detail(rgb, mask)
    strength = np.linalg.norm(band, axis=2)[inner]
    textured = float((strength > 8).mean()) > 0.04
    busy = float((strength > 15).mean())
    if busy < 0.25:
        return "plain", round(max(0.5, 0.9 - busy), 2), textured
    light = band[..., 0] * inner

    def profile(axis):
        count = inner.sum(axis)
        usable = count > 40
        return float((light.sum(axis)[usable] / count[usable]).std()) if usable.any() else 0.0

    columns, rows = profile(0), profile(1)
    if columns > 6 and columns > 3 * rows:
        return "stripes", 0.7, True
    if rows > 6 and rows > 3 * columns:
        return "stripes", 0.7, True
    if min(columns, rows) > 6:
        return "checks", 0.65, True
    return "printed", 0.5, True
