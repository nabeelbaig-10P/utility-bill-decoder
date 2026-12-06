# Bill Helper: Utility Bill Decoder (10P App Challenge 001)

Reads a K-Electric, LESCO or IESCO electricity bill (photo, scan or screenshot), extracts the billing
details as JSON (Level 1), answers questions about the bill in plain English (Level 2) and shows everything in
a phone-friendly Streamlit app. The same code generates `output/level1.csv` and `output/level2.csv`.

![phone view](docs/ui_screenshots/phone_2_result.png)

**New to this?** Read [`HOW_TO_RUN.md`](HOW_TO_RUN.md): a plain-language step-by-step guide to start the app, add keys and fix common problems.
A demo video of the app is in [`../demo/demo.mp4`](../demo/demo.mp4).

## Runtime

- Python **3.12**
- Dependencies pinned in `requirements.txt` (runtime) and `requirements-dev.txt` (pytest, ruff). Playwright is optional and only needed for `tests/ui_screenshots.py`
  (`pip install playwright && playwright install chromium`, then `python tests/ui_screenshots.py`).

## Setup

macOS / Linux:
```bash
cd source
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env        # then put your real keys in .env
```
Windows (PowerShell):
```powershell
cd source
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
copy .env.example .env
```
Edit `.env`: set `GOOGLE_API_KEY` and `ANTHROPIC_API_KEY` (both recommended, one is enough). Check the setup:
```bash
python -m billdecoder.doctor
```
It prints a tick or cross per key and per model, with a fix hint, and never prints a key.

## Start the app
```bash
cd source
streamlit run app/streamlit_app.py
```
Pages: **My Bill** (upload or tap a sample, see "Pay Rs X by DATE", details, history chart, ask questions),
**Compare Bills** (two bills side by side), **Create Result Files** (for judges), **Help**. English and Urdu (right-to-left) UI. The app starts without keys; the three sample bills (`source/samples/`, copies of
training bills) are served from the committed cache.

**Data layout:** the batch, eval and "Create Result Files" defaults expect the challenge data next to `source/`:
`../train/bills`, `../test/bills` and `../test/csv` (as released by the challenge). The app, the unit tests and the
sample flow do not need them.

## Generate the CSV files
```bash
cd source
python -m billdecoder.batch --bills ../test/bills --templates ../test/csv --out ../output
python -m billdecoder.check_submission --templates ../test/csv --out ../output
```
The templates decide which bills and questions are processed. The batch also writes `output/run_report.md`
(per-bill status, uncertain fields, failed arithmetic checks). `--no-cache` forces fresh model calls.
The same thing is available as a button on the **Create Result Files** page.

Other commands:
```bash
python -m billdecoder.read_one ../train/bills/KESC_0008.png
python -m billdecoder.ask ../train/bills/KESC_0008.png "How much of my bill is taxes?"
pytest -q                                   # offline tests (fake LLM backend, no network)
python -m eval.run_eval --split train       # accuracy against the draft goldens
python -m eval.stability --split train --runs 2   # re-reads with the cache off
```

## AI usage

**Models and APIs used by the solution (exact IDs come from `.env`, defaults in `.env.example`):**

| Role | Model | Service |
|---|---|---|
| Reader A (vision extraction) | `gemini-3.8-flash` | Google Gemini API (`google-genai`) |
| Reader B (vision extraction, independent second reader) | `claude-opus-5-5` | Anthropic API (`anthropic`) |
| Question router (maps unfamiliar wording to a known intent) | `claude-sonnet-5-5` | Anthropic API |
| Free-form fallback answerer (questions that match no known intent, app only) | `claude-opus-5-5` (`FALLBACK_QA_MODEL`) | Anthropic API |

The fallback answerer receives only the extracted values (no image), may use a safe calculator, and every number in its answer must come
from the bill or a calculator result; otherwise it returns a safe summary instead. The 12 challenge questions never reach it.

If only one provider key is present, the same reader runs `SELF_CONSISTENCY_RUNS` times and fields are majority-voted.

**Development probes (not part of the solution):** while choosing models I briefly called other models to test
availability and speed (Gemini 3.1 Pro preview, 3.5 / 3.7 flash, 3.1 flash-lite, Gemini 4 argon / carbon / neon / hydrogen,
and Claude Fable 5.2). These calls appear in `logs/trajectory.jsonl` with task names `doctor`, `timing` and `schema_probe`,
plus a train-set bake-off with `gemini-4-hydrogen` (see `docs/model_selection.md`). The code's defaults and every
submitted result use only the three models in the table above.

**OCR:** none. **Ready-made invoice extraction services:** none (not allowed by the rules).

**AI coding tools used to write the code:** Claude Code (Claude Sonnet 5.5 and Claude subagents), with
the planning files `CLAUDE.md` and `tasks.md` prepared with Claude chat. Prompts and transcripts are in
`docs/ai/`; the prompts sent to the models are in `prompts/`; every model call is logged in `logs/trajectory.jsonl`.

## How accuracy and determinism work

Models are not bit-for-bit deterministic, so determinism comes from the design:

1. **Models only read.** Vision models turn the image into printed strings. A router model turns a question
   into an intent. Python does all normalisation, arithmetic and answer text for known question types.
2. **Two independent readers** (Gemini and Claude) read every bill (full image plus three zoomed tiles). Fixed rules
   in `billdecoder/consensus.py` merge them field by field: equal values are accepted; a disagreement goes to the
   arithmetic checks, then to a focused blind re-read, then to a majority vote; a tie keeps the primary value and
   marks it "uncertain" (the UI shows "Please check").
3. **Disk cache** for every model call, keyed by provider, model, `PROMPT_VERSION`, task, prompt, image hashes,
   schema, parameters and run index. It is **committed** (`cache/`), so re-running the batch gives byte-identical CSVs.
   Bump `PROMPT_VERSION` in `billdecoder/prompts.py` when any file in `prompts/` changes.
4. **Checks never overwrite values.** Arithmetic checks only trigger re-reads and set field status.
5. No code or prompt mentions a specific bill. Values are used as printed; missing, hidden or unreadable values are `null`.
6. No personal identifiers: the schemas have no field for them and answers are scrubbed (`billdecoder/pii.py`).

```
image -> prepare + zoom tiles -> reader A || reader B -> normalise -> consensus (agree / math / blind re-read / vote)
      -> checks (report only) -> Level 1 JSON -> facts (Python) -> question router -> handler -> answer text
```

## Key design decisions
See `docs/decisions.md` (dated log with accuracy before and after each change) and `docs/model_selection.md`.
Notable: the extraction schema sent to the models has no nullable fields (Anthropic limits union types), subsidy lines
are always recorded as negative, history years are inferred from the bill month when a chart prints only month names,
and for bills with several meter rows the first row gives the readings while the printed month total gives the units.

## The cache
`cache/` holds every model response used for the submitted CSVs and the sample bills, so judges re-running the batch
or the app need no API key for those bills. Use `--no-cache` (or untick "Use saved readings" in the app) to read
bills fresh. A new bill needs a key.

## Known limitations
- Heavily damaged, very blurry or cropped photos may give `null` fields.
- Unseen layouts depend on the models; arithmetic mismatches printed on the bill itself show up as failed checks in `output/run_report.md`.
- Estimates (Q10-Q12 and the app's what-if questions) use only the bill's own numbers: no tariff slabs, no seasonality.
- Questions outside the known intents are answered by a number-grounded LLM fallback; if it cannot ground its numbers it returns a bill summary instead.
- Urdu UI strings are machine-written and should be reviewed by a native speaker. Answers are always English.
- The goldens in `eval/goldens/train/` are written by the developer's AI reading and are marked `_verified: false`.

## Demo
The recorded demo (under 3 minutes: start the app, upload a bill, see the details, ask questions, create both CSV files) is `demo/demo.mp4`.
