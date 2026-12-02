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


def cell_density(ink, cell, inset=0.20):
    """Rasio kepekatan tinta pada inset sel (abaikan garis pinggir kotak)."""
    x, y, w, h = cell
    ix, iy = int(w * inset), int(h * inset)
    sub = ink[y + iy:y + h - iy, x + ix:x + w - ix]
    if sub.size == 0:
        return 0.0
    return float((sub > 0).mean())

