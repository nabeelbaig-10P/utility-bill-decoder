# CLAUDE.md: Utility Bill Decoder (10P App Challenge 001)

You are building a complete, submission-ready solution for the 10Pearls App Challenge 001,
"Utility Bill Decoder". The full rules are in `challenge_guide.md` at the repo root.
Read it at the start of every new session. The work plan is `tasks.md`. Work through it in
order and tick each checkbox only when its "Done when" check passes.

## Deadline and priorities

Submissions close **Sunday 6 Dec 2026, 11:59 PM PKT**. Check the clock (`date`) at the start of
each phase and compare it with the time plan in `tasks.md`.

Priorities, in this order:
1. **Correct, deterministic numbers** in `output/level1.csv` and `output/level2.csv`.
2. **A very easy UI** for non-technical and mobile users (see `source/app/CLAUDE.md`).
3. Clean, tested code and a README that someone else can follow on a fresh machine.

Cost and speed are NOT priorities. Use the strongest available vision models. If time runs short,
drop P2 tasks first, then polish. Never trade away P0 correctness.

## Repo layout

```
<repo root>/                     <- Claude Code runs here
├── CLAUDE.md  tasks.md  challenge_guide.md
├── train/bills/                 given: training bill images (no answers)
├── test/bills/                  given: test bill images
├── test/csv/level1.csv          given template: bill_id,json        (json empty)
├── test/csv/level2.csv          given template: bill_id,question_id,question,answer (answer empty)
├── output/                      generated level1.csv, level2.csv (never hand-edited)
├── demo/                        demo.mp4 (optional)
└── source/                      everything we write
    ├── README.md  .env.example  requirements.txt  requirements-dev.txt  pytest.ini
    ├── .streamlit/config.toml
    ├── billdecoder/             pipeline package (has its own CLAUDE.md)
    ├── prompts/                 every LLM prompt, one file each (submitted as "AI API prompts")
    ├── app/                     Streamlit UI (has its own CLAUDE.md)
    ├── eval/                    goldens, eval + stability scripts, reports
    ├── tests/                   pytest, offline, uses the fake LLM backend
    ├── cache/                   on-disk LLM response cache (COMMITTED, makes re-runs identical)
    ├── logs/trajectory.jsonl    every LLM call (submitted as "LLM trajectory")
    └── docs/                    decisions.md, questions.md, data_inventory.md, model_selection.md, ai/
```

## Commands (run from `source/` with the venv active)

| What | Command |
|---|---|
| Install | `python -m venv .venv` → activate → `pip install -r requirements.txt -r requirements-dev.txt` |
| Check setup | `python -m billdecoder.doctor` |
| Start the app | `streamlit run app/streamlit_app.py` |
| Read one bill | `python -m billdecoder.read_one ../train/bills/KESC_0008.png` |
| Ask one question | `python -m billdecoder.ask ../train/bills/KESC_0008.png "How much of my bill is taxes?"` |
| Generate both CSVs | `python -m billdecoder.batch --bills ../test/bills --templates ../test/csv --out ../output` |
| Validate CSVs | `python -m billdecoder.check_submission --templates ../test/csv --out ../output` |
| Unit tests (offline) | `pytest -q` |
| Accuracy eval | `python -m eval.run_eval --split train` |
| Stability eval | `python -m eval.stability --split train --runs 2` |

Keep this table true. If you change a command, update it here and in README.md.

## Challenge rules you must never break

- Both CSVs are produced only by code. Never hand-edit or hand-write any output cell.
- Keep the template's rows, row order, `bill_id`, `question_id` and `question` exactly as given.
  Do not hardcode row counts: the templates are the source of truth. No empty `json` or `answer` cell.
- Level 1: use values as printed. Never recalculate, round or "fix" an amount. Use `null` when a value is
  not printed, blank, under a grey box or unreadable. Never guess. A correct null scores as correct.
- No personal identifiers anywhere (names, addresses, CNIC, account, reference, consumer or meter
  numbers): not in JSON, answers, UI or logs shown in the UI.
- Level 2: English only. Use only what is on the bill, with no outside tariff knowledge. Label estimates
  and say how they were calculated. State the interpretation when a question is ambiguous, or answer
  both readings. Say clearly when the bill doesn't show something.
- Never use ready-made invoice or receipt extraction services (Azure prebuilt-invoice,
  Textract AnalyzeExpense, Mindee or similar).
- README must list every model and service the code uses, and the list must match the code.

## How accuracy and determinism work (do not undo these)

LLM outputs are not bit-for-bit deterministic, and Google's Gemini 3 guide recommends keeping
temperature at its default of 1.0. So determinism here comes from design, not from temperature:

1. **LLMs only read and understand.** Vision models turn the image into printed strings. A router model
   turns a question into an intent. Python does all normalization, arithmetic and answer text for known
   question types.
2. **Two independent readers.** Two different vision models (default: Gemini 3.1 Pro + Claude Opus 5.5)
   extract every bill. Fixed rules in `consensus.py` merge them field by field. A disagreement goes to the
   arithmetic checks, then to a focused blind re-read with zoomed image tiles, then to a majority vote.
   With only one provider key, the same model runs N times (`SELF_CONSISTENCY_RUNS`) and fields are
   majority-voted.
3. **Disk cache for every LLM call**, keyed by provider, model, `PROMPT_VERSION`, task, prompt text,
   image hashes, schema hash, params and run index. The same bill gives the same output on every run.
   The cache is committed, so judges who re-run get identical CSVs. `--no-cache` forces fresh calls.
4. **Bump `PROMPT_VERSION`** (in `billdecoder/prompts.py`) whenever any file in `prompts/` changes.
5. **Checks never overwrite values.** Validation only triggers re-reads and sets each field's status
   (`agreed`, `math_resolved`, `reread_resolved`, `uncertain`, `missing`).
6. **No special cases.** No code or prompt may mention a specific bill_id or file name. Provider hints
   must be general rules about that provider's layout.
7. Use temperature 0 only where the provider's docs allow it for that model. Otherwise leave the default.

## How to work

- Before writing provider SDK code, check the **installed** SDK version's docs: image input, structured
  output, media resolution, thinking or effort settings, temperature support. Don't trust memory for API shapes.
- Use Python 3.12, Pydantic v2 models, type hints everywhere, and small modules with pure functions
  where possible. The UI never calls an LLM directly. It only calls `billdecoder.pipeline`.
- After each task, run `pytest -q` (offline). Fix failures before moving on.
- After any change to a prompt, model or consensus rule, run `python -m eval.run_eval --split train` and add
  one line to `docs/decisions.md` with the date, the change, the accuracy before and after, and why.
- You can view bill images yourself with the Read tool. For small text, crop and upscale with Pillow into
  `/tmp` first, then read the crop.
- Stop and ask the user only for: missing API keys, confirming golden values (T3.1), or anything
  irreversible. Otherwise decide, log the decision in `docs/decisions.md`, and keep going.
- At each milestone (M1–M4 in tasks.md), tell the user in 3–5 lines what works, what doesn't, and what's next.
- Never print, log or commit API keys. `.env` stays out of git and out of the ZIP.

## Definition of done (whole project)

- `pytest -q` passes. `python -m billdecoder.check_submission ...` passes. The latest eval report is in
  `eval/reports/`.
- `output/level1.csv` and `output/level2.csv` were regenerated by the final code with the cache on.
- The app starts with the README commands in a clean venv and covers upload → details → questions →
  generate CSVs. It has been checked at phone width (390 px).
- README, `.env.example`, `docs/ai/` (prompts, trajectory, Claude Code sessions) are complete.
