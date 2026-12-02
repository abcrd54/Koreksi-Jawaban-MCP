"""MCP server — Koreksi LJK untuk MUSE AI.

ALUR PERCAKAPAN (dipicu user menulis "koreksi jawaban"):
  1. MUSE AI **MENANYAKAN SATU PER SATU** kepada user (jangan berasumsi/mengisi
     sendiri — tunggu jawaban user untuk tiap butir):
       - Mata pelajaran (mapel)?
       - Tahun pelajaran? (mis. 2026/2027)
       - Semester? (Ganjil / Genap)
       - Ujian? (Tengah / Akhir)
       - Mode koreksi? (full / pilihan_ganda / pg_saja / benar_salah / esai / dll)
       - Kunci jawaban? (sesuai bagian yang dikoreksi)
  2. Setelah SEMUA diisi user -> `mulai_koreksi(mapel, tahun, semester, kunci, mode, ujian)`.
  3. MUSE AI **MENANYAKAN** LJK siswa + nama siswa.
  4. Tiap LJK -> `terima_ljk(...)` -> `ambil_gambar_ljk(sub_id)` (baca dengan visi)
     -> nilai bagian sesuai mode -> `nilai(sub_id, jawaban, skor_uraian)`.
  5. MUSE AI **MENANYAKAN** "Ada siswa lain?" sebelum lanjut atau berhenti.
  6. Saat user bilang "sudah" / meminta file -> `ekspor_excel(session_id)`
     lalu kirim berkas .xlsx ke user.

JANGAN pernah menebak nilai mapel/tahun/semester/kunci/mode/ujian — selalu
tanyakan. CARA BERTANYA: semester dan ujian nilainya PASTI, jadi tanyakan
sebagai pilihan tap (Semester: Ganjil / Genap; Ujian: Tengah / Akhir), bukan
teks bebas. Mapel, tahun pelajaran, dan kunci jawaban ditanyakan sebagai
teks bebas. JANGAN pakai template teks copy-isi untuk jawaban yang
nilainya pasti.
Data disimpan di DB sementara (SQLite) selama sesi berlangsung. Setelah ekspor
Excel berhasil, gambar LJK + data sesi otomatis dihapus dari server (retensi);
hanya file .xlsx hasil ekspor yang dipertahankan.
"""

from __future__ import annotations

import base64
import os
import re
import sys
import time

# Bootstrap: saat dijalankan sebagai `python3 server/mcp_server.py`,
# sys.path[0] adalah folder server/ sehingga paket `omr`/`server`
# (repo root) tidak ketemu. Sisipkan repo root ke sys.path dulu.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from mcp.server.fastmcp import FastMCP, Image

from omr.geometry import find_document, rectify
from omr.engine import read_form
from omr.grade import grade, resolve_bagian, MODE_KOREKSI
from server import storage
from server.excel import export_exam_excel

mcp = FastMCP("koreksi-ljk")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(ROOT, "data", "uploads")
EXPORT_DIR = os.path.join(ROOT, "data", "export")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(EXPORT_DIR, exist_ok=True)

storage.init()

RUBRIK = {
    "pg": "Pilihan Ganda (1-20): benar=2, salah/kosong=0 (maks 40).",
    "kompleks": "PG Kompleks (21-24): semua benar=5, sebagian besar=3, kurang tepat=1, salah=0 (maks 20).",
    "bs": "Studi Kasus B/S (25-28), tiap soal 4 sub: 4 benar=5, 3=3, 2=2, 0-1=0 (maks 20).",
    "uraian": "Uraian/Esai (29-30): per soal skor 0-10 (10=lengkap&tepat, 8=cukup, 6=sebagian, 3=kurang, 0=kosong) (maks 20).",
}


def _decode_img(b64: str) -> np.ndarray:
    raw = base64.b64decode(b64.split(",")[-1])
    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Gambar tidak dapat dibaca.")
    return img


def _auto_read(warped) -> dict:
    r = read_form(warped)
    return {
        "pg": {q: v[0] for q, v in r["pg"].items()},
        "kompleks": {q: v[0] for q, v in r["kompleks"].items()},
        "bs": {q: dict(s) for q, s in r["bs"].items()},
    }


# ============================================================ 1. MULAI
@mcp.tool()
def mulai_koreksi(mapel: str, tahun_pelajaran: str, semester: str,
                  kunci_jawaban: dict, mode: str = "full",
                  ujian: str | None = None) -> dict:
    """LANGKAH 2 alur. Simpan data sesi koreksi (mapel, tahun, semester, kunci, mode, ujian).

    PENTING: MUSE AI harus MENANYAKAN semua isian ini kepada user terlebih dahulu
    (mapel, tahun pelajaran, semester, ujian, mode, kunci jawaban) dan menunggu
    jawaban — JANGAN mengisi sendiri atau berasumsi. Panggil tool ini hanya
    setelah user mengisi semuanya.

    CARA BERTANYA: semester dan ujian nilainya PASTI — tanyakan sebagai pilihan
    tap (Semester: Ganjil / Genap; Ujian: Tengah / Akhir), bukan teks bebas.
    Mapel, tahun pelajaran, dan kunci jawaban ditanyakan sebagai teks bebas.
    JANGAN pakai template teks copy-isi untuk jawaban yang nilainya pasti.

    ujian (opsional): hanya "tengah" (UTS) atau "akhir" (UAS) — nilai lain
    ditolak. Bila tidak diisi, sesi tetap jalan tanpa info ujian (pemanggilan
    lama tetap berfungsi) dan nama file ekspor tidak mencantumkan ujian.

    mode menentukan bagian mana yang dikoreksi:
      "full"          -> semua (PG, Kompleks, B/S, Uraian)
      "pilihan_ganda" -> PG + PG Kompleks saja
      "pg_saja"       -> Pilihan Ganda (1-20) saja
      "kompleks_saja" -> PG Kompleks (21-24) saja
      "benar_salah"   -> Studi Kasus B/S (25-28) saja
      "esai" / "uraian_saja" -> Uraian/Esai (29-30) saja
      "objektif"      -> PG + Kompleks + B/S (tanpa uraian)
    Bisa juga daftar bagian mis. ["pg","uraian"].

    kunci_jawaban = {
      "pg": {1:"A", ..., 20:"D"},
      "kompleks": {21:["A","B"], ..., 24:["A","B","D"]},
      "bs": {25:{1:"B",2:"S",3:"B",4:"S"}, ..., 28:{...}}
    }
    """
    ujian_bersih = None
    if ujian is not None:
        ujian_bersih = str(ujian).strip().lower()
        if ujian_bersih not in ("tengah", "akhir"):
            raise ValueError("Ujian tidak valid: harus 'tengah' atau 'akhir'.")
    bagian = resolve_bagian(mode)
    sid = storage.create_exam(f"Koreksi {mapel}", mapel, kunci_jawaban,
                              tahun_pelajaran, semester, bagian,
                              ujian=ujian_bersih)
    info_ujian = f" Ujian {ujian_bersih.capitalize()}." if ujian_bersih else ""
    return {"session_id": sid, "mapel": mapel, "tahun_pelajaran": tahun_pelajaran,
            "semester": semester, "ujian": ujian_bersih, "mode": mode,
            "bagian_dikoreksi": bagian,
            "pesan": f"Sesi koreksi '{mapel}' ({semester} {tahun_pelajaran}) dimulai "
                     f"mode '{mode}' [{', '.join(bagian)}].{info_ujian} Silakan kirim LJK siswa."}


# ============================================================ 2. TERIMA LJK
@mcp.tool()
def terima_ljk(session_id: int, nama_siswa: str, gambar_base64: str) -> dict:
    """LANGKAH 4 alur. Terima satu lembar jawaban siswa (gambar base64).

    Sistem mengoreksi perspektif & memberi 'hint' hasil OMR (sekadar bantuan).
    MUSE AI sebaiknya TETAP membaca gambar via `ambil_gambar_ljk` lalu membetulkan.
    """
    if not storage.get_exam(session_id):
        raise ValueError("Sesi tidak ditemukan. Panggil mulai_koreksi dulu.")
    img = _decode_img(gambar_base64)
    warped, _ = rectify(img, find_document(img))
    hint = _auto_read(warped)
    fname = f"ljk_{session_id}_{int(time.time() * 1000)}.png"
    path = os.path.join(UPLOAD_DIR, fname)
    cv2.imwrite(path, warped)
    sub_id = storage.create_submission(session_id, nama_siswa, hint, 0, 0, 0, path, None)
    return {"submission_id": sub_id, "nama_siswa": nama_siswa,
            "hint_omr": hint, "pesan": "LJK diterima. Silakan baca gambarnya lalu nilai."}


# ============================================================ 3. BACA GAMBAR
@mcp.tool()
def ambil_gambar_ljk(submission_id: int) -> Image:
    """LANGKAH 4 alur. Ambil gambar LJK (koreksi perspektif) untuk DIBACA visi AI.

    Baca tanda silang (X) pada PG (1-20), centang pada KMP (21-24), dan X pada
    B/S (25-28). Lalu nilai uraian (29-30) dari isi jawaban tulisan tangan.
    """
    s = storage.get_submission(submission_id)
    if not s or not s.get("image_path") or not os.path.exists(s["image_path"]):
        raise ValueError("Gambar LJK tidak ditemukan.")
    with open(s["image_path"], "rb") as f:
        return Image(data=f.read(), format="png")


# ============================================================ 4. NILAI
@mcp.tool()
def nilai(submission_id: int, jawaban: dict, skor_uraian: dict | None = None) -> dict:
    """LANGKAH 4 alur. Simpan hasil baca AI + skor uraian, hitung nilai rubrik.

    jawaban = {"pg":{no:huruf}, "kompleks":{no:[huruf]}, "bs":{no:{sub:"B"}}}
    skor_uraian = {29: 0..10, 30: 0..10}
    """
    s = storage.get_submission(submission_id)
    if not s:
        raise ValueError("LJK tidak ditemukan.")
    exam = storage.get_exam(s["exam_id"])
    full = dict(jawaban or {})
    if skor_uraian:
        full["uraian"] = skor_uraian
    g = grade(full, exam["answer_key"], skor_uraian or {}, bagian=exam.get("bagian"))
    storage.update_submission(submission_id, full, g["score"], 0, 0)
    return {"submission_id": submission_id, "nama_siswa": s.get("student_name"),
            "bagian_dikoreksi": g["bagian"], "nilai": g["score"],
            "poin": g["points"], "maks": g["max"], "detail": g["details"]}


# ============================================================ 5. EKSPOR
def _hapus_gambar_sesi(session_id: int) -> list:
    """Hapus file gambar LJK milik satu sesi dari UPLOAD_DIR.

    Dipanggil setelah ekspor Excel berhasil (langkah terakhir alur) — skor
    sudah tersimpan di DB + Excel, jadi gambar sudah tidak dibutuhkan lagi.
    Hanya menghapus file yang jalurnya benar-benar berada di dalam
    UPLOAD_DIR (validasi realpath, jadi path dari input user/DB tidak bisa
    mengarah ke luar); file yang sudah tidak ada dilewati; kegagalan hapus
    satu file tidak menggagalkan ekspor. Mengembalikan daftar nama file
    yang berhasil dihapus. Baris DB dan file .xlsx TIDAK dihapus.
    """
    dihapus = []
    base = os.path.realpath(UPLOAD_DIR)
    for s in storage.list_submissions(session_id):
        for key in ("image_path", "overlay_path"):
            p = s.get(key)
            if not p:
                continue
            rp = os.path.realpath(p)
            if os.path.commonpath([rp, base]) != base:
                continue
            if not os.path.isfile(rp):
                continue
            try:
                os.remove(rp)
                dihapus.append(os.path.basename(rp))
            except OSError:
                continue
    return dihapus


def _aman_nama_file(nama: str, fallback: str = "mapel") -> str:
    """Sanitasi teks agar aman dipakai sebagai bagian nama file.

    Hanya huruf, angka, spasi, '-' dan '_' yang dipertahankan; karakter lain
    (termasuk '/' dan '.' — pemisah path) dibuang, spasi menjadi '_', lalu
    '_' berurutan digabung. Hasil kosong -> fallback. Mencegah path traversal
    via `subject` (mis. "../../../tmp/x" -> "tmpx").
    """
    s = re.sub(r"[^0-9A-Za-z _-]+", "", nama or "")
    s = s.strip().strip(".").replace(" ", "_")
    s = re.sub(r"_+", "_", s).strip("_")
    return s or fallback


@mcp.tool()
def ekspor_excel(session_id: int) -> dict:
    """LANGKAH 6 alur. Ekspor semua hasil koreksi ke Excel (.xlsx).

    PANGGIL INI hanya saat user bilang "sudah" / "selesai" / meminta file nilai.
    Mengembalikan berkas Excel untuk dikirim ke user.

    Setelah ekspor berhasil, gambar LJK sesi ini otomatis dihapus dari
    server (auto-hapus) DAN data sesi dihapus dari DB (retensi) — skor tetap
    tersimpan di file Excel. Ekspor ulang sesi yang sama akan gagal dengan
    "Sesi tidak ditemukan" (bukan crash).
    """
    exam = storage.get_exam(session_id)
    if not exam:
        raise ValueError("Sesi tidak ditemukan.")
    subs = storage.list_submissions(session_id)
    data = export_exam_excel(exam, subs)
    nama_mapel = _aman_nama_file(exam.get("subject") or "")
    ujian = exam.get("ujian")
    if ujian:
        # Nilai ujian sudah tervalidasi enum ("tengah"/"akhir") saat sesi
        # dibuat; tetap lewat sanitasi nama file yang sama seperti subject.
        fname = f"nilai_{nama_mapel}_{_aman_nama_file(ujian)}_{session_id}.xlsx"
    else:
        fname = f"nilai_{nama_mapel}_{session_id}.xlsx"
    path = os.path.join(EXPORT_DIR, fname)
    # Pertahanan lapis kedua: pastikan hasil akhir tetap di dalam EXPORT_DIR.
    if os.path.commonpath([os.path.realpath(path),
                           os.path.realpath(EXPORT_DIR)]) != os.path.realpath(EXPORT_DIR):
        raise ValueError("Nama file ekspor tidak valid.")
    with open(path, "wb") as f:
        f.write(data)
    gambar_dihapus = _hapus_gambar_sesi(session_id)
    n_siswa_dihapus, _ = storage.delete_exam(session_id)
    return {"filename": fname, "path": path, "jumlah_siswa": len(subs),
            "ujian": ujian,
            "gambar_ljk_dihapus": gambar_dihapus,
            "data_sesi_dihapus": {"siswa": n_siswa_dihapus, "sesi": session_id},
            "excel_base64": base64.b64encode(data).decode("ascii")}


# ============================================================ utilitas
@mcp.tool()
def daftar_siswa(session_id: int) -> list:
    """Lihat daftar siswa + nilai pada sesi (untuk review sebelum ekspor)."""
    return [{"id": s["id"], "nama": s.get("student_name"), "nilai": s.get("score")}
            for s in storage.list_submissions(session_id)]


@mcp.tool()
def rubrik_penilaian() -> dict:
    """Aturan skor penilaian (dipakai untuk menilai uraian & memeriksa hasil)."""
    return RUBRIK


if __name__ == "__main__":
    mcp.run()
