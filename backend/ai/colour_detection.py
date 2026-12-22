"""Foreground segmentation, dominant colour extraction and colour naming."""
import colorsys

import cv2
import numpy as np

from ai.segmentation import segment as foreground_mask  # noqa: F401


# Representative values, used when the user corrects a colour by name.
PALETTE = {"black": "#161616", "white": "#f5f5f5", "grey": "#8a8a8a", "navy": "#1f2a52", "blue": "#2f6fd0",
           "lightblue": "#9cc3ea", "teal": "#12807c", "green": "#2e8b45", "olive": "#6f7333",
           "yellow": "#eccb2f", "orange": "#e8771f", "red": "#cc2a2a", "maroon": "#6e1423",
           "pink": "#e87ba8", "purple": "#7a3fa8", "brown": "#7a4a26", "beige": "#d7c4a1"}


def _blueness(hex_value):
    """LAB b*: clearly negative means the shade leans blue even if it looks greyish."""
    pixel = np.array([[[int(hex_value[i:i + 2], 16) / 255 for i in (1, 3, 5)]]], np.float32)
    return float(cv2.cvtColor(pixel, cv2.COLOR_RGB2LAB)[0, 0, 2])


def colour_name(hex_value):
    r, g, b = (int(hex_value[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    chroma = max(r, g, b) - min(r, g, b)
    hue = h * 360
    if l < 0.16:
        return "black"
    if l > 0.86 and chroma < 0.12:
        return "white"
    if chroma < 0.13 and 195 <= hue < 255 and _blueness(hex_value) < -4.5:
        # Washed denim and other muted blues.
        return "navy" if l < 0.31 else "lightblue" if l > 0.58 else "blue"
    if chroma < 0.09:
        return "grey"
    if 20 <= hue < 55 and l > 0.62 and chroma < 0.45:
        return "beige"
    if 12 <= hue < 48 and l < 0.45:
        return "brown"
    if 195 <= hue < 255 and l < 0.31:
        return "navy"
    if hue < 12 or hue >= 345:
        return "maroon" if l < 0.32 else ("pink" if l > 0.7 else "red")
    if hue < 40:
        return "orange"
    if hue < 68:
        return "olive" if l < 0.42 else "yellow"
    if hue < 160:
        return "olive" if hue < 95 and l < 0.42 else "green"
    if hue < 195:
        return "teal"
    if hue < 255:
        return "lightblue" if l > 0.65 else "blue"
    if hue < 300:
        return "purple"
    return "pink"


def colour_family(name):
    if name in ("black", "white", "grey", "beige", "navy", "brown"):
        return "neutral"
    if name in ("red", "orange", "yellow", "pink", "maroon"):
        return "warm"
    return "cool"


def detect_colours(rgb, mask):
    pixels = rgb[mask > 0].astype(np.float32)
    if len(pixels) > 6000:
        pixels = pixels[np.random.default_rng(0).choice(len(pixels), 6000, replace=False)]
    k = min(4, len(pixels))
    cv2.setRNGSeed(0)
    _, labels, centres = cv2.kmeans(pixels, k, None,
                                    (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0),
                                    4, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.ravel(), minlength=k)
    found = []
    for i in np.argsort(counts)[::-1]:
        value = "#%02x%02x%02x" % tuple(int(round(x)) for x in centres[i])
        found.append((value, colour_name(value), counts[i] / counts.sum()))
    dominant = found[0]
    share = sum(f[2] for f in found if f[1] == dominant[1])
    secondary = next((f for f in found[1:] if f[1] != dominant[1] and f[2] > 0.1), None)
    return {"dominant": dominant[0], "secondary": secondary[0] if secondary else "",
            "family": colour_family(dominant[1]), "share": float(share)}
