# Koreksi-Jawaban-MCP

**MCP server** untuk koreksi Lembar Jawaban (LJK) otomatis — dirancang agar
**MUSE AI** (AI bervisi) yang membaca jawaban siswa dan memberi nilai.

Sistem menyediakan **data + gambar hasil koreksi perspektif + kunci + rubrik +
perhitungan skor + ekspor Excel**; MUSE AI menggunakan visinya untuk membaca
tanda silang/centang dan menilai butir uraian/esai.

> Kenapa AI yang membaca? Membaca tanda tebal dari foto HP sulit untuk Computer
> Vision murni. Pada pengujian 1 lembar jawaban siswa: OMR-CV = 17/100,
> AI bervisi = 86/100. Karena itu dibaca oleh AI, bukan CV.

---

## Alur percakapan

Dipicu user menulis **"koreksi jawaban"**:

1. MUSE AI **menanyakan satu per satu** (jangan berasumsi): **mapel, tahun
   pelajaran, semester, ujian, mode koreksi,** dan **kunci jawaban**.
2. Setelah diisi → `mulai_koreksi(mapel, tahun_pelajaran, semester, kunci_jawaban, mode, ujian)`.
3. MUSE AI meminta **LJK siswa** (foto/gambar).
4. Tiap LJK → `terima_ljk(...)` → `ambil_gambar_ljk(sub_id)` (dibaca visi AI) →
   nilai uraian (29-30) → `nilai(sub_id, jawaban, skor_uraian)`.
5. Ulangi langkah 3-4 untuk siswa berikutnya.
6. Saat user bilang **"sudah"** / meminta file → `ekspor_excel(session_id)`
   lalu kirim berkas `.xlsx` ke user.

### Cara bertanya ke user

Pertanyaan yang jawabannya **nilainya pasti** ditanyakan sebagai **pilihan
tap**, bukan teks bebas dan bukan template teks copy-isi:

- Semester → **Ganjil / Genap**
- Ujian → **Tengah / Akhir** (UTS / UAS)

Mapel, tahun pelajaran, dan kunci jawaban ditanyakan sebagai teks bebas.

Data disimpan di **DB sementara (SQLite)** selama sesi berlangsung. Setelah
`ekspor_excel` berhasil, **gambar LJK + data sesi otomatis dihapus** dari
server (retensi) — hanya file `.xlsx` hasil ekspor yang dipertahankan.

---

## Tool MCP

| Tool | Fungsi |
|---|---|
| `mulai_koreksi(mapel, tahun, semester, kunci_jawaban, mode="full", ujian="tengah"\|"akhir")` | Mulai sesi, simpan kunci (ujian opsional; bila diisi, tercantum di Excel + nama file) |
| `terima_ljk(session_id, nama_siswa, gambar_base64)` | Terima LJK + hint OMR |
| `ambil_gambar_ljk(submission_id)` | Gambar LJK (koreksi perspektif) untuk dibaca AI |
| `nilai(submission_id, jawaban, skor_uraian)` | Simpan hasil baca + hitung nilai rubrik |
| `ekspor_excel(session_id)` | Ekspor semua hasil ke `.xlsx` (nama file memuat ujian bila diisi) |
| `daftar_siswa(session_id)` | Daftar siswa + nilai (review) |
| `rubrik_penilaian()` | Aturan skor |

### Format kunci & jawaban

```python
kunci_jawaban = {
  "pg":       {1:"A", 2:"B", ..., 20:"D"},              # pilihan ganda
  "kompleks": {21:["A","B"], ..., 24:["A","B","D"]},     # boleh >1
  "bs":       {25:{1:"B",2:"S",3:"B",4:"S"}, ..., 28:{...}},
}
jawaban      = { ...struktur sama... }   # hasil baca AI
skor_uraian  = {29: 8, 30: 6}            # esai 0-10 per butir
```

---

## Mode Koreksi

Mode dipilih saat `mulai_koreksi` — menentukan bagian mana yang dibaca & dinilai
(lebih cepat & fokus), serta skor maksimalnya.

| Mode | Bagian | Skor Maks |
|---|---|---|
| `full` | PG + Kompleks + B/S + Uraian | 100 |
| `objektif` | PG + Kompleks + B/S | 80 |
| `pilihan_ganda` | PG + PG Kompleks | 60 |
| `pg_saja` | Pilihan Ganda (1-20) | 40 |
| `kompleks_saja` | PG Kompleks (21-24) | 20 |
| `benar_salah` | Studi Kasus B/S (25-28) | 20 |
| `esai` / `uraian_saja` | Uraian/Esai (29-30) | 20 |

Bisa juga memakai daftar bagian, mis. `["pg", "uraian"]`.

---

## Rubrik Penilaian

| Komponen | Aturan | Maks |
|---|---|---|
| Pilihan Ganda (1-20) | benar = 2, salah/kosong = 0 | 40 |
| PG Kompleks (21-24) | semua benar = 5, sebagian besar = 3, kurang tepat = 1 | 20 |
| Studi Kasus B/S (25-28) | tiap soal 4 sub: 4 benar = 5, 3 = 3, 2 = 2, 0-1 = 0 | 20 |
| Uraian/Esai (29-30) | per soal 0-10 (10=lengkap&tepat, 8=cukup, 6=sebagian, 3=kurang) | 20 |
| **Total** | | **100** |

---

## Deploy ke VM MUSE AI

```bash
# 1. salin projek ke VM
# 2. install dependensi
pip install -r requirements.txt

# 3. jalankan MCP server (stdio)
python3 server/mcp_server.py
```

Daftarkan sebagai MCP server di MUSE AI (lihat `mcp-config.example.json`):

```json
{
  "mcpServers": {
    "koreksi-ljk": {
      "command": "python3",
      "args": ["/path/koreksi-jawaban/server/mcp_server.py"],
      "cwd": "/path/koreksi-jawaban",
      "env": { "KOREKSI_DB": "/path/koreksi-jawaban/data/koreksi.db" }
    }
  }
}
```

---

## Struktur proyek

```
omr/                mesin OMR (koreksi perspektif + deteksi tanda)
  geometry.py       deteksi sudut kertas + warp perspektif
  preprocess.py     normalisasi cahaya + isolasi tinta
  sections.py       deteksi bagian PG/KMP/BS otomatis
  reader.py         deteksi kolom/baris + sibling-outlier
  engine.py         pipeline baca seluruh LJK
  grade.py          penilaian sesuai rubrik
  grid.py           deteksi garis grid (horizontal/vertikal)
  lines.py          deteksi garis via Hough + pengelompokan posisi
  read.py           utilitas baca sel/kertas (paper_bounds, cell_density, ...)
server/
  mcp_server.py     MCP server untuk MUSE AI  ← inti
  storage.py        DB sementara (SQLite)
  excel.py          ekspor Excel (.xlsx)
scripts/
  test_flow.py      contoh simulasi alur (membuat LJK dummy otomatis bila belum ada)
  buat_ljk_dummy.py generator LJK dummy sintetis untuk tes
requirements.txt    dependensi
mcp-config.example.json  contoh konfigurasi MCP
```

## Dependensi

Python 3.10+ · `mcp opencv-python numpy pillow openpyxl`

## Menjalankan tes

```bash
pip install -r requirements.txt
python3 scripts/test_flow.py   # membuat contoh-jawaban.jpeg dummy otomatis bila belum ada
```
