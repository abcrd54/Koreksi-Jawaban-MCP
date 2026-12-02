"""Normalisasi cahaya & isolasi tinta (jejak pensil/pulpen) dari kertas.

Foto HP punya pencahayaan tidak rata (bayangan, silau). Adaptive threshold
mengatasi itu dengan membandingkan tiap piksel terhadap lingkungan lokalnya,
sehingga tinta tetap terpisah walau sebagian kertas gelap.
"""

from __future__ import annotations

import cv2
import numpy as np


def to_gray(bgr: np.ndarray) -> np.ndarray:
    if bgr.ndim == 2:
        return bgr
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)


def ink_mask(bgr: np.ndarray, block_size: int = 41, c: float = 12) -> np.ndarray:
    """Kembalikan masker biner: 255 = tinta (goresan & cetakan gelap), 0 = kertas.

    block_size harus ganjil. Semakin besar, semakin toleran terhadap bayangan.
    """
    gray = to_gray(bgr)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    # THRESH_BINARY_INV: tinta jadi putih (255).
    mask = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        block_size,
        c,
    )
    return mask


def normalize_illumination(bgr: np.ndarray) -> np.ndarray:
    """Perataan cahaya global (divide-by-background) untuk visualisasi/pra-baca."""
    gray = to_gray(bgr).astype(np.float32)
    bg = cv2.GaussianBlur(gray, (0, 0), sigmaX=40)
    bg = np.maximum(bg, 1.0)
    norm = np.clip(gray / bg * 200.0, 0, 255).astype(np.uint8)
    return norm


def grid_lines_only(ink: np.ndarray, ksize: int = 3) -> np.ndarray:
    """Pisahkan garis grid cetak (tipis) dari tanda tulisan tangan (tebal).

    Tanda silang/centang digambar tebal, sedangkan garis kotak cetak tipis.
    Dengan membuka (morfologi) lalu mengurangi, struktur tebal (tanda) dibuang
    dan hanya garis tipis (grid) yang tersisa -- membuat deteksi kotak tahan
    terhadap tanda berat.
    """
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (ksize, ksize))
    thick = cv2.morphologyEx(ink, cv2.MORPH_OPEN, k)  # struktur tebal (tanda)
    return cv2.subtract(ink, thick)  # sisa = garis tipis (grid)
