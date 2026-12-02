"""Deteksi bagian LJK otomatis via kepadatan garis kotak.

Area jawaban (PG, Kompleks, B/S) berisi grid kotak dengan banyak garis
vertikal pendek. Baris judul & area uraian jauh lebih sedikit. Dengan
mengukur kepadatan garis vertikal per baris, tiga area jawaban dapat
ditemukan secara konsisten antar foto.
"""

from __future__ import annotations

import cv2
import numpy as np

from .grid import vertical_lines, horizontal_lines


def _row_density(mask, k=9):
    prof = mask.sum(axis=1).astype(np.float32)
    ker = np.ones(k, np.float32) / k
    return np.convolve(prof, ker, mode="same")


def _bands(on, min_h=60):
    out = []
    i, n = 0, len(on)
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j]:
                j += 1
            if j - i >= min_h:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def detect_section_bands(bgr):
    """Kembalikan {'pg':(y0,y1), 'kompleks':(y0,y1), 'bs':(y0,y1)} atau None."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) if bgr.ndim == 3 else bgr
    # Tinta: ambang adaptif ringan.
    ink = cv2.adaptiveThreshold(cv2.GaussianBlur(gray, (3, 3), 0), 255,
                                cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 41, 12)
    v = vertical_lines(ink, min_len=16)
    dens = _row_density(v, k=9)

    if dens.max() <= 0:
        return None
    on = dens > (dens.max() * 0.22)
    bands = _bands(on, min_h=55)

    # Tiga area kotak terbesar (PG terlebar, lalu KMP, lalu BS).
    bands = sorted(bands, key=lambda b: -(b[1] - b[0]))
    if len(bands) < 3:
        return None
    bands = sorted(bands[:3])  # urutkan menurut y
    return {
        "pg": (int(bands[0][0]), int(bands[0][1])),
        "kompleks": (int(bands[1][0]), int(bands[1][1])),
        "bs": (int(bands[2][0]), int(bands[2][1])),
    }
