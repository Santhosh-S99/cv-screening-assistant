"""Blind screening: remove contact details and personal characteristics before scoring.

The scorer only needs skills and experience. Names, emails, phone numbers, links,
and lines such as date of birth, gender or marital status are removed so they
cannot influence the result, and so less personal data leaves the recruiter's
machine.
"""

from __future__ import annotations

import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")
URL = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github)\.com/\S+", re.IGNORECASE)
PERSONAL_LINE = re.compile(
    r"^\s*(date of birth|d\.?o\.?b|age|gender|sex|marital status|nationality|religion|caste|"
    r"father'?s name|mother'?s name|passport( no)?|photo)\b.*$",
    re.IGNORECASE | re.MULTILINE,
)


def redact(text: str, candidate_name: str | None = None) -> str:
    out = EMAIL.sub("[email]", text)
    out = URL.sub("[link]", out)
    # Only treat it as a phone number when it has 10+ digits, so "2017 - 2021" survives.
    out = PHONE.sub(lambda m: "[phone]" if sum(ch.isdigit() for ch in m.group()) >= 10 else m.group(), out)
    out = PERSONAL_LINE.sub("[personal detail removed]", out)
    if candidate_name:
        for part in sorted(set(candidate_name.split()), key=len, reverse=True):
            if len(part) > 2:
                out = re.sub(rf"\b{re.escape(part)}\b", "[Candidate]", out)
        out = re.sub(r"(\[Candidate\]\s*){2,}", "[Candidate] ", out)
    return out


def _norm(s: str) -> str:
    s = s.lower().replace("\u2019", "'").replace("\u2013", "-").replace("\u2014", "-")
    s = re.sub(r"[\"'`]", "", s)
    return re.sub(r"\s+", " ", s).strip(" .;:-")


def evidence_in_text(evidence: str, text: str) -> bool:
    """True when the quoted evidence really appears in the CV (ignoring case and spacing)."""
    if not evidence.strip():
        return False
    hay = _norm(text)
    needle = _norm(evidence)
    if needle in hay:
        return True
    # Allow quotes the model trimmed with "..." in the middle.
    pieces = [p for p in (_norm(x) for x in re.split(r"\.\.\.|…", evidence)) if p]
    return len(pieces) > 1 and all(p in hay for p in pieces)
