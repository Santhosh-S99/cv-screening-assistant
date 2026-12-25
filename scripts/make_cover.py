"""Draw docs/cover.png from the Demo-mode run on the Senior Accountant sample job."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BG, ACCENT, INK = (15, 23, 42), (16, 185, 129), (255, 255, 255)
REC = {"Shortlist": (209, 250, 229), "Consider": (254, 243, 199), "Not a fit": (254, 226, 226)}


def f(path, size):
    return ImageFont.truetype(path, size)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "s.xlsx"
        subprocess.run([sys.executable, "-m", "cvscreen.cli", "--job", "sample_data/jobs/senior_accountant.md",
                        "--cvs", "sample_data/cvs/senior_accountant", "--mode", "demo", "--out", str(out)],
                       cwd=ROOT, check=True, capture_output=True)
        df = pd.read_excel(out, sheet_name="All candidates")

    W, H = 1600, 1200
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.ellipse((1180, -320, 1920, 420), fill=tuple(int(a * 0.3 + b * 0.7) for a, b in zip(ACCENT, BG)))
    d.rectangle((90, 90, 108, 250), fill=ACCENT)
    d.text((140, 85), "CV Screening Assistant", font=f(BOLD, 80), fill=INK)
    d.text((140, 190), "Ranks CVs against a job, with the CV line behind every point", font=f(REG, 40),
           fill=(209, 213, 219))

    x0, y0, row_h = 140, 300, 62
    cols = [("#", 60), ("Candidate", 380), ("Score", 120), ("Result", 200), ("Current title", 560)]
    tw = sum(w for _, w in cols)
    d.rectangle((x0, y0, x0 + tw, y0 + row_h), fill=(221, 235, 247))
    x = x0
    for name, w in cols:
        d.text((x + 14, y0 + 17), name, font=f(BOLD, 24), fill=(20, 20, 20))
        x += w
    for i, r in df.iterrows():
        y = y0 + row_h * (i + 1)
        d.rectangle((x0, y, x0 + tw, y + row_h), fill=REC.get(r["Recommendation"], (255, 255, 255)),
                    outline=(203, 213, 225))
        vals = [r["Rank"], r["Candidate"], int(r["Score"]), r["Recommendation"], r["Current title"]]
        x = x0
        for (name, w), v in zip(cols, vals):
            d.text((x + 14, y + 17), str(v), font=f(REG, 24), fill=(20, 20, 20))
            x += w

    y = y0 + row_h * (len(df) + 1) + 40
    d.text((x0, y), "A keyword filter ranks Rohan, a software engineer, above real accountants because his",
           font=f(REG, 28), fill=INK)
    d.text((x0, y + 42), "CV mentions GST and Tally. This reads what he actually did, and quotes it.",
           font=f(REG, 28), fill=INK)
    d.text((140, 1120), "Demo project  |  Santhosh Kumar S, AI/ML Engineer", font=f(BOLD, 30), fill=ACCENT)
    img.save(ROOT / "docs" / "cover.png")
    print("saved docs/cover.png")


if __name__ == "__main__":
    main()
