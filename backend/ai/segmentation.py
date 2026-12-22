"""Cuts the garment out of its photo (GrabCut), dropping hangers. No model needed."""
import cv2
import numpy as np


def _row_background(lab):
    """Background estimate per row from the two side edges, so wall gradients and
    floors do not count as clothing."""
    w = lab.shape[1]
    b = max(2, w // 40)
    left = np.median(lab[:, :b], axis=1)
    right = np.median(lab[:, -b:], axis=1)
    top = np.median(lab[:b].reshape(-1, 3), axis=0)
    # A garment (sleeve) touching one side must not become "background".
    for edge, other in ((left, right), (right, left)):
        odd = (np.linalg.norm(edge - top, axis=1) > 30) & (np.linalg.norm(other - top, axis=1) < np.linalg.norm(edge - top, axis=1))
        edge[odd] = other[odd]
    t = np.linspace(0, 1, w, dtype=np.float32)[None, :, None]
    return left[:, None, :] * (1 - t) + right[:, None, :] * t


def _flood_background(rgb, difference):
    """Grow the background inwards from the frame. It follows soft studio shading
    (vignettes, wall-to-floor) but stops at the edge of the garment."""
    h, w = rgb.shape[:2]
    smooth = cv2.bilateralFilter(rgb, 5, 20, 5)
    filled = np.zeros((h + 2, w + 2), np.uint8)
    flags = 4 | cv2.FLOODFILL_MASK_ONLY | (1 << 8)
    step = max(4, min(h, w) // 40)
    seeds = [(x, y) for x in range(0, w, step) for y in (0, h - 1)]
    seeds += [(x, y) for y in range(0, h, step) for x in (0, w - 1)]
    for x, y in seeds:
        if difference[y, x] < 8 and not filled[y + 1, x + 1]:
            cv2.floodFill(smooth, filled, (x, y), 0, (1, 1, 1), (1, 1, 1), flags)
    return filled[1:-1, 1:-1] > 0


def _largest_parts(mask):
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if count <= 1:
        return mask
    areas = stats[1:, cv2.CC_STAT_AREA]
    keep = [i + 1 for i, a in enumerate(areas) if a >= max(areas.max() * 0.25, mask.size * 0.01)]
    return np.isin(labels, keep).astype(np.uint8)


def _fill_small_holes(mask, difference):
    """Fill pin holes, and holes that do not look like background (light stripes)."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats(1 - mask, connectivity=4)
    h, w = mask.shape
    for i in range(1, count):
        x, y, bw, bh, area = stats[i]
        if x == 0 or y == 0 or x + bw == w or y + bh == h:
            continue
        hole = labels == i
        leg_gap = y > h * 0.4 and bh > bw * 2.5 and area > mask.sum() * 0.004
        if not leg_gap and (area < mask.sum() * 0.02 or np.median(difference[hole]) > 10):
            mask[hole] = 1
    return mask


def _remove_hanger(lab, mask):
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        return mask
    top, bottom = ys.min(), ys.max()
    height = bottom - top + 1
    body = lab[top + height // 3: bottom + 1][mask[top + height // 3: bottom + 1] > 0]
    if len(body) < 200:
        return mask
    colour = np.median(body, axis=0)
    zone = np.zeros_like(mask)
    zone[top: top + int(height * 0.35)] = 1
    delta = lab - colour
    delta[..., 0] *= 0.7  # shading changes lightness more than a hanger would
    odd = ((np.linalg.norm(delta, axis=2) > 28) & (mask > 0) & (zone > 0)).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(odd, connectivity=8)
    area = mask.sum()
    result = mask.copy()
    for i in range(1, count):
        # Only small foreign pieces that stick out above the garment.
        if stats[i, cv2.CC_STAT_TOP] <= top + height * 0.04 and stats[i, cv2.CC_STAT_AREA] < area * 0.12:
            result[labels == i] = 0
    # Thin leftovers (metal hook, hanger tips) above the shoulders.
    opened = cv2.morphologyEx(result, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
    cut = top + int(height * 0.25)
    result[:cut] = opened[:cut]
    return _largest_parts(result)


def segment(rgb):
    """Returns (mask 0/1 uint8, reliable)."""
    h, w = rgb.shape[:2]
    lab = cv2.cvtColor(rgb.astype(np.float32) / 255, cv2.COLOR_RGB2LAB)
    background = _row_background(lab)
    difference = np.linalg.norm(lab - background, axis=2)

    start = np.where(difference > 9, cv2.GC_PR_FGD, cv2.GC_PR_BGD).astype(np.uint8)
    b = max(2, min(h, w) // 60)
    for edge in (np.s_[:b, :], np.s_[:, :b], np.s_[:, -b:]):
        start[edge] = np.where(difference[edge] > 16, cv2.GC_PR_FGD, cv2.GC_BGD)
    start[(difference > 28)] = cv2.GC_PR_FGD
    flooded = _flood_background(rgb, difference)
    if flooded.mean() < 0.92:
        sure = cv2.erode(flooded.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        start[flooded] = cv2.GC_PR_BGD
        start[sure] = cv2.GC_BGD
    probable = (start == cv2.GC_PR_FGD).mean()
    if 0.02 < probable < 0.97:
        cv2.setRNGSeed(0)
        models = np.zeros((1, 65)), np.zeros((1, 65))
        cv2.grabCut(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), start, None, *models, 4, cv2.GC_INIT_WITH_MASK)
    mask = np.isin(start, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    # Light stripes can match the wall. Bridge them, but only where the background
    # flood from the frame never reached.
    bridged = cv2.morphologyEx(np.pad(mask, 12), cv2.MORPH_CLOSE, np.ones((19, 19), np.uint8))[12:-12, 12:-12]
    mask = mask | (bridged & (~flooded).astype(np.uint8))
    mask = _fill_small_holes(_largest_parts(mask), difference)
    mask = _remove_hanger(lab, mask)

    share = mask.mean()
    if share < 0.05 or share > 0.92:
        centre = np.zeros((h, w), np.uint8)
        centre[h // 5: 4 * h // 5, w // 5: 4 * w // 5] = 1
        return centre, False
    return mask, True
