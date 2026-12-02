"""Mesin OMR (Optical Mark Recognition) untuk Lembar Jawaban (LJK).

Pipeline:
    foto HP -> deteksi sudut kertas -> koreksi perspektif -> normalisasi cahaya
            -> deteksi tanda per kotak -> klasifikasi jawaban -> skor
"""

from .geometry import find_document, order_corners, rectify

__all__ = [
    "find_document",
    "order_corners",
    "rectify",
]
