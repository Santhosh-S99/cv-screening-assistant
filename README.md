# CV Screening Assistant (Demo 1)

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
| Demo (sample data) | No | Recording the video. Uses stored results for the 13 sample CVs, so it never breaks on camera. |
| Live AI (Claude) | Yes | Real screening of any job and any CVs (PDF, DOCX, TXT). |
| Keyword match only | No | A fallback, and a contrast: it shows how a basic ATS keyword filter gets fooled. |

The stored demo results were written by hand in the exact format Live AI returns, and every
quote in them is checked against the CV by the tests. Once you have a key, run
`python scripts/build_demo_cache.py` to replace them with real Claude output.

## Setup

Python 3.10 or newer.

```bash
cd demo1-cv-screening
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

Opens at http://localhost:8501. Demo mode is selected by default.

Command-line version:

```bash
python -m cvscreen.cli --job sample_data/jobs/senior_accountant.md \
    --cvs sample_data/cvs/senior_accountant --mode demo --out shortlist.xlsx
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
  cached_results/           stored results used by Demo mode
scripts/
  make_sample_files.py      rebuilds the sample PDFs/DOCX from scripts/sample_cv_text/
  build_demo_cache.py       refreshes stored results from Live AI
tests/test_screening.py
```

## 2-minute video outline

Use the **Senior Accountant** sample job. It has the clearest story.

| Time | Show | Say |
|---|---|---|
| 0:00–0:15 | The app, empty | "A small agency gets 50 to 200 CVs per role. Reading them takes a recruiter most of a day. This does the first pass in about a minute." |
| 0:15–0:35 | Step 1 and 2: the job and its checklist | "It turns the job description into a checklist of must-haves and nice-to-haves. The recruiter can change anything here before screening." |
| 0:35–0:50 | Step 3: 8 CVs (PDF, Word, text), click **Screen 8 CVs** | "Here are 8 CVs in mixed formats. One click." |
| 0:50–1:10 | Results table and the metrics row | "Ranked, with a score and a plain-English summary for each candidate. Four to shortlist, two to consider." |
| 1:10–1:30 | Open Meera, then Farhana | "Every point has the line from the CV that supports it, and the tool checks the quote is really there. Farhana is close but has 4.5 years, not 5, and has assisted with month-end close rather than owned it. That's exactly what you'd ask in the interview, so it suggests the questions too." |
| 1:30–1:45 | Open **Keyword filter vs. this screening**, point at Rohan | "A keyword filter put Rohan, a software engineer, above a real accountant because his CV says GST and Tally. This reads what he actually did." |
| 1:45–2:00 | Click **Shortlist (Excel)**, open the file | "The shortlist goes straight into Excel for your client. Names and contact details are hidden from the AI by default." |

Tips: record at 1280×800 or larger, zoom the browser to 110%, and click Screen once before
recording so everything is loaded.

## Limits worth knowing

- It supports a recruiter's judgement; it doesn't replace it. Someone should check each shortlist.
- Scanned image PDFs have no text layer and come through empty. OCR isn't included.
- The name shown is guessed from the first line of the CV, falling back to the file name.
- Before using real candidate CVs with a client, agree how CV data is handled (consent,
  retention, where it is processed). Blind screening reduces what is sent, but the CV text
  itself still goes to the API in Live AI mode.

Built by Santhosh Kumar S, AI/ML engineer.
