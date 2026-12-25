"""Build the sample CV files (a mix of PDF, DOCX and TXT) from the text sources.

Run from the project folder:  python scripts/make_sample_files.py
All people and companies in the samples are fictional.
"""

from pathlib import Path

import docx
from fpdf import FPDF

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "scripts" / "sample_cv_text"
OUT = ROOT / "sample_data" / "cvs"

FORMATS = {
    "meera_raghunathan": "pdf", "arjun_kulkarni": "docx", "farhana_sheikh": "pdf", "vikram_desai": "docx",
    "lakshmi_narayan": "txt", "rohan_pillai": "pdf", "divya_menon": "docx", "suresh_babu": "pdf",
    "ananya_iyer": "pdf", "karthik_reddy": "txt", "neha_joshi": "docx", "imran_qureshi": "pdf", "sneha_patil": "docx",
}
HEADINGS = {"PROFILE", "EXPERIENCE", "EDUCATION", "SKILLS", "SUMMARY", "WORK HISTORY", "ABOUT ME"}


def to_pdf(lines, path):
    pdf = FPDF()
    pdf.set_margins(18, 16, 18)
    pdf.add_page()
    for i, line in enumerate(lines):
        if i == 0:
            pdf.set_font("Helvetica", "B", 17)
            pdf.multi_cell(0, 9, line, new_x="LMARGIN", new_y="NEXT")
        elif line.strip() in HEADINGS:
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 11)
            pdf.multi_cell(0, 7, line, new_x="LMARGIN", new_y="NEXT")
        elif not line.strip():
            pdf.ln(2)
        else:
            italic = line.startswith("Fictional sample")
            pdf.set_font("Helvetica", "I" if italic else "", 10)
            pdf.multi_cell(0, 5.5, line, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))


def to_docx(lines, path):
    d = docx.Document()
    for i, line in enumerate(lines):
        if i == 0:
            d.add_heading(line, level=1)
        elif line.strip() in HEADINGS:
            d.add_heading(line.title(), level=2)
        elif line.startswith("- "):
            d.add_paragraph(line[2:], style="List Bullet")
        elif line.strip():
            d.add_paragraph(line)
    d.save(str(path))


def main():
    for job_dir in sorted(p for p in SRC.iterdir() if p.is_dir()):
        out_dir = OUT / job_dir.name
        out_dir.mkdir(parents=True, exist_ok=True)
        for old in out_dir.iterdir():
            old.unlink()
        for src in sorted(job_dir.glob("*.txt")):
            fmt = FORMATS.get(src.stem, "txt")
            lines = src.read_text().splitlines()
            target = out_dir / f"{src.stem}.{fmt}"
            if fmt == "pdf":
                to_pdf(lines, target)
            elif fmt == "docx":
                to_docx(lines, target)
            else:
                target.write_text(src.read_text())
            print("wrote", target.relative_to(ROOT))


if __name__ == "__main__":
    main()
