"""Run a screening batch in any of the three modes and rank the results."""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional

from . import keyword_mode
from .models import Assessment, CandidateResult, Requirement, score_candidate
from .parsing import guess_candidate_name
from .redact import evidence_in_text, redact

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT / "sample_data"
CACHE_DIR = SAMPLE_DIR / "cached_results"

MODES = {
    "demo": "Demo (sample data, no API key)",
    "live": "Live AI (Claude)",
    "keyword": "Keyword match only (no AI)",
}


@dataclass
class CV:
    file_name: str
    text: str


def sample_jobs() -> dict[str, Path]:
    return {p.stem: p for p in sorted((SAMPLE_DIR / "jobs").glob("*.md"))}


def sample_cv_paths(job_key: str) -> List[Path]:
    return sorted(p for p in (SAMPLE_DIR / "cvs" / job_key).iterdir() if p.is_file())


def load_cache(job_key: str) -> Optional[dict]:
    path = CACHE_DIR / f"{job_key}.json"
    return json.loads(path.read_text()) if path.exists() else None


def cached_requirements(job_key: str) -> Optional[List[Requirement]]:
    cache = load_cache(job_key)
    return [Requirement(**r) for r in cache["requirements"]] if cache else None


def _finish(cv: CV, name: str, assessment: Assessment, requirements: List[Requirement], checked_text: str, mode: str) -> CandidateResult:
    valid_ids = {r.id for r in requirements}
    assessment.checks = [c for c in assessment.checks if c.requirement_id in valid_ids]
    for check in assessment.checks:
        check.evidence_verified = evidence_in_text(check.evidence, checked_text) if check.evidence else None
        # A "met" with a quote that is not in the CV is not trusted: count it as partial.
        if check.status == "met" and check.evidence and not check.evidence_verified:
            check.status = "partial"
    score, rec, missing = score_candidate(requirements, assessment.checks)
    return CandidateResult(
        file_name=cv.file_name, candidate_name=name, assessment=assessment,
        score=score, recommendation=rec, missing_must_haves=missing, mode=mode,
    )


def _error_result(cv: CV, name: str, mode: str, message: str) -> CandidateResult:
    empty = Assessment(current_title="", years_experience=0, summary="Could not be screened.", checks=[],
                       strengths=[], concerns=[], interview_questions=[])
    return CandidateResult(file_name=cv.file_name, candidate_name=name, assessment=empty, mode=mode, error=message)


def screen(
    mode: str,
    jd_text: str,
    requirements: List[Requirement],
    cvs: List[CV],
    blind: bool = True,
    job_key: Optional[str] = None,
    progress: Optional[Callable[[int, int, str], None]] = None,
    demo_delay: float = 0.35,
    workers: int = 4,
) -> List[CandidateResult]:
    if not requirements:
        raise ValueError("Add at least one requirement before screening.")
    done = 0

    def tick(name: str) -> None:
        nonlocal done
        done += 1
        if progress:
            progress(done, len(cvs), name)

    def one(cv: CV) -> CandidateResult:
        name = guess_candidate_name(cv.text, cv.file_name)
        text_for_scoring = redact(cv.text, name) if blind else cv.text
        try:
            if mode == "demo":
                cache = load_cache(job_key or "") if job_key else None
                entry = cache and cache["results"].get(Path(cv.file_name).stem)
                if not entry:
                    raise LookupError("Demo mode only has stored results for the sample CVs. Use Live AI or Keyword mode for other files.")
                time.sleep(demo_delay)  # paced so the progress bar is visible on camera
                assessment = Assessment(**entry)
                # Stored results were written against the blind (redacted) text.
                text_for_scoring = redact(cv.text, name)
            elif mode == "live":
                from . import llm
                assessment = llm.assess(jd_text, requirements, text_for_scoring)
            elif mode == "keyword":
                assessment = keyword_mode.assess(requirements, cv.text)
                text_for_scoring = cv.text
            else:
                raise ValueError(f"Unknown mode: {mode}")
            result = _finish(cv, name, assessment, requirements, text_for_scoring, mode)
        except Exception as exc:  # one bad CV should not stop the batch
            result = _error_result(cv, name, mode, str(exc))
        tick(name)
        return result

    if mode == "live" and workers > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(one, cvs))
    else:
        results = [one(cv) for cv in cvs]

    order = {"Shortlist": 0, "Consider": 1, "Not a fit": 2}
    results.sort(key=lambda r: (r.error is not None, order[r.recommendation], -r.score, r.candidate_name))
    return results
