"""Penilaian LJK sesuai rubrik, dengan dukungan MODE koreksi (pilih bagian).

Rubrik (panduan kunci):
  Pilihan Ganda (1-20)        : benar = 2, salah/kosong = 0          (maks 40)
  PG Kompleks MCMA (21-24)    : semua benar = 5, sebagian besar = 3,
                                kurang tepat = 1, salah/kosong = 0   (maks 20)
  Studi Kasus B/S (25-28)     : tiap soal 4 sub; 4 benar = 5, 3 = 3,
                                2 = 2, 0-1 = 0                       (maks 20)
  Uraian/Esai (29-30)         : dinilai manual, tiap soal maks 10    (maks 20)

Mode koreksi memilih bagian mana yang dinilai. Skor dihitung dari bagian
terpilih saja (maks = jumlah skor maksimal bagian terpilih).
"""

from __future__ import annotations

PG_MAX, KMP_MAX, BS_MAX, URAIAN_MAX = 40, 20, 20, 20
PG_COUNT, KMP_Q, BS_Q, BS_SUB = 20, (21, 22, 23, 24), (25, 26, 27, 28), 4

SECTION_MAX = {"pg": PG_MAX, "kompleks": KMP_MAX, "bs": BS_MAX, "uraian": URAIAN_MAX}
SEMUA_BAGIAN = ["pg", "kompleks", "bs", "uraian"]

# Preset mode koreksi -> daftar bagian.
MODE_KOREKSI = {
    "full":            ["pg", "kompleks", "bs", "uraian"],
    "objektif":        ["pg", "kompleks", "bs"],
    "pilihan_ganda":   ["pg", "kompleks"],
    "pg_saja":         ["pg"],
    "kompleks_saja":   ["kompleks"],
    "benar_salah":     ["bs"],
    "esai":            ["uraian"],
    "uraian_saja":     ["uraian"],
}


def resolve_bagian(mode=None):
    """Terjemahkan mode (string preset / daftar bagian) menjadi daftar bagian."""
    if mode is None:
        return list(SEMUA_BAGIAN)
    if isinstance(mode, (list, tuple, set)):
        bagian = [b for b in mode if b in SECTION_MAX]
        return bagian or list(SEMUA_BAGIAN)
    key = str(mode).strip().lower()
    return list(MODE_KOREKSI.get(key, SEMUA_BAGIAN))


def _get(d, q):
    if not isinstance(d, dict):
        return None
    return d.get(q, d.get(str(q)))


def _norm_answers(answers):
    pg = {int(k): (v[0] if isinstance(v, (tuple, list)) else v)
          for k, v in (answers.get("pg") or {}).items()}
    kmp = {int(k): (v[0] if (isinstance(v, (tuple, list)) and v and isinstance(v[0], list)) else v)
           for k, v in (answers.get("kompleks") or {}).items()}
    bs = {int(q): {int(s): val for s, val in subs.items()}
          for q, subs in (answers.get("bs") or {}).items()}
    return {"pg": pg, "kompleks": kmp, "bs": bs}


def _score_kmp(student, key):
    s = set(student or [])
    k = set(key or [])
    if not k:
        return 0
    if s == k:
        return 5
    hit = len(s & k)
    if hit == len(k) and not (s - k):
        return 5
    if hit >= len(k) - 1 or (hit / len(k)) >= 0.5:
        return 3
    if hit >= 1:
        return 1
    return 0


def _score_bs(subs, key_subs):
    # Kunci melewati JSON (storage) sehingga sub-key jadi string ("1","2"),
    # sementara jawaban siswa dinormalisasi ke int — samakan keduanya ke int.
    subs = {int(s): v for s, v in (subs or {}).items()}
    key_subs = {int(s): k for s, k in (key_subs or {}).items()}
    correct = 0
    for s, k in key_subs.items():
        if subs.get(s) is not None and subs.get(s) == k:
            correct += 1
    return {4: 5, 3: 3, 2: 2}.get(correct, 0), correct


def grade(answers, key, uraian_scores=None, bagian=None):
    """Nilai jawaban siswa terhadap kunci untuk bagian terpilih (mode koreksi).

    bagian: daftar bagian ['pg','kompleks','bs','uraian'] atau None (semua).
    """
    uraian_scores = uraian_scores or {}
    bagian = set(resolve_bagian(bagian))
    answers = _norm_answers(answers)
    details = {"pg": {}, "kompleks": {}, "bs": {}, "uraian": {}}
    points = {"pg": 0, "kompleks": 0, "bs": 0, "uraian": 0}

    if "pg" in bagian:
        for q in range(1, PG_COUNT + 1):
            k = _get(key.get("pg", {}), q)
            st = _get(answers["pg"], q)
            if k is None:
                continue
            ok = (st is not None and st == k)
            details["pg"][q] = {"student": st, "key": k, "correct": ok}
            if ok:
                points["pg"] += 2

    if "kompleks" in bagian:
        for q in KMP_Q:
            k = _get(key.get("kompleks", {}), q)
            st = _get(answers["kompleks"], q)
            if k is None:
                continue
            sc = _score_kmp(st, k)
            details["kompleks"][q] = {"student": list(st or []), "key": list(k), "score": sc}
            points["kompleks"] += sc

    if "bs" in bagian:
        for q in BS_Q:
            ksubs = _get(key.get("bs", {}), q)
            if not ksubs:
                continue
            subs = _get(answers["bs"], q) or {}
            sc, correct = _score_bs(subs, ksubs)
            details["bs"][q] = {"student": subs, "key": ksubs, "score": sc, "correct_subs": correct}
            points["bs"] += sc

    if "uraian" in bagian:
        for q, sc in uraian_scores.items():
            details["uraian"][q] = {"score": sc}
            points["uraian"] += min(max(sc, 0), 10)

    max_per = {s: SECTION_MAX[s] for s in SEMUA_BAGIAN}
    max_total = sum(SECTION_MAX[s] for s in bagian)
    skor_total = sum(points[s] for s in bagian)

    return {
        "details": details,
        "points": points | {"auto": sum(points[s] for s in bagian if s != "uraian")},
        "max": max_per | {"total": max_total},
        "bagian": sorted(bagian),
        "score": skor_total,
    }
