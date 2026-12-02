"""Generator LJK dummy sintetis (JELAS dummy, tanpa data siswa asli).

Membuat gambar lembar jawaban tiruan — kertas putih + kotak jawaban +
tanda X/centang acak — supaya `scripts/test_flow.py` bisa jalan
out-of-the-box tanpa file contoh yang disediakan manual.

File hasil generator adalah *.jpeg, jadi masuk .gitignore (tidak di-commit);
yang di-commit hanya generator ini.
"""

from __future__ import annotations

import math
import os
import random

from PIL import Image, ImageDraw, ImageFont

W, H = 1240, 1754
MARGIN = 70
INK = (30, 30, 30)


def _font(size: int):
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _kotak(d, x, y, s=30, tebal=2):
    d.rectangle([x, y, x + s, y + s], outline=INK, width=tebal)


def _silang(d, x, y, s=30, tebal=3):
    p = 5
    d.line([x + p, y + p, x + s - p, y + s - p], fill=INK, width=tebal)
    d.line([x + s - p, y + p, x + p, y + s - p], fill=INK, width=tebal)


def _centang(d, x, y, s=30, tebal=3):
    d.line([x + 4, y + s // 2, x + s // 3, y + s - 6], fill=INK, width=tebal)
    d.line([x + s // 3, y + s - 6, x + s - 4, y + 6], fill=INK, width=tebal)


def buat_ljk_dummy(path: str = "contoh-jawaban.jpeg", seed: int = 42) -> str:
    """Buat satu gambar LJK dummy dan simpan ke `path`. Mengembalikan path."""
    rng = random.Random(seed)
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    f_judul = _font(44)
    f_biasa = _font(30)
    f_kecil = _font(26)

    # ---- Kop ----
    d.text((MARGIN, 50), "LEMBAR JAWABAN  —  DUMMY", font=f_judul, fill=INK)
    d.text((MARGIN, 120), "(contoh sintetis untuk tes, bukan lembar siswa asli)",
           font=f_kecil, fill=(120, 120, 120))
    d.text((MARGIN, 175), "Nama  : Siswa Dummy", font=f_biasa, fill=INK)
    d.text((MARGIN, 215), "Mapel : PA Islam & BP", font=f_biasa, fill=INK)
    d.line([MARGIN, 260, W - MARGIN, 260], fill=INK, width=3)

    # ---- I. Pilihan Ganda: 5 blok x 4 baris x 4 opsi (A-D) ----
    y = 285
    d.text((MARGIN, y), "I.  PILIHAN GANDA  (1-20)", font=f_biasa, fill=INK)
    y += 55
    blok_w = (W - 2 * MARGIN) // 5
    for b in range(5):
        x0 = MARGIN + b * blok_w
        d.text((x0 + 8, y), "A   B   C   D", font=f_kecil, fill=INK)
        for r in range(4):
            ry = y + 35 + r * 48
            d.text((x0, ry + 2), f"{b * 4 + r + 1:>2}.", font=f_kecil, fill=INK)
            tandai = rng.randrange(4)
            for o in range(4):
                bx = x0 + 45 + o * 40
                _kotak(d, bx, ry)
                if o == tandai:
                    _silang(d, bx, ry)
    y += 35 + 4 * 48 + 30

    # ---- II. PG Kompleks: 4 blok x 4 kotak centang ----
    d.text((MARGIN, y), "II.  PG KOMPLEKS  (21-24)", font=f_biasa, fill=INK)
    y += 55
    for b in range(4):
        x0 = MARGIN + b * blok_w
        d.text((x0, y), f"{21 + b}.", font=f_kecil, fill=INK)
        for r in range(4):
            ry = y + 35 + r * 48
            _kotak(d, x0 + 45, ry)
            if rng.random() < 0.5:
                _centang(d, x0 + 45, ry)
            d.text((x0 + 85, ry + 2), "ABCD"[r], font=f_kecil, fill=INK)
    y += 35 + 4 * 48 + 30

    # ---- III. Benar/Salah: 4 blok x 4 sub x (B/S) ----
    d.text((MARGIN, y), "III.  BENAR / SALAH  (25-28)", font=f_biasa, fill=INK)
    y += 55
    d.text((MARGIN, y), "B    S", font=f_kecil, fill=INK)
    for b in range(4):
        x0 = MARGIN + b * blok_w
        d.text((x0, y), f"{25 + b}.", font=f_kecil, fill=INK)
        for r in range(4):
            ry = y + 35 + r * 48
            d.text((x0, ry + 2), f"{r + 1}.", font=f_kecil, fill=INK)
            tandai = rng.randrange(2)
            for o in range(2):
                bx = x0 + 45 + o * 40
                _kotak(d, bx, ry)
                if o == tandai:
                    _silang(d, bx, ry)
    y += 35 + 4 * 48 + 30

    # ---- Uraian: garis + coretan tulisan tangan tiruan ----
    d.text((MARGIN, y), "IV.  URAIAN  (29-30)", font=f_biasa, fill=INK)
    y += 55
    for baris in range(8):
        ry = y + baris * 46
        d.line([MARGIN, ry, W - MARGIN, ry], fill=(180, 180, 180), width=1)
        # Coretan mirip tulisan tangan (gelombang sinus acak).
        fase = rng.uniform(0, 6)
        pts = []
        for x in range(MARGIN + 10, MARGIN + 10 + rng.randrange(500, 950), 8):
            pts.append((x, ry - 14 + 6 * math.sin((x / 28.0) + fase)))
        d.line(pts, fill=(90, 90, 90), width=2)

    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    img.save(path, "JPEG", quality=92)
    return path


if __name__ == "__main__":
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else "contoh-jawaban.jpeg"
    print("LJK dummy dibuat:", buat_ljk_dummy(target))
