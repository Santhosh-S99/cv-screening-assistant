"""Command-line version of the screener.

Examples (from the project folder):
  python -m cvscreen.cli --job sample_data/jobs/senior_accountant.md --cvs sample_data/cvs/senior_accountant --mode sample
  python -m cvscreen.cli --job my_job.pdf --cvs ./cvs --mode live --out shortlist.xlsx
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import export, keyword_mode, pipeline
from .parsing import SUPPORTED, extract_text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Rank CVs against a job description.")
    ap.add_argument("--job", required=True, help="Job description file (PDF, DOCX, TXT or MD)")
    ap.add_argument("--cvs", required=True, help="Folder of CVs")
    ap.add_argument("--mode", choices=list(pipeline.MODES), default="sample")
    ap.add_argument("--out", help="Write results to .xlsx or .csv")
    ap.add_argument("--no-blind", action="store_true", help="Send names and contact details to the scorer")
    args = ap.parse_args(argv)

    job_path = Path(args.job)
    jd_text = extract_text(job_path.name, job_path.read_bytes())
    job_key = job_path.stem if job_path.stem in pipeline.sample_jobs() else None

    requirements = pipeline.cached_requirements(job_key) if job_key else None
    if not requirements:
        if args.mode == "live":
            from . import llm
            requirements = llm.extract_requirements(jd_text)
        else:
            requirements = keyword_mode.requirements_from_jd(jd_text)
    print(f"Screening for {len(requirements)} requirements:")
    for r in requirements:
        print(f"  {r.id} [{'must' if r.importance == 'must' else 'nice'}] {r.text}")

    paths = sorted(p for p in Path(args.cvs).iterdir() if p.suffix.lower() in SUPPORTED)
    cvs = [pipeline.CV(p.name, extract_text(p.name, p.read_bytes())) for p in paths]
    results = pipeline.screen(args.mode, jd_text, requirements, cvs, blind=not args.no_blind, job_key=job_key,
                              sample_delay=0, progress=lambda d, t, n: print(f"  [{d}/{t}] {n}", file=sys.stderr))

    print()
    for i, r in enumerate(results, start=1):
        if r.error:
            print(f"{i:2d}. {r.candidate_name:22s}  ERROR  {r.error}")
        else:
            print(f"{i:2d}. {r.candidate_name:22s} {r.score:3d}  {r.recommendation:9s}  {r.assessment.summary}")

    if args.out:
        out = Path(args.out)
        if out.suffix.lower() == ".xlsx":
            out.write_bytes(export.to_excel(results, requirements))
        else:
            out.write_bytes(export.to_csv(results))
        print(f"\nSaved {out}")
    return 1 if any(r.error for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
