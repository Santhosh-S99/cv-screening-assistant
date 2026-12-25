"""Data models shared by every screening mode.

The score is never asked of the model directly. The AI (or the keyword matcher)
only rates each requirement as met / partial / missing and quotes the CV line it
relied on. The score and the recommendation are then computed here, so the same
evidence always gives the same score and a recruiter can see exactly why.
"""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

Importance = Literal["must", "nice"]
Status = Literal["met", "partial", "missing"]
Recommendation = Literal["Shortlist", "Consider", "Not a fit"]

WEIGHTS = {"must": 2.0, "nice": 1.0}
CREDIT = {"met": 1.0, "partial": 0.5, "missing": 0.0}

SHORTLIST_MIN_SCORE = 80
CONSIDER_MIN_SCORE = 50


class Requirement(BaseModel):
    id: str = Field(description="Short id such as R1, R2")
    text: str = Field(description="The requirement in plain words")
    importance: Importance = Field(description="'must' for must-have, 'nice' for nice-to-have")
    keywords: List[str] = Field(default_factory=list, description="Words used only by keyword mode")


class RequirementCheck(BaseModel):
    requirement_id: str
    status: Status
    evidence: str = Field(description="Exact quote from the CV, or empty if nothing supports it")
    evidence_verified: Optional[bool] = None  # filled in by our code, never by the model


class Assessment(BaseModel):
    """What the scorer returns for one CV (before our code adds the score)."""

    current_title: str
    years_experience: float
    summary: str
    checks: List[RequirementCheck]
    strengths: List[str]
    concerns: List[str]
    interview_questions: List[str]


class CandidateResult(BaseModel):
    file_name: str
    candidate_name: str
    assessment: Assessment
    score: int = 0
    recommendation: Recommendation = "Not a fit"
    missing_must_haves: List[str] = Field(default_factory=list)
    mode: str = ""
    error: Optional[str] = None


def score_candidate(requirements: List[Requirement], checks: List[RequirementCheck]) -> tuple[int, Recommendation, List[str]]:
    """Weighted score out of 100 and a recommendation, from requirement statuses alone."""
    by_id = {c.requirement_id: c for c in checks}
    total = earned = 0.0
    missing_musts: List[str] = []
    for req in requirements:
        weight = WEIGHTS[req.importance]
        total += weight
        check = by_id.get(req.id)
        status = check.status if check else "missing"
        earned += weight * CREDIT[status]
        if req.importance == "must" and status == "missing":
            missing_musts.append(req.text)
    score = round(100 * earned / total) if total else 0

    if score >= SHORTLIST_MIN_SCORE and not missing_musts:
        rec: Recommendation = "Shortlist"
    elif score >= CONSIDER_MIN_SCORE:
        rec = "Consider"
    else:
        rec = "Not a fit"
    return score, rec, missing_musts
