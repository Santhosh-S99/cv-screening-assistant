"""CV Screening Assistant (Streamlit UI).

Run:  streamlit run app.py
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import streamlit as st

from cvscreen import export, keyword_mode, pipeline
from cvscreen.models import CONSIDER_MIN_SCORE, SHORTLIST_MIN_SCORE, Requirement
from cvscreen.parsing import SUPPORTED, extract_text

st.set_page_config(page_title="CV Screening Assistant", page_icon="📄", layout="wide")

STATUS_ICON = {"met": "✅ Yes", "partial": "🟡 Partly", "missing": "❌ No"}
REC_COLOR = {"Shortlist": "green", "Consider": "orange", "Not a fit": "red"}


def job_title(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.lstrip("# ").strip()
    return "Job"


def reqs_to_df(reqs: list[Requirement]) -> pd.DataFrame:
    return pd.DataFrame([{"Requirement": r.text, "Importance": "Must have" if r.importance == "must" else "Nice to have",
                          "_id": r.id, "_keywords": ", ".join(r.keywords)} for r in reqs])


def df_to_reqs(df: pd.DataFrame) -> list[Requirement]:
    reqs = []
    for i, row in df.reset_index(drop=True).iterrows():
        text = str(row.get("Requirement") or "").strip()
        if not text or text == "nan":
            continue
        rid = row.get("_id") if isinstance(row.get("_id"), str) and row.get("_id") else f"R{i + 1}"
        kw = row.get("_keywords") if isinstance(row.get("_keywords"), str) else ""
        reqs.append(Requirement(
            id=rid, text=text,
            importance="nice" if str(row.get("Importance", "")).startswith("Nice") else "must",
            keywords=[k.strip() for k in kw.split(",") if k.strip()] or keyword_mode.default_keywords(text),
        ))
    # ids must be unique for scoring
    seen = set()
    for i, r in enumerate(reqs):
        if r.id in seen:
            r.id = f"R{i + 1}x"
        seen.add(r.id)
    return reqs


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Settings")
    mode = st.radio("Screening mode", list(pipeline.MODES), format_func=pipeline.MODES.get, index=0)
    if mode == "live":
        from cvscreen import llm
        if llm.has_credentials():
            st.success(f"Using Claude model `{llm.model_name()}`")
        else:
            st.warning("No Anthropic credential found. Run `ant auth login` or set ANTHROPIC_API_KEY, then restart.")
    elif mode == "sample":
        st.info("Uses stored results for the sample CVs, so it works with no API key and no internet.")
    else:
        st.info("Simple keyword matching, like a basic ATS filter. No AI and no API key.")
    blind = st.toggle("Blind screening", value=True,
                      help="Removes names, contact details and lines like date of birth or gender before scoring.")
    st.caption(f"Shortlist: score {SHORTLIST_MIN_SCORE}+ with no must-have missing. "
               f"Consider: {CONSIDER_MIN_SCORE}+. Must-haves count double.")

st.title("📄 CV Screening Assistant")
st.caption("Rank a batch of CVs against a job in minutes. Every point comes with a quote from the CV.")

# ---------------------------------------------------------------- 1. job
st.subheader("1. The job")
jobs = pipeline.sample_jobs()
source = st.radio("Job description", ["Sample job", "My own job"], horizontal=True,
                  index=0, disabled=(mode == "sample"), label_visibility="collapsed")
if mode == "sample":
    source = "Sample job"

job_key = None
if source == "Sample job":
    keys = list(jobs)
    job_key = st.selectbox("Sample job", keys, index=keys.index("senior_accountant") if "senior_accountant" in keys else 0,
                           format_func=lambda k: job_title(jobs[k].read_text()))
    jd_text = jobs[job_key].read_text()
    with st.expander("Show job description"):
        st.markdown(jd_text)
else:
    up = st.file_uploader("Upload a job description (PDF, DOCX or TXT), or paste it below", type=[s[1:] for s in SUPPORTED])
    pasted = st.text_area("Job description", height=200, placeholder="Paste the job description here")
    jd_text = extract_text(up.name, up.getvalue()) if up else pasted

# ---------------------------------------------------------------- 2. requirements
st.subheader("2. What to screen for")
req_state_key = f"reqs::{job_key or 'custom'}::{hash(jd_text)}"
if req_state_key not in st.session_state:
    cached = pipeline.cached_requirements(job_key) if job_key else None
    st.session_state[req_state_key] = cached or keyword_mode.requirements_from_jd(jd_text)

c1, c2, _ = st.columns([1, 1, 3])
if c1.button("Read from job bullets", disabled=(mode == "sample" or not jd_text.strip())):
    st.session_state[req_state_key] = keyword_mode.requirements_from_jd(jd_text)
if c2.button("Extract with AI", disabled=(mode != "live" or not jd_text.strip())):
    from cvscreen import llm
    with st.spinner("Reading the job description..."):
        try:
            st.session_state[req_state_key] = llm.extract_requirements(jd_text)
        except Exception as exc:
            st.error(f"Could not extract requirements: {exc}")

edited = st.data_editor(
    reqs_to_df(st.session_state[req_state_key]),
    num_rows="dynamic", width="stretch", hide_index=True, disabled=(mode == "sample"),
    column_order=["Requirement", "Importance"],
    column_config={
        "Requirement": st.column_config.TextColumn(width="large"),
        "Importance": st.column_config.SelectboxColumn(options=["Must have", "Nice to have"], required=True),
    },
    key=f"editor::{req_state_key}::{mode}",
)
requirements = df_to_reqs(edited)
if mode == "sample":
    st.caption("Sample mode uses the stored checklist. Switch to Live AI to edit it.")

# ---------------------------------------------------------------- 3. CVs
st.subheader("3. The CVs")
cvs: list[pipeline.CV] = []
use_samples = job_key is not None and st.radio(
    "CVs", ["Sample CVs for this job", "Upload CVs"], horizontal=True, label_visibility="collapsed",
    disabled=(mode == "sample"),
) == "Sample CVs for this job"
if mode == "sample":
    use_samples = True

if use_samples and job_key:
    paths = pipeline.sample_cv_paths(job_key)
    cvs = [pipeline.CV(p.name, extract_text(p.name, p.read_bytes())) for p in paths]
    st.caption(f"{len(cvs)} fictional sample CVs: " + ", ".join(p.name for p in paths))
else:
    files = st.file_uploader("Upload CVs (PDF, DOCX or TXT)", type=[s[1:] for s in SUPPORTED], accept_multiple_files=True)
    for f in files or []:
        try:
            cvs.append(pipeline.CV(f.name, extract_text(f.name, f.getvalue())))
        except Exception as exc:
            st.warning(f"Skipped {f.name}: {exc}")

compare = st.checkbox("Also show how a keyword filter would rank these CVs", value=(mode != "keyword"),
                      disabled=(mode == "keyword"))

# ---------------------------------------------------------------- run
ready = bool(cvs) and bool(requirements) and bool(jd_text.strip())
if st.button(f"Screen {len(cvs)} CVs", type="primary", disabled=not ready):
    bar = st.progress(0.0, text="Starting...")
    started = time.time()

    def on_progress(done: int, total: int, name: str) -> None:
        bar.progress(done / total, text=f"Screened {done} of {total}: {name}")

    results = pipeline.screen(mode, jd_text, requirements, cvs, blind=blind, job_key=job_key, progress=on_progress)
    st.session_state["run"] = {
        "results": results, "requirements": requirements, "elapsed": time.time() - started,
        "title": job_title(jd_text), "mode": mode,
        "keyword": pipeline.screen("keyword", jd_text, requirements, cvs) if compare and mode != "keyword" else None,
    }
    bar.empty()

# ---------------------------------------------------------------- results
run = st.session_state.get("run")
if run:
    results, reqs = run["results"], run["requirements"]
    st.divider()
    st.subheader(f"Results: {run['title']}")
    ok = [r for r in results if not r.error]
    m = st.columns(4)
    m[0].metric("CVs screened", len(results))
    m[1].metric("Shortlist", sum(r.recommendation == "Shortlist" for r in ok))
    m[2].metric("Consider", sum(r.recommendation == "Consider" for r in ok))
    m[3].metric("Time taken", f"{run['elapsed']:.0f} s")

    table = export.summary_frame(results)
    st.dataframe(
        table[["Rank", "Candidate", "Score", "Recommendation", "Current title", "Years", "Summary"]],
        hide_index=True, width="stretch",
        column_config={
            "Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d"),
            "Summary": st.column_config.TextColumn(width="large"),
        },
    )

    d1, d2, _ = st.columns([1, 1, 3])
    stem = run["title"].lower().replace(" ", "_").replace("(", "").replace(")", "")[:40]
    d1.download_button("⬇ Shortlist (Excel)", export.to_excel(results, reqs, run["title"]),
                       file_name=f"shortlist_{stem}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    d2.download_button("⬇ All candidates (CSV)", export.to_csv(results), file_name=f"candidates_{stem}.csv", mime="text/csv")

    if run.get("keyword"):
        with st.expander("Keyword filter vs. this screening"):
            kw_rank = {r.file_name: i for i, r in enumerate(run["keyword"], start=1)}
            kw_score = {r.file_name: r.score for r in run["keyword"]}
            st.dataframe(pd.DataFrame([{
                "Candidate": r.candidate_name, "This screening": f"#{i} ({r.score})",
                "Keyword filter": f"#{kw_rank.get(r.file_name)} ({kw_score.get(r.file_name)})",
                "Recommendation": r.recommendation,
            } for i, r in enumerate(results, start=1)]), hide_index=True, width="stretch")
            st.caption("A keyword filter counts words. It can rank someone highly for mentioning GST or Tally "
                       "even if they never did the job.")

    st.markdown("#### Candidate details")
    req_by_id = {r.id: r for r in reqs}
    for rank, r in enumerate(results, start=1):
        label = f"#{rank}  {r.candidate_name}  ·  {r.score}/100  ·  {r.recommendation}" if not r.error else f"{r.candidate_name}  ·  could not be screened"
        with st.expander(label, expanded=(rank == 1)):
            if r.error:
                st.error(r.error)
                continue
            a = r.assessment
            st.markdown(f":{REC_COLOR[r.recommendation]}[**{r.recommendation}**]  ·  {a.current_title}  ·  "
                        f"about {a.years_experience:g} years  ·  `{r.file_name}`")
            st.write(a.summary)
            rows = []
            for c in a.checks:
                req = req_by_id.get(c.requirement_id)
                if not req:
                    continue
                rows.append({
                    "Requirement": req.text,
                    "Type": "Must" if req.importance == "must" else "Nice",
                    "Meets it?": STATUS_ICON[c.status],
                    "Evidence from the CV": f"“{c.evidence}”" if c.evidence else "",
                    "Quote check": "✔ found in CV" if c.evidence_verified else ("⚠ not found" if c.evidence else ""),
                })
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                         column_config={"Evidence from the CV": st.column_config.TextColumn(width="large")})
            s1, s2, s3 = st.columns(3)
            s1.markdown("**Strengths**\n" + "\n".join(f"- {x}" for x in a.strengths) if a.strengths else "")
            s2.markdown("**Concerns**\n" + "\n".join(f"- {x}" for x in a.concerns) if a.concerns else "")
            s3.markdown("**Interview questions**\n" + "\n".join(f"- {x}" for x in a.interview_questions) if a.interview_questions else "")

    st.caption("This tool supports a recruiter's judgement. It does not replace it: check the shortlist before sending it to a client.")
