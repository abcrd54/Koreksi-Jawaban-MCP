"""Mesin OMR lengkap: baca seluruh bagian LJK lalu nilai terhadap kunci.

Bagian:
  I.   Pilihan Ganda (PG)     : 5 blok x 4 baris x 4 opsi (A-D)  -> 1 jawaban
  II.  PG Kompleks (KMP)      : 4 blok x 4 kotak centang (A-D)   -> multi jawaban
  III. Benar/Salah (BS)       : 4 blok x 4 sub x 2 opsi (B/S)    -> 1 jawaban per sub

Keluaran read_form = dict jawaban terstruktur + kotak untuk visualisasi.
"""

from __future__ import annotations

import numpy as np

from .geometry import find_document, rectify
from .reader import content_and_ink, option_columns, row_bands, cell_density, _pick


def _read_single_choice(ink, band, n_blocks, n_opts, lo, hi, labels, margin=0.06):
    """Baca bagian dengan satu jawaban per baris (PG, per-sub BS)."""
    cols = option_columns(ink, band, lo=lo, hi=hi)
    ybands = row_bands(ink, cols, band, h_lo=26, h_hi=70)
    answers, boxes = {}, []
    blocks = [cols[i:i + n_opts] for i in range(0, len(cols), n_opts)]
    for bi, block in enumerate(blocks):
        if len(block) < n_opts:
            continue
        for ri, (yt, yb) in enumerate(ybands):
            key = bi * len(ybands) + ri + 1
            cells = [(int(a), yt, int(b - a), yb - yt) for a, b in block]
            dens = [cell_density(ink, c, inset=0.12) for c in cells]
            top, gap = _pick(dens, margin)
            answers[key] = (labels[top] if top is not None else None, round(gap, 3))
            for i, c in enumerate(cells):
                boxes.append((c, key, labels[i], i == top))
    return answers, boxes


def _read_multi(ink, band, n_blocks, lo, hi, labels, thresh=0.27):
    """Baca bagian centang (Kompleks): tiap kotak dinilai terisi/tidak."""
    cols = option_columns(ink, band, lo=lo, hi=hi)
    ybands = row_bands(ink, cols, band, coverage=0.5, h_lo=22, h_hi=80)
    answers, boxes = {}, []
    # Kolom = 4 kolom centang (1 per blok). Baris = 4 opsi (A-D).
    cols = cols[:n_blocks]
    for bi, (a, b) in enumerate(cols):
        picked = []
        for ri, (yt, yb) in enumerate(ybands[:len(labels)]):
            cell = (int(a), yt, int(b - a), yb - yt)
            d = cell_density(ink, cell, inset=0.18)
            checked = d >= thresh
            if checked:
                picked.append(labels[ri])
            boxes.append((cell, 21 + bi, labels[ri], checked))
        answers[21 + bi] = (picked, None)
    return answers, boxes


def read_form(warped):
    """Baca seluruh LJK. Mengembalikan dict bagian -> jawaban + kotak."""
    from .sections import detect_section_bands

    content, ink = content_and_ink(warped)
    H, W = ink.shape[:2]

    sec = detect_section_bands(content)
    if sec is None:
        # Fallback: fraksi kasar bila deteksi otomatis gagal.
        sec = {
            "pg": (int(H * 0.283), int(H * 0.425)),
            "kompleks": (int(H * 0.455), int(H * 0.600)),
            "bs": (int(H * 0.585), int(H * 0.688)),
        }

    pg, pg_boxes = _read_single_choice(ink, sec["pg"], 5, 4, 22, 38, "ABCD")
    kmp, kmp_boxes = _read_multi(ink, sec["kompleks"], 4, 18, 32, "ABCD")
    bs, bs_boxes = _read_bs(ink, sec["bs"])

    return {
        "size": (W, H),
        "sections": sec,
        "pg": pg, "kompleks": kmp, "bs": bs,
        "boxes": pg_boxes + kmp_boxes + bs_boxes,
    }


def _read_bs(ink, band):
    """Baca Benar/Salah: tiap sub-butir (B/S) satu jawaban.

    Blok (25-28) dipisah celah besar pada garis vertikal. Tiap blok punya
    pasangan kotak (B,S) di sisi kanan; kolom nomor ada di kiri.
    """
    from .lines import vertical_positions
    from .read import band_extent

    ybands = row_bands(ink, option_columns(ink, band, lo=40, hi=60),
                       band, coverage=0.5, h_lo=26, h_hi=75)
    vs = vertical_positions(ink, band=band, minlen=12)
    # Kelompokkan garis menjadi blok (dipisah celah > 55px).
    blocks = []
    start = vs[0] if vs else 0
    for i in range(1, len(vs)):
        if vs[i] - vs[i - 1] > 55:
            blocks.append((start, vs[i - 1]))
            start = vs[i]
    if vs:
        blocks.append((start, vs[-1]))
    blocks = [b for b in blocks if b[1] - b[0] > 130]

    answers, boxes = {}, []
    q = 25
    for (bx0, bx1) in blocks:
        cols = option_columns(ink, band, lo=42, hi=55, x_lo=bx0 - 2, x_hi=bx1 + 3)
        cols = [c for c in cols if (c[1] - c[0]) >= 42][-2:]  # B, S
        if len(cols) < 2:
            q += 1
            continue
        cb, cs = cols[0], cols[1]
        sub = {}
        for ri, (yt, yb) in enumerate(ybands):
            cells = [(int(cb[0]), yt, int(cb[1] - cb[0]), yb - yt),
                     (int(cs[0]), yt, int(cs[1] - cs[0]), yb - yt)]
            dens = [cell_density(ink, c, inset=0.12) for c in cells]
            top, gap = _pick(dens, 0.06)
            sub[ri + 1] = ("BS"[top] if top is not None else None)
            for i, c in enumerate(cells):
                boxes.append((c, q, "BS"[i], i == top))
        answers[q] = sub
        q += 1
    return answers, boxes
