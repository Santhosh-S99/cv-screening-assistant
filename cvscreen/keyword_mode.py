"""Keyword mode: no AI, no API key.

This is roughly what a basic ATS keyword filter does. It is useful as a fallback
and as a contrast in the demo: it rewards CVs that mention the right words even
when the person has never done the job.
"""

from __future__ import annotations

import re
from typing import List

from .models import Assessment, Requirement, RequirementCheck

STOPWORDS = {
    "a", "an", "and", "or", "the", "of", "in", "on", "for", "to", "with", "such", "as", "has",
    "have", "experience", "years", "year", "knowledge", "working", "hands", "on", "use", "daily",
    "proven", "record", "including", "through", "roles", "role", "companies", "products",
    "managed", "mentored", "plus", "strong", "good", "ability", "least", "level", "using",
}


def requirements_from_jd(jd_text: str) -> List[Requirement]:
    """Read bullet points under 'must have' / 'nice to have' style headings."""
    reqs: List[Requirement] = []
    section = None
    for raw in jd_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        low = line.lower().lstrip("#* ").rstrip(":* ")
        if not line.startswith(("-", "*", "•")) or line.startswith("**"):
            if any(k in low for k in ("must have", "must-have", "required", "requirements", "essential")):
                section = "must"
            elif any(k in low for k in ("nice to have", "nice-to-have", "preferred", "bonus", "good to have", "desirable")):
                section = "nice"
            elif line.startswith("#"):
                section = None
            continue
        if section:
            text = line.lstrip("-*• ").strip()
            reqs.append(Requirement(id=f"R{len(reqs) + 1}", text=text, importance=section, keywords=default_keywords(text)))
    return reqs


def default_keywords(text: str) -> List[str]:
    parts = re.split(r",|/|\bor\b|\band\b|\(|\)", text, flags=re.IGNORECASE)
    keywords = []
    for part in parts:
        words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9.+&-]*", part) if w.lower() not in STOPWORDS]
        if words:
            keywords.append(" ".join(words))
    return keywords


def _sentences(text: str) -> List[str]:
    return [s.strip(" -•\t") for s in re.split(r"\n|(?<=[.!?])\s", text) if s.strip(" -•\t")]


def assess(requirements: List[Requirement], cv_text: str) -> Assessment:
    sentences = _sentences(cv_text)
    checks: List[RequirementCheck] = []
    for req in requirements:
        keywords = req.keywords or default_keywords(req.text)
        hits = [k for k in keywords if re.search(rf"\b{re.escape(k)}\b", cv_text, re.IGNORECASE)]
        if not keywords or not hits:
            status, evidence = "missing", ""
        else:
            status = "met" if len(hits) / len(keywords) >= 0.5 or len(hits) >= 2 else "partial"
            evidence = next((s for s in sentences if re.search(rf"\b{re.escape(hits[0])}\b", s, re.IGNORECASE)), "")
        checks.append(RequirementCheck(requirement_id=req.id, status=status, evidence=evidence))

    years = re.findall(r"(\d+(?:\.\d+)?)\+?\s*years", cv_text, re.IGNORECASE)
    title = next((l.split("|")[0].strip() for l in cv_text.splitlines()[1:3] if l.strip()), "")
    matched = sum(c.status != "missing" for c in checks)
    return Assessment(
        current_title=title,
        years_experience=float(years[0]) if years else 0.0,
        summary=f"Keyword match found terms for {matched} of {len(checks)} requirements. No AI judgement applied.",
        checks=checks,
        strengths=[],
        concerns=["Keyword mode cannot tell whether the person actually did the work."],
        interview_questions=[],
    )
