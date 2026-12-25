# CV Screening Assistant

A recruiter gives it one job description and a batch of CVs. It ranks the candidates,
says **Shortlist / Consider / Not a fit**, and backs every point with a quote from the CV.
The shortlist downloads as an Excel file the recruiter can send to their client.

![Cover](docs/cover.png)

All sample people and companies are fictional.

## What it does

1. **Job → checklist.** The job description becomes a list of must-have and nice-to-have
   requirements. The recruiter can edit the list before screening.
2. **CV → evidence.** For each CV, Claude marks every requirement as met, partly met or
   missing, and copies the exact CV line it relied on.
3. **Quote check.** The code checks that every quote really appears in the CV. A "met"
   with a quote that isn't in the CV is downgraded to "partly", so the AI can't invent evidence.
4. **Score in code, not by the AI.** Score = weighted share of requirements met
   (must-haves count double, "partly" counts half). Shortlist needs 80+ and no missing must-have;
   Consider needs 50+. Same evidence, same score, every time.
5. **Blind screening (on by default).** Names, emails, phone numbers, links and lines like
   date of birth or gender are removed before the CV goes to the AI.
6. **Export.** Excel with three sheets (Shortlist, All candidates, Evidence) or a CSV.

### Three modes

| Mode | Needs a key? | Use it for |
|---|---|---|
| Sample data | No | Trying it without a key. Uses stored results for the 13 sample CVs. |
| Live AI (Claude) | Yes | Real screening of any job and any CVs (PDF, DOCX, TXT). |
| Keyword match only | No | A fallback, and a contrast: it shows how a basic ATS keyword filter gets fooled. |

The stored sample results were written by hand in the exact format Live AI returns, and every
quote in them is checked against the CV by the tests. Once you have a key, run
`python scripts/build_sample_cache.py` to replace them with real Claude output.

## Setup

Python 3.10 or newer.

```bash
cd cv-screening-assistant
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

For Live AI mode you need an Anthropic credential:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Optional settings (environment variables):

- `CV_SCREEN_MODEL` — Claude model, default `claude-opus-5-6`. Opus 5.6 needs your
  organization's 30-day data retention; under zero data retention use `claude-opus-5-5`.
- `CV_SCREEN_FALLBACKS=off` — turns off the server-side fallback. By default, if Claude declines
  a request for policy reasons, the API retries it on a fallback model in the same call.

Cost: each CV is one request with the job and checklist (cached across the batch) plus the CV.
Expect a few US cents per CV with Opus; check real numbers in the Claude Console after a test run.

## Run it

```bash
streamlit run app.py
```

Opens at http://localhost:8501. Sample mode is selected by default.

Command-line version:

```bash
python -m cvscreen.cli --job sample_data/jobs/senior_accountant.md \
    --cvs sample_data/cvs/senior_accountant --mode sample --out shortlist.xlsx
python -m cvscreen.cli --job my_job.pdf --cvs ./my_cvs --mode live --out shortlist.xlsx
```

Tests (no key needed; Live AI mode is tested against a fake API server):

```bash
python -m pytest -q
```

## Project layout

```
app.py                      Streamlit UI
cvscreen/
  parsing.py                PDF / DOCX / TXT to text
  redact.py                 blind screening and the quote check
  models.py                 data models and the scoring rule
  llm.py                    Claude calls (structured JSON output)
  keyword_mode.py           no-AI keyword matcher
  pipeline.py               runs a batch in any mode, ranks results
  export.py                 Excel and CSV
  cli.py                    command-line version
sample_data/
  jobs/                     2 fictional job descriptions
  cvs/                      13 fictional CVs as PDF, DOCX and TXT
  cached_results/           stored results used by Sample mode
scripts/
  make_sample_files.py      rebuilds the sample PDFs/DOCX from scripts/sample_cv_text/
  build_sample_cache.py     refreshes stored results from Live AI
tests/test_screening.py
```

## Limits worth knowing

- It supports a recruiter's judgement; it doesn't replace it. Someone should check each shortlist.
- Scanned image PDFs have no text layer and come through empty. OCR isn't included.
- The name shown is guessed from the first line of the CV, falling back to the file name.
- Before using real candidate CVs with a client, agree how CV data is handled (consent,
  retention, where it is processed). Blind screening reduces what is sent, but the CV text
  itself still goes to the API in Live AI mode.

Built by Santhosh Kumar S, AI/ML engineer.
