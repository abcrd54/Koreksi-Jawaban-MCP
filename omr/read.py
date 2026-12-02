"""Pembaca jawaban LJK dari citra hasil koreksi perspektif.

Struktur LJK (formulir tetap):
  I.   Pilihan Ganda : 5 blok x 4 baris, tiap baris 4 kotak (A B C D) + kolom nomor
  II.  PG Kompleks   : 4 blok (21-24), tiap blok 4 kotak centang (A-D) tersusun vertikal
  III. Benar/Salah   : 4 blok (25-28), tiap blok 4 sub-butir (1-4) x (B S)

Tiap kotak dibaca sebagai rasio kepekatan tinta pada inset-nya. Tanda buatan
siswa (silang/centang) menambah tinta sehingga kotak terisi menjadi pencilan
dibanding saudara-saudaranya dalam satu baris pertanyaan.
"""

from __future__ import annotations

import cv2
import numpy as np

from .preprocess import ink_mask, to_gray
from .grid import horizontal_lines, vertical_lines, line_positions


def paper_bounds(bgr):
    gray = to_gray(bgr)
    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    th = cv2.morphologyEx(th, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15)))
    cnts, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return (0, 0, bgr.shape[1], bgr.shape[0])
    return cv2.boundingRect(max(cnts, key=cv2.contourArea))


def _runs(on: np.ndarray, min_len: int = 1):
    out = []
    i, n = 0, len(on)
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j]:
                j += 1
            if j - i >= min_len:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def band_extent(ink, band):
    """Rentang kolom [x0,x1] yang berisi tinta pada pita (untuk lebar area jawaban)."""
    y0, y1 = band
    prof = ink[y0:y1, :].sum(axis=0)
    nz = np.nonzero(prof)[0]
    if len(nz) == 0:
        return (0, ink.shape[1])
    return (int(nz[0]), int(nz[-1]) + 1)


def grid_lines(ink, region, h_min=90, v_min=16):
    """Posisi garis pemisah baris (y) dan kolom (x) di dalam region (x0,y0,x1,y1)."""
    x0, y0, x1, y1 = region
    sub = ink[y0:y1, x0:x1]
    hmask = horizontal_lines(sub, min_len=h_min)
    vmask = vertical_lines(sub, min_len=v_min)
    ys = [c[0] for c in line_positions(hmask, axis=0, thresh_frac=0.40)]
    xs = [c[0] for c in line_positions(vmask, axis=1, thresh_frac=0.40)]
    return xs, ys


def cell_density(ink, cell, inset=0.20):
    """Rasio kepekatan tinta pada inset sel (abaikan garis pinggir kotak)."""
    x, y, w, h = cell
    ix, iy = int(w * inset), int(h * inset)
    sub = ink[y + iy:y + h - iy, x + ix:x + w - ix]
    if sub.size == 0:
        return 0.0
    return float((sub > 0).mean())


def _cells_from(xs, ys, x0, y0):
    """Bangun sel (x,y,w,h) dari daftar batas kolom xs dan baris ys (relatif)."""
    cells = []
    for yi in range(len(ys) - 1):
        ya, yb = int(ys[yi]), int(ys[yi + 1])
        if yb - ya < 10:
            continue
        row = []
        for xi in range(len(xs) - 1):
            xa, xb = int(xs[xi]), int(xs[xi + 1])
            if xb - xa < 8:
                continue
            row.append((x0 + xa, y0 + ya, xb - xa, yb - ya))
        cells.append(row)
    return cells


def read_pg(ink, band, n_blocks=5, n_opts=4):
    """Baca Bagian I (Pilihan Ganda). Mengembalikan (answers, boxes).

    answers: dict nomor -> (huruf|None, keyakinan)
    boxes  : daftar (cell, nomor, huruf, terisi) untuk visualisasi.
    """
    y0, y1 = band
    x0, x1 = band_extent(ink, band)
    bw = (x1 - x0) / n_blocks
    answers = {}
    boxes = []
    q = 1
    for bi in range(n_blocks):
        bx0 = int(x0 + bi * bw)
        bx1 = int(x0 + (bi + 1) * bw)
        region = (bx0, y0, bx1, y1)
        xs, ys = grid_lines(ink, region, h_min=max(60, (bx1 - bx0) // 2), v_min=16)
        rows = _cells_from(xs, ys, bx0, y0)
        for row in rows:
            # Sel opsi = sel berbentuk mendekati persegi (lebar < 45), ambil 4 terakhir.
            opts = [c for c in row if c[2] < 45]
            opts = opts[-n_opts:]
            if len(opts) < n_opts:
                q += 1
                continue
            dens = [cell_density(ink, c) for c in opts]
            order = sorted(range(len(dens)), key=lambda i: -dens[i])
            top, second = order[0], order[1]
            gap = dens[top] - dens[second]
            pick = "ABCD"[top] if gap >= 0.10 else None
            answers[q] = (pick, round(gap, 3))
            for i, c in enumerate(opts):
                boxes.append((c, q, "ABCD"[i], i == top and gap >= 0.10))
            q += 1
    return answers, boxes
