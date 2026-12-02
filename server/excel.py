"""Ekspor hasil koreksi ke Excel (.xlsx).

Membuat satu workbook berisi ringkasan nilai per siswa + rincian per butir.
Dipakai MCP untuk mengirim hasil akhir ke user.
"""

from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

from omr.grade import grade

HDR = PatternFill("solid", fgColor="2563EB")
HDR_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=14)


def _style_header(ws, row, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HDR
        cell.font = HDR_FONT
        cell.alignment = Alignment(horizontal="center")


def export_exam_excel(exam: dict, submissions: list) -> bytes:
    """Bangun workbook nilai untuk satu ujian. Mengembalikan bytes .xlsx."""
    key = exam["answer_key"]
    wb = Workbook()

    # ---- Sheet ringkasan ----
    ws = wb.active
    ws.title = "Nilai"
    ws["A1"] = exam.get("name") or "Koreksi LJK"
    ws["A1"].font = TITLE_FONT
    meta = []
    if exam.get("subject"):
        meta.append(f"Mata Pelajaran : {exam['subject']}")
    if exam.get("tahun_pelajaran"):
        meta.append(f"Tahun Pelajaran: {exam['tahun_pelajaran']}")
    if exam.get("semester"):
        meta.append(f"Semester       : {exam['semester']}")
    r = 2
    for line in meta:
        ws.cell(row=r, column=1, value=line)
        r += 1
    ws.append([])
    header_row = ws.max_row + 1
    ws.append(["No", "Nama Siswa", "PG /40", "KMP /20", "B/S /20",
               "Uraian /20", "TOTAL /100"])
    _style_header(ws, header_row, 7)

    detail_rows = []
    for i, s in enumerate(submissions, 1):
        ans = s.get("answers") or {}
        uraian = ans.get("uraian") or s.get("uraian_scores") or {}
        g = grade(ans, key, uraian)
        p = g["points"]
        ws.append([i, s.get("student_name") or "-",
                   p["pg"], p["kompleks"], p["bs"], p["uraian"], g["score"]])
        detail_rows.append((s, g))

    # Lebar kolom.
    for col, w in zip("ABCDEFG", [5, 28, 10, 10, 10, 12, 12]):
        ws.column_dimensions[col].width = w

    # ---- Sheet rincian per butir ----
    ws2 = wb.create_sheet("Rincian")
    ws2.append(["Nama", "Bagian", "No", "Jawaban Siswa", "Kunci", "Benar/Skor"])
    _style_header(ws2, 1, 6)
    for s, g in detail_rows:
        nm = s.get("student_name") or "-"
        d = g["details"]
        for q in sorted(d.get("pg", {}), key=lambda x: int(x)):
            r = d["pg"][q]
            ws2.append([nm, "PG", q, r["student"], r["key"],
                        "Benar" if r["correct"] else "Salah"])
        for q in sorted(d.get("kompleks", {}), key=lambda x: int(x)):
            r = d["kompleks"][q]
            ws2.append([nm, "KMP", q, ",".join(r["student"]), ",".join(r["key"]),
                        f"skor {r['score']}"])
        for q in sorted(d.get("bs", {}), key=lambda x: int(x)):
            r = d["bs"][q]
            ws2.append([nm, "B/S", q, str(r["student"]), str(r["key"]),
                        f"{r['correct_subs']}/4 (skor {r['score']})"])
        for q in sorted(d.get("uraian", {}), key=lambda x: int(x)):
            r = d["uraian"][q]
            ws2.append([nm, "Uraian", q, "-", "-", f"skor {r['score']}"])
    for col, w in zip("ABCDEF", [24, 8, 6, 18, 18, 16]):
        ws2.column_dimensions[col].width = w

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
