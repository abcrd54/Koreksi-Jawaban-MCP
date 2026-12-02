"""Penyimpanan data (SQLite) untuk ujian, kunci jawaban, dan hasil siswa."""

from __future__ import annotations

import json
import os
import sqlite3
import time

DB_PATH = os.environ.get("KOREKSI_DB", "data/koreksi.db")


def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS exams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                subject TEXT,
                tahun_pelajaran TEXT,
                semester TEXT,
                ujian TEXT,
                bagian TEXT,
                answer_key TEXT NOT NULL,
                created_at REAL
            );
            CREATE TABLE IF NOT EXISTS submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                exam_id INTEGER NOT NULL,
                student_name TEXT,
                answers TEXT NOT NULL,
                score REAL,
                correct INTEGER,
                total INTEGER,
                image_path TEXT,
                overlay_path TEXT,
                created_at REAL,
                FOREIGN KEY (exam_id) REFERENCES exams(id)
            );
            """
        )
        # Migrasi kolom baru bila DB lama.
        for col in ("tahun_pelajaran", "semester", "ujian", "bagian"):
            try:
                c.execute(f"ALTER TABLE exams ADD COLUMN {col} TEXT")
            except sqlite3.OperationalError:
                pass


# ---------------------------------------------------------------- exams

def create_exam(name, subject, answer_key, tahun_pelajaran=None, semester=None, bagian=None, ujian=None):
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO exams (name, subject, tahun_pelajaran, semester, ujian, bagian, answer_key, created_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (name, subject, tahun_pelajaran, semester, ujian,
             json.dumps(bagian) if bagian else None,
             json.dumps(answer_key), time.time()),
        )
        return cur.lastrowid


def list_exams():
    with _conn() as c:
        rows = c.execute("SELECT * FROM exams ORDER BY id DESC").fetchall()
        return [dict(r) | {"answer_key": json.loads(r["answer_key"])} for r in rows]


def get_exam(exam_id):
    with _conn() as c:
        r = c.execute("SELECT * FROM exams WHERE id=?", (exam_id,)).fetchone()
        if not r:
            return None
        d = dict(r) | {"answer_key": json.loads(r["answer_key"])}
        d["bagian"] = json.loads(r["bagian"]) if r["bagian"] else None
        return d


# ---------------------------------------------------------------- submissions

def create_submission(exam_id, student_name, answers, score, correct, total,
                      image_path, overlay_path):
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO submissions (exam_id, student_name, answers, score, correct, total,"
            " image_path, overlay_path, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (exam_id, student_name, json.dumps(answers), score, correct, total,
             image_path, overlay_path, time.time()),
        )
        return cur.lastrowid


def update_submission(sub_id, answers, score, correct, total):
    with _conn() as c:
        c.execute(
            "UPDATE submissions SET answers=?, score=?, correct=?, total=? WHERE id=?",
            (json.dumps(answers), score, correct, total, sub_id),
        )


def list_submissions(exam_id):
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM submissions WHERE exam_id=? ORDER BY id", (exam_id,)
        ).fetchall()
        return [dict(r) | {"answers": json.loads(r["answers"])} for r in rows]


def get_submission(sub_id):
    with _conn() as c:
        r = c.execute("SELECT * FROM submissions WHERE id=?", (sub_id,)).fetchone()
        if not r:
            return None
        return dict(r) | {"answers": json.loads(r["answers"])}


# ---------------------------------------------------------------- retensi

def delete_exam(exam_id):
    """Hapus satu sesi beserta semua submissions-nya (retensi pasca-ekspor).

    Dipanggil setelah ekspor Excel berhasil — skor sudah tersimpan di file
    .xlsx, jadi data sesi tidak perlu lagi dipertahankan. Mengembalikan
    (jumlah_submissions_dihapus, jumlah_exam_dihapus).
    """
    with _conn() as c:
        cur = c.execute("DELETE FROM submissions WHERE exam_id=?", (exam_id,))
        n_sub = cur.rowcount
        cur = c.execute("DELETE FROM exams WHERE id=?", (exam_id,))
        n_exam = cur.rowcount
        return n_sub, n_exam
