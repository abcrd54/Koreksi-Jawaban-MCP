"""Deteksi dokumen (kertas LJK) dan koreksi perspektif.

Foto HP sering miring, terlipat, atau terpotong. Modul ini mencari empat sudut
kertas lalu meregangkannya (warp) ke bingkai tegak berukuran kanonik sehingga
posisi setiap kotak jawaban menjadi konsisten dan mudah dibaca.
"""

from __future__ import annotations

import cv2
import numpy as np


# Urutan sudut: top-left, top-right, bottom-right, bottom-left.
def order_corners(pts: np.ndarray) -> np.ndarray:
    """Urutkan 4 titik menjadi tl, tr, br, bl."""
    pts = np.asarray(pts, dtype=np.float32).reshape(4, 2)
    s = pts.sum(axis=1)          # x + y
    d = np.diff(pts, axis=1).ravel()  # y - x
    tl = pts[np.argmin(s)]
    br = pts[np.argmax(s)]
    tr = pts[np.argmin(d)]
    bl = pts[np.argmax(d)]
    return np.array([tl, tr, br, bl], dtype=np.float32)


def _quad_from_contour(c: np.ndarray, scale: float) -> np.ndarray | None:
    """Kembalikan 4 sudut konkaf dari kontur, atau None bila tidak cocok."""
    peri = cv2.arcLength(c, True)
    if peri == 0:
        return None
    approx = cv2.approxPolyDP(c, 0.02 * peri, True)
    if len(approx) == 4 and cv2.isContourConvex(approx):
        return approx.reshape(4, 2).astype(np.float32) / scale
    # Fallback: persegi panjang minimum (untuk kertas yang agak terlipat).
    rect = cv2.minAreaRect(c)
    box = cv2.boxPoints(rect).astype(np.float32)
    return box / scale


def find_document(bgr: np.ndarray) -> np.ndarray:
    """Deteksi empat sudut kertas pada citra BGR.

    Mengembalikan array 4x2 (float32) dengan urutan tl, tr, br, bl dalam
    koordinat piksel citra masukan. Bila deteksi gagal, mengembalikan sudut
    seluruh bingkai citra (fallback aman).
    """
    h, w = bgr.shape[:2]

    # Perkecil untuk kecepatan & stabilitas.
    scale = 900.0 / max(h, w)
    if scale < 1.0:
        small = cv2.resize(bgr, (int(w * scale), int(h * scale)))
    else:
        small = bgr.copy()
        scale = 1.0

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)

    # --- Strategi 1: tepi (Canny) -> kontur terbesar berbentuk 4 sisi. ---
    edged = cv2.Canny(gray, 60, 180)
    edged = cv2.dilate(edged, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3)), iterations=1)

    best: np.ndarray | None = None
    best_area = 0.0
    total = float(small.shape[0] * small.shape[1])

    for method in (cv2.RETR_EXTERNAL, cv2.RETR_LIST):
        cnts, _ = cv2.findContours(edged, method, cv2.CHAIN_APPROX_SIMPLE)
        cnts = sorted(cnts, key=cv2.contourArea, reverse=True)[:12]
        for c in cnts:
            area = cv2.contourArea(c)
            if area < 0.25 * total:
                continue
            quad = _quad_from_contour(c, scale)
            if quad is None:
                continue
            if area > best_area:
                best_area = area
                best = quad
        if best is not None:
            break

    # --- Strategi 2: masker wilayah terang (kertas putih) bila strategi 1 gagal. ---
    if best is None:
        _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        th = cv2.morphologyEx(
            th, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (21, 21))
        )
        th = cv2.morphologyEx(
            th, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
        )
        cnts, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cnts = sorted(cnts, key=cv2.contourArea, reverse=True)[:5]
        for c in cnts:
            area = cv2.contourArea(c)
            if area < 0.25 * total:
                continue
            quad = _quad_from_contour(c, scale)
            if quad is not None:
                best = quad
                break

    if best is None:
        best = np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype=np.float32)

    return order_corners(best)


def rectify(
    bgr: np.ndarray,
    corners: np.ndarray | None = None,
    out_size: tuple[int, int] = (1240, 1754),
) -> tuple[np.ndarray, np.ndarray]:
    """Regangkan citra berdasarkan 4 sudut menjadi tegak (top-down).

    out_size mengikuti rasio A4 (lebar x tinggi). Mengembalikan
    (citra_kanonik, sudut_yang_dipakai).
    """
    if corners is None:
        corners = find_document(bgr)
    corners = order_corners(corners)

    out_w, out_h = out_size
    dst = np.array(
        [[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]],
        dtype=np.float32,
    )
    M = cv2.getPerspectiveTransform(corners, dst)
    warped = cv2.warpPerspective(bgr, M, (out_w, out_h), flags=cv2.INTER_LINEAR)
    return warped, corners
