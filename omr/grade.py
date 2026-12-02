"""Penilaian LJK sesuai rubrik Penilaian Sumatif (bukan sekadar % benar).

Rubrik (panduan kunci):
  1. Pilihan Ganda (1-20)        : benar = 2, salah/kosong = 0          (maks 40)
  2. PG Kompleks MCMA (21-24)    : semua benar = 5, sebagian besar = 3,
                                   kurang tepat = 1, salah/kosong = 0   (maks 20)
  3. Studi Kasus B/S (25-28)     : tiap soal 4 sub; 4 benar = 5, 3 = 3,
                                   2 = 2, 0-1 = 0                       (maks 20)
  4. Uraian/Esai (29-30)         : dinilai manual, tiap soal maks 10    (maks 20)
Total maksimal = 100.
"""

from __future__ import annotations

PG_MAX, KMP_MAX, BS_MAX, URAIAN_MAX = 40, 20, 20, 20
PG_COUNT, KMP_Q, BS_Q, BS_SUB, URAIAN_Q = 20, (21, 22, 23, 24), (25, 26, 27, 28), 4, 2


def _score_kmp(student, key):
    """Skor PG Kompleks: 5 / 3 / 1 / 0."""
    s = set(student or [])
    k = set(key or [])
    if not k:
        return 0
    if s == k:
        return 5
    hit = len(s & k)
    if hit == len(k) and not (s - k):        # semua kunci benar, tak ada tambahan
        return 5
    if hit >= len(k) - 1 or (hit / len(k)) >= 0.5:
        return 3
    if hit >= 1:
        return 1
    return 0


def _score_bs(subs, key_subs):
    """Skor Studi Kasus per soal (4 sub): 5 / 3 / 2 / 0."""
    correct = 0
    for s, k in key_subs.items():
        if subs.get(s) is not None and subs.get(s) == k:
            correct += 1
    return {4: 5, 3: 3, 2: 2}.get(correct, 0), correct


def _get(d, q):
    """Ambil nilai dict dengan kunci int atau str."""
    if not isinstance(d, dict):
        return None
    return d.get(q, d.get(str(q)))


def _norm_answers(answers):
    """Normalisasi kunci ke int; nilai tuple (pick, gap) -> pick."""
    def numpick(v):
        return v[0] if isinstance(v, (tuple, list)) and len(v) == 2 and not isinstance(v[0], str) else (
            v if not isinstance(v, (tuple, list)) else (v[0] if v else None))
    pg = {int(k): (v[0] if isinstance(v, (tuple, list)) else v)
          for k, v in (answers.get("pg") or {}).items()}
    kmp = {int(k): (v[0] if (isinstance(v, (tuple, list)) and v and isinstance(v[0], list)) else v)
           for k, v in (answers.get("kompleks") or {}).items()}
    bs = {int(q): {int(s): val for s, val in subs.items()}
          for q, subs in (answers.get("bs") or {}).items()}
    return {"pg": pg, "kompleks": kmp, "bs": bs}


def grade(answers, key, uraian_scores=None):
    """Nilai jawaban siswa terhadap kunci dengan rubrik penilaian.

    answers     : {'pg':{no:huruf}, 'kompleks':{no:[huruf]}, 'bs':{no:{sub:'B'}}}
    key         : struktur sama (kunci int/str).
    uraian_scores: {no: skor 0..10} untuk butir uraian (dinilai manual).
    """
    uraian_scores = uraian_scores or {}
    answers = _norm_answers(answers)
    details = {"pg": {}, "kompleks": {}, "bs": {}, "uraian": {}}

    # 1. Pilihan ganda: 2 poin per benar.
    pg_points = 0
    for q in range(1, PG_COUNT + 1):
        k = _get(key.get("pg", {}), q)
        st = _get(answers["pg"], q)
        if k is None:
            continue
        ok = (st is not None and st == k)
        details["pg"][q] = {"student": st, "key": k, "correct": ok}
        if ok:
            pg_points += 2

    # 2. Kompleks: 5/3/1/0.
    kmp_points = 0
    for q in KMP_Q:
        k = _get(key.get("kompleks", {}), q)
        st = _get(answers["kompleks"], q)
        if k is None:
            continue
        sc = _score_kmp(st, k)
        details["kompleks"][q] = {"student": list(st or []), "key": list(k), "score": sc}
        kmp_points += sc

    # 3. Studi kasus B/S: 5/3/2/0 per soal.
    bs_points = 0
    for q in BS_Q:
        ksubs = _get(key.get("bs", {}), q)
        if not ksubs:
            continue
        subs = _get(answers["bs"], q) or {}
        sc, correct = _score_bs(subs, ksubs)
        details["bs"][q] = {"student": subs, "key": ksubs, "score": sc, "correct_subs": correct}
        bs_points += sc

    # 4. Uraian (manual).
    uraian_points = 0
    for q, sc in uraian_scores.items():
        details["uraian"][q] = {"score": sc}
        uraian_points += min(max(sc, 0), 10)

    auto_max = PG_MAX + KMP_MAX + BS_MAX          # 80 (tanpa uraian)
    auto = pg_points + kmp_points + bs_points
    total = auto + uraian_points                   # maks 100

    return {
        "details": details,
        "points": {
            "pg": pg_points, "kompleks": kmp_points, "bs": bs_points,
            "uraian": uraian_points, "auto": auto,
        },
        "max": {"pg": PG_MAX, "kompleks": KMP_MAX, "bs": BS_MAX,
                "uraian": URAIAN_MAX, "auto": auto_max, "total": 100},
        "score": total,
    }
