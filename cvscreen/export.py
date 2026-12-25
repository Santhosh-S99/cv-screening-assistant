"""Shortlist exports a recruiter can send to a client or load into their ATS."""

from __future__ import annotations

import io
from typing import List

import pandas as pd

from .models import CandidateResult, Requirement

STATUS_MARK = {"met": "Yes", "partial": "Partly", "missing": "No"}


def summary_frame(results: List[CandidateResult]) -> pd.DataFrame:
    rows = []
    for rank, r in enumerate(results, start=1):
        a = r.assessment
        rows.append({
            "Rank": rank,
            "Candidate": r.candidate_name,
            "Score": r.score if not r.error else None,
            "Recommendation": r.recommendation if not r.error else "Error",
            "Current title": a.current_title,
            "Years": a.years_experience,
            "Summary": r.error or a.summary,
            "Missing must-haves": "; ".join(r.missing_must_haves),
            "File": r.file_name,
        })
    return pd.DataFrame(rows)


def detail_frame(results: List[CandidateResult], requirements: List[Requirement]) -> pd.DataFrame:
    rows = []
    for r in results:
        by_id = {c.requirement_id: c for c in r.assessment.checks}
        for req in requirements:
            c = by_id.get(req.id)
            rows.append({
                "Candidate": r.candidate_name,
                "Requirement": req.text,
                "Importance": "Must have" if req.importance == "must" else "Nice to have",
                "Meets it?": STATUS_MARK[c.status] if c else "No",
                "Evidence from CV": c.evidence if c else "",
                "Quote found in CV": {True: "Yes", False: "No", None: ""}[c.evidence_verified] if c else "",
            })
    return pd.DataFrame(rows)


def to_csv(results: List[CandidateResult]) -> bytes:
    return summary_frame(results).to_csv(index=False).encode("utf-8")


def to_excel(results: List[CandidateResult], requirements: List[Requirement], job_title: str = "") -> bytes:
    buf = io.BytesIO()
    shortlist = summary_frame([r for r in results if r.recommendation == "Shortlist" and not r.error])
    with pd.ExcelWriter(buf, engine="openpyxl") as xl:
        shortlist.to_excel(xl, sheet_name="Shortlist", index=False)
        summary_frame(results).to_excel(xl, sheet_name="All candidates", index=False)
        detail_frame(results, requirements).to_excel(xl, sheet_name="Evidence", index=False)
        for ws in xl.book.worksheets:
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 70)
            ws.freeze_panes = "A2"
        if job_title:
            xl.book["Shortlist"].sheet_properties.tabColor = "2E7D32"
    return buf.getvalue()
