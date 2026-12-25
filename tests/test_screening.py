"""End-to-end tests. They need no API key: live mode is tested against a fake API server.

Run:  python -m pytest -q
"""

import json
from pathlib import Path

import anthropic
import httpx2 as httpx  # the anthropic SDK 1.x+ uses httpx2
import pytest

from cvscreen import export, llm, pipeline
from cvscreen.models import RequirementCheck, Requirement, score_candidate
from cvscreen.parsing import extract_text, guess_candidate_name
from cvscreen.redact import evidence_in_text, redact

JOBS = ["senior_accountant", "inside_sales_executive"]


def load(job):
    jd = pipeline.sample_jobs()[job].read_text()
    reqs = pipeline.cached_requirements(job)
    cvs = [pipeline.CV(p.name, extract_text(p.name, p.read_bytes())) for p in pipeline.sample_cv_paths(job)]
    return jd, reqs, cvs


@pytest.mark.parametrize("job", JOBS)
def test_every_sample_file_parses(job):
    _, _, cvs = load(job)
    assert len(cvs) >= 5
    for cv in cvs:
        assert len(cv.text) > 300, cv.file_name
        assert "Fictional sample CV" in cv.text


@pytest.mark.parametrize("job", JOBS)
def test_sample_mode_ranks_and_every_quote_is_in_the_cv(job):
    jd, reqs, cvs = load(job)
    results = pipeline.screen("sample", jd, reqs, cvs, job_key=job, sample_delay=0)
    assert all(r.error is None for r in results)
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)
    for r in results:
        for c in r.assessment.checks:
            if c.evidence:
                assert c.evidence_verified, (r.file_name, c.requirement_id, c.evidence)


def test_ai_ranking_beats_keyword_trap():
    jd, reqs, cvs = load("senior_accountant")
    stored = {r.file_name: r for r in pipeline.screen("sample", jd, reqs, cvs, job_key="senior_accountant", sample_delay=0)}
    kw = {r.file_name: r for r in pipeline.screen("keyword", jd, reqs, cvs)}
    trap = "rohan_pillai.pdf"
    assert stored[trap].recommendation == "Not a fit"
    assert kw[trap].score > stored[trap].score + 30


def test_scoring_rules():
    reqs = [Requirement(id="R1", text="a", importance="must"), Requirement(id="R2", text="b", importance="nice")]
    assert score_candidate(reqs, [RequirementCheck(requirement_id="R1", status="met", evidence=""),
                                  RequirementCheck(requirement_id="R2", status="met", evidence="")])[:2] == (100, "Shortlist")
    score, rec, missing = score_candidate(reqs, [RequirementCheck(requirement_id="R2", status="met", evidence="")])
    assert (score, rec, missing) == (33, "Not a fit", ["a"])


def test_blind_screening_removes_personal_details():
    text = "Asha Rao\nasha@example.com | +91 98765 43210 | linkedin.com/in/asha\nDate of Birth: 1 Jan 1990\nGender: Female\nWorked 2017 - 2021 at Acme"
    out = redact(text, guess_candidate_name(text, "x.txt"))
    for gone in ["Asha", "Rao", "asha@example.com", "98765", "linkedin", "1990", "Female"]:
        assert gone not in out
    assert "2017 - 2021" in out


def test_evidence_check():
    cv = "Led statutory audit support and closed the FY24\naudit with zero qualifications."
    assert evidence_in_text("closed the FY24 audit with zero qualifications", cv)
    assert not evidence_in_text("closed the FY25 audit", cv)


def test_exports(tmp_path):
    jd, reqs, cvs = load("inside_sales_executive")
    results = pipeline.screen("sample", jd, reqs, cvs, job_key="inside_sales_executive", sample_delay=0)
    xlsx = tmp_path / "s.xlsx"
    xlsx.write_bytes(export.to_excel(results, reqs, "Inside Sales"))
    import openpyxl
    wb = openpyxl.load_workbook(xlsx)
    assert wb.sheetnames == ["Shortlist", "All candidates", "Evidence"]
    assert wb["Shortlist"].max_row == 1 + sum(r.recommendation == "Shortlist" for r in results)
    assert b"Ananya Iyer" in export.to_csv(results)


def test_live_mode_against_fake_api(monkeypatch):
    """Builds real SDK requests and sends them to a fake server, so request shape and response parsing are covered."""
    jd, reqs, cvs = load("senior_accountant")
    cache = pipeline.load_cache("senior_accountant")["results"]
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append((request, body))
        cv_text = body["messages"][0]["content"]
        # Work out which sample CV this is from the evidence quotes we already know.
        stem = None
        for key, entry in cache.items():
            quotes = [c["evidence"] for c in entry["checks"] if c["evidence"]]
            if quotes and evidence_in_text(quotes[0], cv_text):
                stem = key
                break
        assert stem, "fake server could not match CV"
        payload = {
            "id": "msg_fake", "type": "message", "role": "assistant", "model": body["model"],
            "content": [{"type": "text", "text": json.dumps(cache[stem])}],
            "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 1000, "output_tokens": 300},
        }
        return httpx.Response(200, json=payload)

    fake = anthropic.Anthropic(api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(llm, "_client", lambda: fake)

    results = pipeline.screen("live", jd, reqs, cvs, workers=1)
    assert all(r.error is None for r in results), [r.error for r in results]
    assert results[0].candidate_name == "Meera Raghunathan"

    request, body = seen[0]
    assert body["model"] == llm.DEFAULT_MODEL
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in request.headers.get("anthropic-beta", "")
    # Blind screening: names and contact details never reach the API.
    sent = " ".join(json.dumps(b) for _, b in seen)
    assert "Meera" not in sent and "example.com" not in sent and "90000" not in sent


def test_live_mode_reports_refusal(monkeypatch):
    def handler(request):
        return httpx.Response(200, json={
            "id": "m", "type": "message", "role": "assistant", "model": "x", "content": [],
            "stop_reason": "refusal", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 0},
        })
    fake = anthropic.Anthropic(api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(llm, "_client", lambda: fake)
    jd, reqs, cvs = load("inside_sales_executive")
    results = pipeline.screen("live", jd, reqs, cvs[:1], workers=1)
    assert results[0].error and "declined" in results[0].error
