"""Ekstraksi struktur grid LJK dari masker tinta.

LJK adalah formulir bertabel. Garis tabel dipisahkan dari teks/huruf dengan
morfologi (opening) memakai kernel panjang: hanya goresan panjang (garis tabel)
yang tersisa. Dari posisi garis, sel kotak opsi dapat dihitung sebagai persegi
di antara persilangan garis.
"""

from __future__ import annotations

import cv2
import numpy as np


def horizontal_lines(ink: np.ndarray, min_len: int = 40) -> np.ndarray:
    """Masker goresan horizontal sepanjang >= min_len (garis baris tabel)."""
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (min_len, 1))
    return cv2.morphologyEx(ink, cv2.MORPH_OPEN, k)


def vertical_lines(ink: np.ndarray, min_len: int = 30) -> np.ndarray:
    """Masker goresan vertikal setinggi >= min_len (garis kolom/kotak)."""
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (1, min_len))
    return cv2.morphologyEx(ink, cv2.MORPH_OPEN, k)


def _clusters(prof: np.ndarray, thresh: float, min_gap: int = 2):
    """Kelompokkan indeks bernilai tinggi pada profil 1D menjadi klaster.

    Mengembalikan daftar (pusat, awal, akhir) tiap klaster.
    """
    on = prof > thresh
    out = []
    i = 0
    n = len(on)
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j]:
                j += 1
            out.append(((i + j - 1) / 2.0, i, j))
            i = j
        else:
            i += 1
    # Gabungkan klaster yang berdekatan.
    merged = []
    for c in out:
        if merged and c[1] - merged[-1][2] <= min_gap:
            p, s, e = merged[-1]
            ns, ne = s, c[2]
            merged[-1] = ((ns + ne - 1) / 2.0, ns, ne)
        else:
            merged.append(c)
    return merged


def line_positions(line_mask: np.ndarray, axis: int, thresh_frac: float = 0.5):
    """Posisi garis (koordinat di sepanjang axis tegak lurus garis).

    axis=0 -> cari posisi y (garis horizontal); axis=1 -> posisi x (garis vertikal).
    """
    prof = line_mask.sum(axis=1 if axis == 0 else 0).astype(np.float32)
    thresh = max(prof.max() * thresh_frac, 4.0)
    return _clusters(prof, thresh)


def line_segments(line_mask: np.ndarray, min_len: int = 40):
    """Kembalikan segmen garis sebagai (panjang, orientasi, koordinat_tengah, span).

    orientasi 'h' (horizontal) atau 'v' (vertikal). Tiap komponen terhubung
    pada masker garis dianggap satu segmen.
    """
    segs = []
    n, _, stats, _ = cv2.connectedComponentsWithStats(line_mask, connectivity=8)
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if w >= h and w >= min_len:
            segs.append((w, "h", y + h / 2.0, x, x + w))
        elif h > w and h >= min_len:
            segs.append((h, "v", x + w / 2.0, y, y + h))
    segs.sort(key=lambda s: -s[0])
    return segs


def boxes_from_grid(hmask, vmask, region=None):
    """Bangun sel kotak dari persilangan garis horizontal & vertikal.

    region = (x0, y0, x1, y1) untuk membatasi area. Mengembalikan daftar
    (x, y, w, h) untuk setiap sel.
    """
    x0, y0, x1, y1 = region if region is not None else (0, 0, vmask.shape[1], hmask.shape[0])
    sub_h = hmask[y0:y1, x0:x1]
    sub_v = vmask[y0:y1, x0:x1]
    ys = line_positions(sub_h, axis=0)
    xs = line_positions(sub_v, axis=1)
    cells = []
    for yi in range(len(ys) - 1):
        ya, yb = int(ys[yi][0]), int(ys[yi + 1][0])
        if yb - ya < 8:
            continue
        for xi in range(len(xs) - 1):
            xa, xb = int(xs[xi][0]), int(xs[xi + 1][0])
            if xb - xa < 8:
                continue
            cells.append((x0 + xa, y0 + ya, xb - xa, yb - ya))
    return cells
