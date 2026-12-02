"""Pembaca jawaban LJK — deteksi kolom (Hough) + baris (profil batas) + outlier.

Struktur LJK (formulir tetap):
  I.   Pilihan Ganda : 5 blok x 4 baris, tiap baris 4 kotak (A B C D)
  II.  PG Kompleks   : 4 blok (21-24), tiap blok 4 kotak centang (A-D) vertikal
  III. Benar/Salah   : 4 blok (25-28), tiap blok 4 sub-butir (1-4) x (B S)

Pembacaan tanda memakai perbandingan antar opsi dalam satu baris (sibling
outlier): opsi yang ditandai (silang/centang) lebih pekat daripada saudaranya.
"""

from __future__ import annotations

import numpy as np

from .preprocess import ink_mask
from .read import paper_bounds, cell_density, _runs
from .lines import vertical_positions, cluster_positions, hough_segments


# ---------------------------------------------------------------- geometri

def content_and_ink(warped):
    x, y, w, h = paper_bounds(warped)
    content = warped[y:y + h, x:x + w]
    return content, ink_mask(content)


def option_columns(ink, band, x_lo=None, x_hi=None, lo=20, hi=45):
    """Batas kolom opsi (x) via garis vertikal + klasifikasi celah.

    Mengembalikan daftar (x_left, x_right) tiap kolom opsi (celah ~20-45px),
    membuang kolom nomor (lebih lebar) & celah antar blok (lebih sempit).
    """
    vs = vertical_positions(ink, band=band, minlen=14)
    if x_lo is None:
        x_lo = min(vs) if vs else 0
    if x_hi is None:
        x_hi = max(vs) if vs else ink.shape[1]
    cols = []
    for a, b in zip(vs[:-1], vs[1:]):
        w = b - a
        if lo <= w <= hi and a >= x_lo - 1 and b <= x_hi + 1:
            cols.append((a, b))
    return cols


def row_bands(ink, cols, band, coverage=0.75, h_lo=30, h_hi=62):
    """Pita interior kotak (y_top, y_bottom) dari batas kuat antar kolom opsi.

    Batas kuat (tinta hampir penuh di banyak kolom) = pemisah antar kotak.
    Ambang dibuat dinamis (50% dari puncak) agar tahan terhadap pergeseran
    kecil antar kolom akibat sisa distorsi perspektif.
    """
    y0, y1 = band
    n = y1 - y0
    if not cols or n <= 0:
        return []
    hits = np.zeros(n, dtype=np.float32)
    for a, b in cols:
        a, b = int(a), int(b)
        w = max(b - a, 1)
        cov = (ink[y0:y1, a:b] > 0).sum(axis=1) / float(w)
        hits += (cov >= coverage).astype(np.float32)
    if hits.max() <= 0:
        return []
    border = hits >= max(hits.max() * 0.5, 1.0)
    lines = [c[0] for c in _clusters_bool(border)]
    bands = []
    for p, q in zip(lines[:-1], lines[1:]):
        h = q - p
        if h_lo <= h <= h_hi:
            bands.append((int(y0 + p), int(y0 + q)))  # koordinat absolut
    return bands


def _clusters_bool(on, min_len=1):
    out = []
    i, n = 0, len(on)
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j]:
                j += 1
            out.append(((i + j - 1) / 2.0, i, j))
            i = j
        else:
            i += 1
    return out


def cells_from_borders(borders, min_h=16):
    """Dari posisi batas (y), buat pita sel (y_top, y_bottom) antara pasangan."""
    bands = []
    for a, b in zip(borders[:-1], borders[1:]):
        if b - a >= min_h:
            bands.append((int(a), int(b)))
    return bands


# ---------------------------------------------------------------- pembacaan

def _pick(dens, margin):
    order = sorted(range(len(dens)), key=lambda i: -dens[i])
    top, second = order[0], (order[1] if len(order) > 1 else 0)
    gap = dens[top] - dens[second]
    ratio = dens[top] / max(dens[second], 1e-6)
    ok = gap >= margin and ratio >= 1.15
    return (top, gap) if ok else (None, gap)


def read_pg(ink, band, n_blocks=5, n_opts=4, margin=0.06):
    """Baca Bagian I (Pilihan Ganda). -> (answers, boxes)."""
    cols = option_columns(ink, band, lo=22, hi=38)
    ybands = row_bands(ink, cols, band)
    answers, boxes = {}, []

    # Kelompokkan kolom opsi menjadi blok (4 kolom berurutan per blok).
    blocks = [cols[i:i + n_opts] for i in range(0, len(cols), n_opts)]

    for bi, block in enumerate(blocks):
        if len(block) < n_opts:
            continue
        for ri, (yt, yb) in enumerate(ybands):
            q = bi * len(ybands) + ri + 1
            cells = [(int(a), yt, int(b - a), yb - yt) for a, b in block]
            dens = [cell_density(ink, c, inset=0.12) for c in cells]
            top, gap = _pick(dens, margin)
            answers[q] = ("ABCD"[top] if top is not None else None, round(gap, 3))
            for i, c in enumerate(cells):
                boxes.append((c, q, "ABCD"[i], i == top))
    return answers, boxes
