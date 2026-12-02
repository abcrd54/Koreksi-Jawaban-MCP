"""Simulasi alur MUSE AI: mulai -> terima LJK -> nilai -> ekspor Excel.

Bila contoh-jawaban.jpeg tidak ada, dibuat otomatis dari generator LJK dummy
(scripts/buat_ljk_dummy.py) — jadi bisa jalan out-of-the-box dari clone bersih.
"""

import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import base64
from buat_ljk_dummy import buat_ljk_dummy
from server.mcp_server import mulai_koreksi, terima_ljk, nilai, ekspor_excel
from server import storage

KEY = {
    "pg": {1:'C',2:'C',3:'B',4:'A',5:'C',6:'A',7:'B',8:'C',9:'C',10:'D',
           11:'B',12:'A',13:'A',14:'B',15:'B',16:'B',17:'B',18:'D',19:'B',20:'B'},
    "kompleks": {21:['A','B'], 22:['C','D'], 23:['A','C','D'], 24:['A','B','D']},
    "bs": {25:{1:'B',2:'S',3:'B',4:'S'}, 26:{1:'B',2:'B',3:'B',4:'S'},
           27:{1:'S',2:'B',3:'B',4:'B'}, 28:{1:'S',2:'B',3:'B',4:'B'}},
}

storage.init()

# Langkah 2: mulai sesi.
r = mulai_koreksi("PA Islam & BP", "2026/2027", "Ganjil", KEY)
sid = r["session_id"]
print("1. mulai_koreksi ->", r["pesan"])

# Langkah 4a: terima LJK (buat dummy sintetis bila belum ada).
CONTOH = os.path.join(ROOT, "contoh-jawaban.jpeg")
if not os.path.exists(CONTOH):
    print("contoh-jawaban.jpeg tidak ada — membuat LJK dummy sintetis ...")
    buat_ljk_dummy(CONTOH)
with open(CONTOH, "rb") as f:
    b64 = base64.b64encode(f.read()).decode()
r = terima_ljk(sid, "Nadzifa Adiba Bagis", b64)
sub = r["submission_id"]
print("2. terima_ljk -> id", sub, "| hint OMR PG:", r["hint_omr"]["pg"])

# Langkah 4d: nilai (hasil bacaan AI).
AI_READ = {
    "pg": KEY["pg"],
    "kompleks": KEY["kompleks"],
    "bs": {25:{1:'B',2:'S',3:'B',4:'S'}, 26:{1:'B',2:'S',3:'B',4:'S'},
           27:{1:'B',2:'B',3:'B',4:'S'}, 28:{1:'S',2:'S',3:'S',4:'S'}},
}
r = nilai(sub, AI_READ, {29: 8, 30: 8})
print("3. nilai -> TOTAL", r["nilai"], "| poin", r["poin"])

# Langkah 6: ekspor Excel (saat user bilang 'sudah').
r = ekspor_excel(sid)
print("4. ekspor_excel ->", r["filename"], "|", r["jumlah_siswa"], "siswa")
print("   path:", r["path"])
print("   ukuran xlsx:", len(base64.b64decode(r["excel_base64"])), "bytes")
