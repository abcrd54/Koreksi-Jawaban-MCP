"""Deteksi garis grid yang andal memakai HoughLinesP (tahan cetakan putus).

Mengembalikan posisi garis vertikal & horizontal yang sudah dikelompokkan,
untuk merekonstruksi sel tabel LJK.
"""

from __future__ import annotations

import cv2
import numpy as np


def hough_segments(ink: np.ndarray, thresh: int = 35, minlen: int = 16, maxgap: int = 8):
    """Segmen garis (x0,y0,x1,y1) dari masker tinta."""
    lines = cv2.HoughLinesP(
        ink, 1, np.pi / 180, threshold=thresh, minLineLength=minlen, maxLineGap=maxgap
    )
    if lines is None:
        return []
    return [tuple(map(int, r)) for r in lines.reshape(-1, 4)]


def split_vh(segs):
    """Pisahkan segmen menjadi (vertikal, horizontal)."""
    vs, hs = [], []
    for x0, y0, x1, y1 in segs:
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        if dy >= dx:  # vertikal
            vs.append((x0 + x1) / 2.0, )  # placeholder
        else:
            hs.append((y0 + y1) / 2.0, )
    return vs, hs


def cluster_positions(items, bin_size: int = 4, gap: int = 6, min_weight: float = 0.0):
    """Kelompokkan (posisi, bobot) menjadi klaster -> pusat berbobot.

    items: daftar (posisi, bobot). Mengembalikan pusat tiap klaster.
    """
    if not items:
        return []
    arr = np.array(items, dtype=np.float32)
    pos, w = arr[:, 0], arr[:, 1]
    lo, hi = pos.min(), pos.max()
    nb = int((hi - lo) / bin_size) + 2
    hist = np.zeros(nb, dtype=np.float32)
    for p, wt in zip(pos, w):
        hist[int((p - lo) / bin_size)] += wt
    on = hist > max(hist.max() * 0.18, min_weight)
    centers = []
    i, n = 0, len(on)
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j]:
                j += 1
            seg = hist[i:j]
            idx = np.arange(i, j)
            c = (idx * seg).sum() / max(seg.sum(), 1e-6)
            centers.append(lo + c * bin_size)
            i = j
        else:
            i += 1
    return centers


def vertical_positions(ink, band=None, minlen=16):
    """Pusat garis vertikal (koordinat x) pada pita, diboboti panjang."""
    if band is not None:
        y0, y1 = band
        sub = ink[y0:y1, :]
    else:
        sub = ink
        y0 = 0
    segs = hough_segments(sub, minlen=minlen)
    items = []
    for x0, ya, x1, yb in segs:
        if abs(yb - ya) >= abs(x1 - x0):
            items.append(((x0 + x1) / 2.0, abs(yb - ya)))
    return cluster_positions(items)


def horizontal_positions(ink, band=None, minlen=40):
    if band is not None:
        y0, y1 = band
        sub = ink[y0:y1, :]
    else:
        sub = ink
    segs = hough_segments(sub, minlen=minlen)
    items = []
    for x0, y0, x1, y1 in segs:
        if abs(x1 - x0) >= abs(y1 - y0):
            items.append(((y0 + y1) / 2.0, abs(x1 - x0)))
    return cluster_positions(items)
