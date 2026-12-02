"""Ekspor hasil koreksi ke Excel (.xlsx) — menyesuaikan mode/bagian koreksi.

Membuat workbook berisi ringkasan nilai per siswa + rincian per butir, hanya
untuk bagian yang dikoreksi (mis. mode "esai" hanya menampilkan kolom uraian).
"""

from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

from omr.grade import grade, SECTION_MAX, resolve_bagian

HDR = PatternFill("solid", fgColor="2563EB")
HDR_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=14)

LABEL = {"pg": "PG", "kompleks": "KMP", "bs": "B/S", "uraian": "Uraian"}


def _style_header(ws, row, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = HDR
        cell.font = HDR_FONT
        cell.alignment = Alignment(horizontal="center")


def export_exam_excel(exam: dict, submissions: list) -> bytes:
    """Bangun workbook nilai untuk satu ujian. Mengembalikan bytes .xlsx."""
    key = exam["answer_key"]
    bagian = resolve_bagian(exam.get("bagian"))
    total_max = sum(SECTION_MAX[s] for s in bagian)
    wb = Workbook()

    # ---- Sheet ringkasan ----
    ws = wb.active
    ws.title = "Nilai"
    ws["A1"] = exam.get("name") or "Koreksi LJK"
    ws["A1"].font = TITLE_FONT
    ujian = exam.get("ujian")
    ujian_label = ujian.capitalize() if ujian else "-"
    r = 2
    for line in [f"Mata Pelajaran : {exam.get('subject') or '-'}",
                 f"Tahun Pelajaran: {exam.get('tahun_pelajaran') or '-'}",
                 f"Semester       : {exam.get('semester') or '-'}",
                 f"Ujian          : {ujian_label}",
                 f"Mode Koreksi   : {', '.join(LABEL[s] for s in bagian)}"]:
        ws.cell(row=r, column=1, value=line)
        r += 1

    header = ["No", "Nama Siswa"] + [f"{LABEL[s]} /{SECTION_MAX[s]}" for s in bagian] \
             + [f"TOTAL /{total_max}"]
    ws.append([])
    header_row = ws.max_row + 1
    ws.append(header)
    _style_header(ws, header_row, len(header))

    detail_rows = []
    for i, s in enumerate(submissions, 1):
        ans = s.get("answers") or {}
        uraian = ans.get("uraian") or s.get("uraian_scores") or {}
        g = grade(ans, key, uraian, bagian=bagian)
        p = g["points"]
        ws.append([i, s.get("student_name") or "-"] +
                  [p[x] for x in bagian] + [g["score"]])
        detail_rows.append((s, g))

    for idx in range(len(header)):
        col = chr(ord("A") + idx)
        ws.column_dimensions[col].width = 6 if idx == 0 else (26 if idx == 1 else 11)

    # ---- Sheet rincian per butir ----
    ws2 = wb.create_sheet("Rincian")
    ws2.append(["Nama", "Bagian", "No", "Jawaban Siswa", "Kunci", "Benar/Skor"])
    _style_header(ws2, 1, 6)
    for s, g in detail_rows:
        nm = s.get("student_name") or "-"
        d = g["details"]
        if "pg" in bagian:
            for q in sorted(d.get("pg", {}), key=lambda x: int(x)):
                rr = d["pg"][q]
                ws2.append([nm, "PG", q, rr["student"], rr["key"],
                            "Benar" if rr["correct"] else "Salah"])
        if "kompleks" in bagian:
            for q in sorted(d.get("kompleks", {}), key=lambda x: int(x)):
                rr = d["kompleks"][q]
                ws2.append([nm, "KMP", q, ",".join(rr["student"]), ",".join(rr["key"]),
                            f"skor {rr['score']}"])
        if "bs" in bagian:
            for q in sorted(d.get("bs", {}), key=lambda x: int(x)):
                rr = d["bs"][q]
                ws2.append([nm, "B/S", q, str(rr["student"]), str(rr["key"]),
                            f"{rr['correct_subs']}/4 (skor {rr['score']})"])
        if "uraian" in bagian:
            for q in sorted(d.get("uraian", {}), key=lambda x: int(x)):
                rr = d["uraian"][q]
                ws2.append([nm, "Uraian", q, "-", "-", f"skor {rr['score']}"])
    for col, w in zip("ABCDEF", [24, 8, 6, 18, 18, 16]):
        ws2.column_dimensions[col].width = w

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
