"""Clothing analysis.

Category: an optional ONNX classifier (MODEL_PATH) or, without one, a silhouette
heuristic whose confidence is deliberately low so the UI asks the user to confirm.
"""
import json
from pathlib import Path

import cv2
import numpy as np

from ai.colour_detection import colour_name, detect_colours, foreground_mask
from ai.garment_look import category_hints, combine, dressiness, leg_ratio
from ai.pattern_detection import analyse_pattern
from ai.style_detection import detect_style, formality_label
from config import CATEGORIES

_sessions = {}


def model_predict(rgb, model_path):
    """Contract: NCHW float input 224x224, ImageNet normalisation, one logit per label.
    Labels: JSON list next to the model (<model>.labels.json) using FitMatcher categories."""
    import onnxruntime
    if model_path not in _sessions:
        labels = json.loads(Path(model_path).with_suffix(".labels.json").read_text())
        _sessions[model_path] = (onnxruntime.InferenceSession(model_path), labels)
    session, labels = _sessions[model_path]
    x = cv2.resize(rgb, (224, 224)).astype(np.float32) / 255
    x = (x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    logits = session.run(None, {session.get_inputs()[0].name: x})[0][0]
    p = np.exp(logits - logits.max())
    p /= p.sum()
    i = int(p.argmax())
    if labels[i] not in CATEGORIES:
        return None
    return labels[i], float(p[i])


def shape_guess(mask, reliable):
    """Silhouette heuristic. Confidence stays low so the user is asked to confirm."""
    ys, xs = np.nonzero(mask)
    if not reliable or len(xs) == 0:
        return "tshirt", 0.1
    crop = mask[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    h, w = crop.shape
    aspect = h / w
    widths = crop.sum(axis=1) / w

    def width_at(start, end):
        return float(widths[int(h * start): max(int(h * end), int(h * start) + 1)].mean())

    parts = cv2.connectedComponents(mask)[0] - 1
    if aspect < 0.7 or (parts >= 2 and aspect < 1.0):
        return "shoes", 0.45 if parts >= 2 else 0.35
    lower = crop[int(h * 0.6): int(h * 0.95), int(w * 0.4): int(w * 0.6)]
    split = lower.size > 0 and (lower.mean(axis=0) < 0.25).any()
    top, bottom = width_at(0.02, 0.08), width_at(0.82, 0.97)
    if split:
        return ("trousers", 0.6) if aspect > 1.4 else ("shorts", 0.45)
    if aspect > 1.65:
        return ("trousers", 0.5) if top > bottom * 0.45 else ("dress", 0.35)
    if top > 0.45 and width_at(0.18, 0.24) < 0.75 and bottom > top * 1.25:
        return "skirt", 0.35
    # Long sleeves hang beside the body and keep the silhouette wide further down.
    if width_at(0.6, 0.7) > 0.75:
        return "shirt", 0.45
    return "tshirt", 0.4


def analyse(image, model_path=""):
    """image: RGB PIL image. Returns {attribute: (value, confidence)}.
    `colour_hex` is internal and used for scoring."""
    small = image.copy()
    small.thumbnail((480, 480))
    rgb = np.array(small)
    mask, reliable = foreground_mask(rgb)
    category = None
    if model_path and Path(model_path).exists():
        category = model_predict(rgb, model_path)
    colours = detect_colours(rgb, mask)
    name = colour_name(colours["dominant"])
    second = colour_name(colours["secondary"]) if colours["secondary"] else "none"
    pattern, pattern_confidence, textured = analyse_pattern(rgb, mask)
    if category is None:
        category = shape_guess(mask, reliable)
        # Trousers in washed blue, or with a visible weave in black or grey, are usually denim.
        denim = name in ("blue", "lightblue") or (textured and name in ("blue", "lightblue", "navy", "black", "grey"))
        if category[0] == "trousers" and denim:
            category = ("jeans", category[1])
    style = detect_style(category[0], pattern, name, textured)
    conf = round(min(0.95, 0.4 + colours["share"] * 0.6) if reliable else 0.4, 2)
    measured = dressiness(rgb, mask) if reliable else None
    denim_look = category[0] == "jeans"
    hints = category_hints(category[0], category[1] if reliable else 0, denim_look, leg_ratio(mask) if reliable else None)
    extra = {"dressiness": (str(combine(measured, pattern)), 0.5)} if measured else {}
    return {
        **extra,
        "hints": (hints, 1.0),
        "category": (category[0], round(category[1], 2)),
        "primary_colour": (name, conf),
        "secondary_colour": (second, conf if second != "none" else 0.7),
        "colour_hex": (colours["dominant"], conf),
        "colour_family": (colours["family"], conf),
        "pattern": (pattern, pattern_confidence if reliable else 0.3),
        "style": style,
        "formality": (formality_label(style[0]), 0.4),
        "texture": ("textured" if textured else "smooth", 0.35),
    }