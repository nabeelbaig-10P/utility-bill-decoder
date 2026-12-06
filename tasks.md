# tasks.md: Utility Bill Decoder build plan

**For Claude Code.** Read `CLAUDE.md` and `challenge_guide.md` first. Work top to bottom. Each task has an
ID, a priority (**P0** must ship, **P1** should ship, **P2** stretch), steps, and a **Done when** check.
Tick `[x]` only when the Done-when check passes. Don't start a P2 task until every P0 and P1 task is done.
At each milestone (M1–M4), give the user a short status.

Starting prompt the user gives you:
> Read CLAUDE.md, challenge_guide.md and tasks.md. Then start Phase 0 and keep going task by task.
> Ask me only for API keys and for checking golden values.

---

## Time plan (PKT, Sunday 6 Dec 2026)

| Finish by | Milestone |
|---|---|
| 15:45 | Phase 0 and Phase 1 done |
| 18:00 | Phase 2 and Phase 3 done: extraction measured against train goldens |
| 19:15 | Phase 4 done: questions answered |
| 19:45 | **M1**: both CSVs generated for the test bills, checker passes → user submits version 1 |
| 22:00 | **M2**: Phase 6 UI done and checked at phone width |
| 22:50 | **M3**: README, docs, final CSV run, package → user submits version 2 |
| 23:20 | **M4**: demo video recorded → final submission (deadline 23:59) |

Phase 6 (UI) depends only on the `pipeline` API and the fake backend. If the user runs a second Claude Code
session, it can build Phase 6 in parallel from 16:00, using the sample bills and the cache.

If you're more than 30 minutes behind at a milestone, cut remaining P2 tasks, then shorten P1 UI polish.
Never cut P0.

---

## Phase 0: Setup and understanding

### [x] T0.1 Create the project skeleton (P0)
- Create the `source/` layout from CLAUDE.md, with empty `__init__.py` files and
  `source/docs/decisions.md` (header: date | change | eval before → after | why).
- `.gitignore`: `.env`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `dist/`, `*.zip`, `/tmp`.
  Do **not** ignore `source/cache/` or `source/logs/`. They're part of the submission.
- `source/pytest.ini`: `testpaths = tests`, `addopts = -q`, set env `LLM_BACKEND=fake` for tests
  (use a `conftest.py` fixture if pytest.ini can't set env vars).
- **Done when:** `cd source && python -c "import billdecoder, app"` works and `pytest -q` runs (0 tests is fine).

### [x] T0.2 Install and pin dependencies (P0)
- Python 3.12 venv. Direct runtime dependencies: `google-genai`, `anthropic`, `pydantic` (v2), `pillow`,
  `pillow-heif` (iPhone HEIC photos), `tenacity`, `python-dotenv`, `pyyaml`, `streamlit`, `altair`,
  `pandas`. Dev: `pytest`, `ruff`.
- Pin exact installed versions (`package==x.y.z`) in `requirements.txt` / `requirements-dev.txt`.
  Pin only direct dependencies, not the whole `pip freeze`.
- **Done when:** a fresh venv installs from both files without errors and `streamlit --version` runs.

### [x] T0.3 Data inventory (P0)
- List every file in `train/bills/` and `test/bills/`. Read both CSV templates. Check that every row's
  `bill_id` has an image (`bill_id` = file name without extension; `KESC_*` → provider `KE`) and that every
  image appears in the templates. Report counts. The guide says 10 test bills, but the folder may hold
  more. **The templates decide what gets processed.**
- Look at every training bill yourself (Read tool; crop and zoom into `/tmp` for small text). For each
  provider, write down where each Level 1 field sits, section names, which parts are in Urdu, grey boxes,
  the format of the consumption history, printed percentages, multiple late-payment amounts, and anything
  unusual.
- Save `source/docs/data_inventory.md`: one table row per bill (bill_id, split, provider, file type,
  pixel size, rotation or tilt, notes), then a "Layout notes" section per provider (KE, LESCO, IESCO).
- **Done when:** every image and template row is accounted for, and layout notes exist for all three providers.

### [x] T0.4 Question catalogue (P0)
- From `test/csv/level2.csv`, list the unique `(question_id, question)` pairs (expect Q1–Q12).
- For each question write: what it means in plain words; possible ambiguities and how we'll handle
  them (pick one reading and say so, or answer both); fields needed; exact or estimate; the intent
  name (see T4.2).
- Save `source/docs/questions.md`.
- **Done when:** every unique question has an intent, its data needs and an ambiguity note.

### [ ] T0.5 Keys and the doctor command (P0)
- Write `source/.env.example` (see T8.2). Ask the user to create `source/.env` with `GOOGLE_API_KEY`
  and `ANTHROPIC_API_KEY`. Both are recommended; one is enough to run.
- Write `python -m billdecoder.doctor`. It loads config, reports which keys are present (never prints
  them), makes one tiny text call to each configured model, and prints a friendly ✓/✗ line per check
  with a fix hint. It exits non-zero if no provider works.
- **Done when:** doctor reports the user's providers correctly. If a key is missing, it says which one
  and how to add it.

---

## Phase 1: Foundation

### [x] T1.1 `config.py` and `errors.py` (P0)
- `config.py`: one frozen settings object loaded from env and `.env` (python-dotenv). It must not import
  Streamlit. On Streamlit Cloud, `app/streamlit_app.py` copies `st.secrets` into `os.environ` before the
  pipeline loads. Include repo-root-relative default paths, model specs
  written as `provider:model`, cache on/off, backend `live|fake`, `SELF_CONSISTENCY_RUNS`,
  `GEMINI_MEDIA_RESOLUTION`, `MAX_PARALLEL_BILLS`. Validate on load.
- `errors.py`: a base `BillDecoderError(user_message, tech_detail)`, with subclasses `ImageUnreadable`,
  `ImageTooSmall`, `NotAnElectricityBill`, `MissingApiKey`, `ModelError`, `RateLimited`, `ModelTimeout`.
  `user_message` is plain English that a non-technical person understands (copy in Appendix C).
- **Done when:** unit tests cover config parsing (bad model spec → clear error) and each error has a user message.

### [ ] T1.2 LLM layer `billdecoder/llm/` (P0)
- `base.py`: `ModelSpec(provider, model)`, and
  `LLMClient.generate_json(task, prompt, images, json_schema, spec, run_index=0) -> dict` plus a
  `generate_with_tools(...)` used only by the fallback answerer.
- `gemini.py` (google-genai): images as inline parts with `media_resolution` set to high (check
  whether `ultra_high` per image part is available and better, and let the eval decide). Use JSON-schema
  structured output. Leave thinking at the default (high) and temperature at the default.
- `anthropic_.py`: images as base64 blocks, structured JSON output (`output_config.format` JSON
  schema, or strict tool use, whichever the installed SDK supports for the model). Use the highest
  reasoning or effort setting that works with structured output (check the docs). Check the maximum image
  size and resolution, and downscale only to that limit.
- `cache.py`: content-addressed JSON files in `source/cache/llm/<first2>/<sha256>.json`. The key covers
  provider, model, PROMPT_VERSION, task, prompt text, image sha256s, schema hash, params and run_index.
  Writes are atomic (temp file + rename).
- `trajectory.py`: append one JSON line per call (hit or miss) to `source/logs/trajectory.jsonl` with ts,
  task, provider, model, prompt_version, prompt file names, image sha256s (never image bytes),
  response, token usage, latency_ms, cache_hit, error. Thread-safe.
- `fake.py`: `LLM_BACKEND=fake` serves only from the cache and from `tests/fixtures/llm/`, and raises a
  clear error if a response is missing. Tests never touch the network.
- Retries with tenacity: exponential backoff on 429, 5xx and timeouts, up to 4 attempts, then raise `ModelError`/`RateLimited`.
- `billdecoder/prompts.py`: loads prompt files from `source/prompts/` and holds `PROMPT_VERSION`.
- **Done when:** tests show a cache hit returns the identical dict, a trajectory line is written per call,
  the fake backend raises on a miss, and a live smoke call works through `doctor`.

### [ ] T1.3 Image handling `imaging.py` (P0)
- `prepare(image_bytes, filename) -> PreparedImage`: open png/jpg/jpeg/webp/heic, apply EXIF
  transpose, convert to RGB, compute the sha256 of the original bytes (the bill's identity), and re-encode
  as high-quality PNG for the models.
- Reject unreadable files (`ImageUnreadable`) and images whose short side is under 500 px (`ImageTooSmall`).
- `zoom_tiles(img)`: 3 horizontal bands (top, middle, bottom) with 15% overlap, each upscaled so its
  width is at least 1600 px. Make the tile layout configurable so the eval can try a 2×3 grid.
- Don't deskew or binarize. Vision models handle tilt better than naive preprocessing.
- **Done when:** tests cover an EXIF-rotated JPEG, a corrupt file, a tiny image, and the tile count and overlap.

### [ ] T1.4 Schemas `schema.py` (P0)
- `Printed`: `{raw: str | None, value: number | str | None}`, where raw is the text as printed.
- `LineItem`: `label_as_printed`, `section_as_printed`, `type` (enum from guide 5.4), `amount: Printed`.
- `HistoryRow`: `month_raw`, `month` (YYYY-MM), `units`, `bill_amount`, `payment` (all optional).
- `ExtendedBill` (internal, richer than Level 1): `is_electricity_bill`, `provider`,
  `provider_evidence`, every Level 1 scalar as `Printed`, `charges[]`, `taxes[]`, `history[]` (oldest
  to newest, as printed), `printed_percentages[]` (label + percent, e.g. energy 83.39 / taxes 16.61),
  `meter_multiplier`, `rate_lines[]` (any printed per-unit rates or slab rows),
  `late_payment_lines[]` (every after-due-date amount and its date), `other_printed_amounts[]`,
  `unreadable_fields[]`, `image_quality` (good | fair | poor), `notes_for_reader`.
- **No PII fields at all.** The model is told to ignore them, and the schema has nowhere to put them.
- `Level1`: exactly the 18 keys from guide 5.1, in that order.
- `FieldStatus` per Level 1 field: `agreed | math_resolved | reread_resolved | uncertain | missing`.
- `BillResult`: extended bill, level1 dict, field_status map, validation report, warnings, models used,
  timings, cache hits, image sha.
- **Done when:** JSON schemas generate for both providers' structured-output modes. Both providers
  accept the same schema, or a documented transform makes them accept it.

### [ ] T1.5 Normalization `normalize.py` (P0)
- Amounts: strip `Rs`, `Rs.`, `PKR`, `/-`, commas and spaces. A `CR` suffix, a leading or trailing minus,
  or parentheses means negative. Convert Urdu/Arabic-Indic digits (۰–۹, ٠–٩) to ASCII. `-`, blank and `N/A`
  become null. Return an int if printed without decimals, a float if printed with decimals
  (`3,430.24` → 3430.24, `19,964` → 19964). **Never round.**
- Dates: accept `22-SEP-26`, `22 Sep 2026`, `22/09/2026`, `22.09.26`, `2026-09-22`, `22nd Sep 2026`, and
  Urdu month names if seen. Output `YYYY-MM-DD`. Bill month: `SEP 26`, `Sep-2026`, `09/2026` →
  `YYYY-MM`. Two-digit years → 20YY. Ambiguous numeric dates → DD/MM (Pakistan).
- Readings and units: same number rules. Sanctioned load: `3 kW`, `3.0KW`, `5` → number.
- Tariff: keep exactly as printed, trimming only outer whitespace.
- **Done when:** at least 40 parametrized unit tests pass, including every example in guide 5.2.

---

## Phase 2: Extraction (Level 1)

### [ ] T2.1 Extraction prompt `prompts/extract.md` (P0)
Structure:
1. Role and goal: read an electricity bill image and fill the schema with values **exactly as printed**.
2. Hard rules: copy amounts as printed into `raw` (keep `CR`, signs, commas). Use null for blank, grey-boxed or
   unreadable values, and list those fields in `unreadable_fields`. Never guess. Never output names, addresses,
   CNIC, or account, reference, consumer or meter numbers. Classify a line by the **section it is printed in**,
   not by its name. Skip blank and zero lines. Keep duplicate types as separate entries. If only a combined tax
   amount is printed, `taxes = []` and the amount goes in `total_taxes`.
3. Field guide: the guide's 5.3 and 5.4 tables, verbatim.
4. Provider sections (from T2.2): "If the bill is KE…", "If LESCO…", "If IESCO…".
5. The worked example from the guide (KESC_0008 fields known from the guide) as a short sample.
6. Self-check before answering: re-read every amount digit by digit. Confirm the units and the readings.
   Confirm that the charges and taxes you listed are all the lines in those sections.
- The model returns raw strings, and Python normalizes them (T1.5). Ask for `value` too, but the code
  recomputes it from `raw` and logs any mismatch as a warning.
- **Done when:** the prompt file exists, loads through `prompts.py`, and is under ~2,500 words.

### [ ] T2.2 Provider hint files `prompts/providers/{ke,lesco,iesco}.md` (P0)
Write these from your T0.3 notes. Each file is a short list of **general layout rules** for that provider, with
no bill-specific values. Starting hypotheses to confirm or delete against the train images:
- **LESCO/IESCO (WAPDA/PITC format):** header has TARIFF (e.g. `A-1a(01)`), LOAD/S.LOAD, BILL MONTH,
  READING DATE, ISSUE DATE, DUE DATE. The meter table has PREVIOUS/PRESENT readings, MF and UNITS. Charges
  include COST OF ELECTRICITY / "Variable Upto … Units", FC SURCHARGE, QTR TARIFF ADJ, FUEL PRICE
  ADJUSTMENT, METER/SERVICE RENT and subsidy or relief lines. There's a GOVT CHARGES block (ELECTRICITY DUTY,
  TV FEE, GST, INCOME TAX, EXTRA TAX, FURTHER TAX, plus GST/ED/IT on FPA). CURRENT BILL, ARREAR/AGE,
  PAYABLE WITHIN DUE DATE, L.P. SURCHARGE and PAYABLE AFTER DUE DATE (several after-date amounts may
  appear: use the highest). There's a 12-month history table (MONTH, UNITS, BILL, PAYMENT).
- **KE:** tariff like `A1-R`, sanctioned load in kW, energy charges, FCA (= fpa), quarterly or uniform
  adjustment, meter rent, electricity duty, sales tax, income tax, KE MUCT (KMC) (= municipal_tax), TV fee.
  There's a printed percentage split (energy % vs taxes %), a consumption history chart or table, the amount
  payable within the due date and the amount after it.
- **Done when:** each file has only rules you confirmed on the images, plus a "seen variations" list.

### [ ] T2.3 Extractor `extract.py` (P0)
- `extract_once(prepared, spec, run_index) -> ExtendedBill`: send the full image plus the 3 zoom tiles
  (label them in the prompt: "Image 1 = full bill; Images 2–4 = zoomed top/middle/bottom"), using the
  extraction prompt and schema. Validate with Pydantic. On a schema failure, retry once with the
  validation error attached.
- `extract_candidates(prepared)`: run extractor A and extractor B **in parallel**. With one provider, run
  the same model `SELF_CONSISTENCY_RUNS` times with different run_index values.
- If either reader says `is_electricity_bill=false` and the other agrees, raise `NotAnElectricityBill`.
- **Done when:** `python -m billdecoder.read_one <train bill>` prints both candidates and the time taken.

### [ ] T2.4 Validation checks `validate.py` (P0)
Soft checks. Each returns `{name, passed, detail, fields}` and **never changes values**:
- `current_reading − previous_reading == units_consumed` (also try × meter_multiplier; skip if any is null)
- `sum(charges) == total_charges` (tolerance ±1 PKR for rounding on the printed bill)
- `sum(taxes) == total_taxes` (±1)
- `total_charges + total_taxes == current_bill` (±1)
- `current_bill + arrears == payable_within_due_date` (±1; also try without arrears)
- `payable_after_due_date >= payable_within_due_date`
- `issue_date <= due_date`, `reading_date <= issue_date`, and `bill_month` is consistent with the dates
- history months are consecutive; printed percentages add up to about 100
- **Done when:** unit tests cover pass, fail and skip for every check.

### [ ] T2.5 Consensus and focused re-read `consensus.py` (P0)
Deterministic merge of the candidates, field by field:
1. Equal after normalization → take it, status `agreed`.
2. Different → if exactly one candidate passes the related checks from T2.4 → `math_resolved`.
3. Still open → **focused blind re-read** (`prompts/reread.md`) of only the disputed fields. Both models
   get the full image plus zoom tiles, and **are not shown the earlier candidates**. Take the majority over all
   readings → `reread_resolved`.
4. Still tied → the primary model's latest reading, status `uncertain`. The UI flags it as "please check".
- `charges`, `taxes` and `history` are compared as ordered sequences of `(type, value)` /
  `(month, units)`. On a mismatch, prefer the sequence whose sum matches the printed total. Otherwise re-read
  the whole section.
- Null vs value: if one reader says null and the other reads a value, re-read. If the re-read also finds the
  value, keep it. Otherwise null.
- The output order is always the primary model's printed order.
- **Done when:** unit tests with synthetic candidates cover every branch, and the merge is a pure function
  (the same inputs always give the same output).

### [ ] T2.6 Level 1 projection `level1.py` (P0)
- `project(bill) -> dict` with exactly the 18 keys in guide order. Charge and tax entries are `{type, amount}`
  only. Numbers stay numbers. Values are null when unavailable. Lists are `[]` when empty.
- `to_csv_cell(d)`: `json.dumps(d, ensure_ascii=False, separators=(",", ":"))` on one line.
- **Done when:** tests check key order, types, a null case, an empty-list case, and a CR → negative case.

### [ ] T2.7 Pipeline entry `pipeline.read_bill` (P0)
- `read_bill(image_bytes, filename, *, use_cache=True, progress=None) -> BillResult`, where
  `progress(step_key, message, fraction)` drives the UI status text. Steps: `opening`, `reading`,
  `double_checking`, `rereading` (only if needed), `finishing`.
- Wrap every error in a `BillDecoderError` with a user message.
- Also add `python -m billdecoder.read_one <path>`, which prints the Level 1 JSON, field statuses and failed checks.
- **Done when:** `read_one` works on all train bills and the second run is served fully from cache (under 1 s).

---

## Phase 3: Training (goldens, eval, model choice)

There is no model training here. "Training" means building verified expected answers for the train bills,
measuring the pipeline against them, and improving prompts, consensus and normalization until the numbers are right.

### [ ] T3.1 Golden files for the train bills (P0)
- For each train bill, write `source/eval/goldens/train/<bill_id>.json`: the Level 1 JSON plus `history`
  and `printed_percentages`, written **by you reading the image carefully** (crop and zoom every region).
  Do not run the pipeline to make goldens.
- Add `"_verified": false` and a `"_notes"` list for anything you weren't sure of.
- Then **ask the user to verify** them. Show one compact table per bill (field → value) and the list of
  values you weren't sure about. Set `_verified: true` only after the user confirms. Until then, the eval reports
  the file as unverified.
- Note: you are also a Claude model, so your reading can share mistakes with extractor B. User verification matters.
- **Done when:** all train goldens exist and the user has been asked to verify them.

### [ ] T3.2 Facts from the guide as fixed tests (P0)
These come from the guide's KESC_0008 examples. They're fixed truths, so put them in `tests/test_guide_facts.py`:
- provider `KE`, tariff `A1-R`, sanctioned_load_kw `3`
- taxes: sales tax (gst) 520.21, electricity duty 29.41, MUCT (KMC) (municipal_tax) 20.00 → sum 569.62
- current_bill 3430.24. Printed split: 83.39% energy charges, 16.61% taxes
- current month 151 units. 12 previous months in history, of which July 2025 = 239 and August 2025 = 203
  are the only months above 200
- 3430.24 − 569.62 = 2860.62 (expect total_charges = 2860.62 **if it is printed**, so confirm on the image)
- **Done when:** these tests pass against the cached pipeline output for KESC_0008.

### [ ] T3.3 Eval runner `eval/run_eval.py` (P0)
- Runs the pipeline on a split (cache on by default, `--no-cache` optional) and compares against the goldens.
- Scoring per Level 1 field: exact match after normalization. Lists must match as multisets of
  `(type, amount)`. Correct null = correct.
- Report: overall field accuracy, accuracy per field, per bill and per provider, a list of every mismatch
  (field, expected, got, field_status), how many fields were `uncertain`, and calibration (how often
  `agreed` fields were right versus `uncertain` ones).
- Save `eval/reports/<timestamp>_<split>.md` and `.json`, and print a short summary.
- **Done when:** the eval runs on all train bills and writes a report.

### [ ] T3.4 Stability check `eval/stability.py` (P1)
- Runs the pipeline N times **with the cache off** (N = 2 by default) and reports the share of Level 1 fields
  that are identical across runs, overall and per field.
- Target: at least 98% identical after consensus. If it's lower, find the unstable fields and fix them with
  better prompt rules, tiles or consensus, not with special cases.
- **Done when:** a stability report is saved and the result is in `docs/decisions.md`.

### [ ] T3.5 Model bake-off (P1)
- Candidates (only those the user's keys can reach): `google:gemini-3.1-pro-preview`,
  `google:gemini-4-argon` (its rollout is limited, so try it), `google:gemini-3.8-flash`,
  `anthropic:claude-opus-5-5`, `anthropic:claude-sonnet-5-5`.
- Run each single model, then the best pairs as A+B, on the train goldens. Pick the pair with the highest
  field accuracy. Break ties by the fewest wrong `agreed` fields. **Ignore cost and speed.**
- Save `docs/model_selection.md` (table + choice) and update `.env.example` defaults.
- **Done when:** the chosen A, B and router models are set as defaults, with the evidence written down.

### [ ] T3.6 Improve loop (P0, repeat while time allows, until 18:00)
- Use the mismatch list to fix one class of error per iteration: a prompt rule, provider hint,
  normalization rule, tile layout or consensus rule. Bump `PROMPT_VERSION` when prompts change. Re-run the
  eval. Log each iteration in `docs/decisions.md`.
- **Never** add a rule that names a bill or a value seen in one bill. Every rule must make sense for an unseen bill.
- **Done when:** train field accuracy has stopped improving or the time box (18:00) is used up, and the last report is saved.

---

## Phase 4: Questions (Level 2)

### [ ] T4.1 Derived facts `facts.py` (P0)
A pure function `compute(bill) -> Facts`. Every derived number is calculated here in Python, with the
steps recorded for the "how we worked this out" text:
- tax total (printed, or the sum of lines if not printed, and say which), tax share % of current_bill,
  charges share %, the largest charge and largest tax
- late payment extra = after − within, and % increase
- reading difference vs printed units, with the multiplier
- history: count, average (12 previous months; also including the current month), max and min with their
  months, months above or below any threshold (as a function), month-over-month change, the same month last
  year if present
- average cost per unit = current_bill / units and energy charges / units (both marked as estimates)
- days from issue date to due date, and days from reading date to due date
- printed percentages as printed
- **Done when:** unit tests on a fixture bill check every fact, including null inputs (fact = None with a reason).

### [ ] T4.2 Intents and handlers `qa/handlers.py` (P0)
- Define an `Intent` enum that covers **every question in docs/questions.md** and the common free-form
  questions. Starting set (adjust to the real 12): `amount_to_pay`, `due_date`, `late_payment`,
  `units_used`, `meter_reading_check`, `tax_total_and_share`, `charge_breakdown`, `specific_line`
  (param: type or label), `history_count_threshold` (params: threshold, above|below), `history_average`
  (params: months, include_current), `history_extremes`, `compare_previous_month`,
  `compare_same_month_last_year`, `cost_per_unit`, `estimate_cost_for_units` (param: units),
  `estimate_savings` (param: units or percent), `arrears_explained`, `tariff_and_load_explained`,
  `bill_summary`, `why_bill_high`, `other`.
- Each handler is a pure `(bill, facts, params) -> AnswerData` with fields: `answer_kind`
  (exact | estimate | not_available | partial), the key numbers, `interpretation` (when ambiguous),
  `steps[]`, `missing[]` and `fields_used[]`.
- Estimates use only this bill's numbers (for example, the average rate on this bill × units). Say that
  slab or tariff changes aren't taken into account unless the bill prints the rates.
- Ambiguity: when the "include current month?" style readings give different answers, give both. When they
  give the same answer, say so (as the guide's sample does).
- **Done when:** every intent has a handler with tests, including a missing-data test.

### [ ] T4.3 Answer templates `qa/templates.py` (P0)
- Turn `AnswerData` into English, deterministically. Style (matches the guide's samples):
  sentence 1 is the direct answer. Then the supporting numbers. Then the breakdown or notes. Then the
  interpretation, if any. 1–4 sentences, plain words.
- Formats: money `PKR 3,430.24` (keep printed decimals; computed values to 2 dp); units `151 units`;
  percent to 1 dp (`about 16.6%`), and also quote a printed percentage if the bill shows one; dates `22 Sep 2026`;
  months `July 2025`.
- Estimates start with "Estimate:" and give the method in one clause. Missing data: "Your bill doesn't show
  the …, so I can't …", plus whatever related information the bill does show.
- Run `pii.scrub()` on every answer (removes CNIC patterns, 10+ digit runs and anything labeled reference/account).
- **Done when:** a snapshot test for each intent shows stable text, and the guide's two sample answers
  are reproduced in substance for KESC_0008 (same numbers, same structure).

### [ ] T4.4 Question routing `qa/router.py` + `qa/registry.yaml` (P0)
- Step 1, registry: normalize the question text (lowercase, collapse whitespace, strip punctuation). If it
  matches an entry in `registry.yaml` → `(intent, params)`. The registry maps **question wording to a calculation
  type, never to an answer**. Seed it with the 12 template questions from docs/questions.md.
- Step 2, LLM router (`prompts/router.md`, ROUTER_MODEL, structured output: `intent` enum + typed params
  + `confidence`), cached by normalized text. Include few-shot examples of paraphrases. Use temperature 0 if the
  model allows it.
- Step 3: if `intent == other` or confidence is low → fallback (T4.5).
- **Done when:** tests show all 12 template questions route to their intended handler, and 20 paraphrases
  (write them) route correctly through the cached router.

### [ ] T4.5 Fallback answerer `qa/fallback.py` (P1)
- For `other` intents in the app: the LLM gets the ExtendedBill JSON, the Facts, the image and the answer
  rules from guide 6.1 (`prompts/fallback_answer.md`). It has one tool, `calculate(expression)`, which
  evaluates arithmetic safely with Python `ast`, plus `+ - * / ( ) round abs min max sum`, nothing else.
  Cap the tool loop at 5 steps.
- **Number grounding:** every number in the final answer must come from the bill, the Facts or a
  calculator result (with format tolerance). If not, retry once with feedback. If it still fails, return a safe
  answer: "I can't answer that reliably from this bill. Here is what the bill shows: …"
- Refuse politely if a question is not about the bill, or if it asks for personal identifiers.
- **Done when:** tests with the fake backend cover a grounded answer, an ungrounded-number retry and an off-topic question.

### [ ] T4.6 Pipeline entry `pipeline.answer_question` (P0)
- `answer_question(result, question, *, use_cache=True) -> Answer` with `text`, `answer_kind`, `steps`,
  `fields_used`, `intent`, `source` (`registry` | `router` | `fallback`).
- Also add `python -m billdecoder.ask <image> "<question>"`.
- **Done when:** all 12 template questions are answered for every train bill, and you've reviewed the answers
  yourself against the images and fixed anything wrong.

---

## Phase 5: Batch and CSVs (M1)

### [ ] T5.1 Batch runner `batch.py` (P0)
- Read both templates with the `csv` module, keeping the row order. Find each image by `bill_id` (any of
  png/jpg/jpeg/webp/heic). Process bills in parallel (`MAX_PARALLEL_BILLS`), each bill isolated with try/except.
- Level 1: one JSON cell per row. Level 2: compute the answer for each `(bill_id, question)`.
- If a bill fails completely: write the Level 1 JSON with all 18 keys null/[] and the answer
  "I couldn't read this bill image, so I can't answer this question." Never leave a cell empty. Log the error.
- Write UTF-8 with `csv.writer` (default quoting doubles inner quotes). Keep the header and columns exactly as given.
- Print a per-bill summary (status, uncertain fields, failed checks, time, cache hits) and save it as
  `output/run_report.md` (a helper file, allowed alongside the CSVs; delete it if you're unsure).
- **Done when:** the run produces both files, and a second run with the cache gives byte-identical CSVs
  (check with sha256).

### [ ] T5.2 Submission checker `check_submission.py` (P0)
Checks, each with a clear ✓/✗ line:
- same row count, same order, identical `bill_id`/`question_id`/`question` as the templates, same headers
- no empty `json` or `answer` cell; every JSON parses; all 18 keys present in order; types valid
  (numbers not strings, dates in the right format, enums valid)
- each JSON cell is on one line; the file is UTF-8; it re-reads cleanly with `csv.reader`
- PII scan: no CNIC patterns, no 10+ digit runs, no "consumer/reference/account no" in any cell
- answers are English (no Urdu script) and not boilerplate-only
- **Done when:** the checker passes on the generated output and fails on 3 deliberately broken temp copies (tests).

### [ ] T5.3 Run on the test bills → M1 (P0)
- Run the batch on the test bills, then the checker. Open each test bill image and spot-check its Level 1 JSON
  and 3–4 answers. Fix systematic errors in code or prompts (never in the CSV), then re-run.
- Tell the user: "M1 reached. output/ is ready. Please submit version 1 now," plus the count of
  uncertain fields.
- **Done when:** the checker passes and the user has been told to submit version 1.

---

## Phase 6: UI/UX (the main showcase; follow `source/app/CLAUDE.md`)

Audience: a non-technical person, often on a phone, maybe not confident in English. Every screen gives
one clear next step, uses plain words, has a tooltip on anything unfamiliar, and has a placeholder example in
every input. The UI only calls `billdecoder.pipeline`.

### [ ] T6.1 App shell, theme and navigation (P0)
- `app/streamlit_app.py`: `st.set_page_config(page_title="Bill Helper", page_icon="⚡", layout="centered",
  initial_sidebar_state="collapsed")`. Use `st.navigation` with pages: **My Bill** (default),
  **Compare Bills** (T7.1, hidden until built), **Create Result Files** (in a "For judges" section),
  **Help**.
- `.streamlit/config.toml`: a light theme with a high-contrast primary color (e.g. deep teal `#0F766E`),
  white background, dark text (`#111827`).
- `app/theme.css`, injected once: body text 17–18 px, buttons at least 48 px tall with 16–18 px labels, rounded
  cards, comfortable spacing, nothing horizontally scrollable on a 390 px screen. Load an Urdu web font
  (Noto Nastaliq Urdu) for the Urdu mode, with a local fallback.
- A language switch at the top right (segmented control: `English | اردو`). Its choice is stored in session state.
- **Done when:** the app starts, all pages open, and nothing overflows at 390 px width.

### [ ] T6.2 Copy deck, i18n and glossary (P0)
- `app/i18n.py`: every visible string lives here with `en` and `ur` keys. No hardcoded UI text in pages.
  Urdu renders right-to-left inside `<div dir="rtl">`. **Level 2 answers stay in English** (a challenge rule).
  In Urdu mode, show a small note: "جوابات انگریزی میں ہیں" (answers are in English).
- `app/glossary.py`: a plain-language explanation (en + ur, one or two short sentences each) for every charge and
  tax type in guide 5.4, and for common printed labels: FPA/FCA, QTA, PHL surcharge, F.C surcharge,
  meter rent, ED, GST, income tax, extra tax, further tax, TV fee, MUCT/KMC, arrears, sanctioned load,
  tariff A-1, units/kWh, LP surcharge, subsidy, net metering. Match on type first, then on label keywords.
- `app/format.py`: `Rs 3,430.24` in the UI (keep printed decimals), dates like `22 Sep 2026`, units `151 units`.
  Null → "Not shown on bill" with a tooltip: "This is blank, hidden or unreadable on your bill."
- **Done when:** a simple heuristic test (an AST scan of `app/pages` and `app/components` for English
  sentence literals) finds no UI text outside i18n, and every glossary entry has both languages.

### [ ] T6.3 Upload screen (P0)
- A hero title and a one-line promise: "Understand your electricity bill in plain words." /
  "اپنا بجلی کا بل آسان الفاظ میں سمجھیں". Below it: "Works with K-Electric, LESCO and IESCO bills."
- One large card, "Add your bill photo", with `st.file_uploader` (png, jpg, jpeg, webp, heic). Tooltip: "Take a
  clear photo of the whole bill, or choose a screenshot." On phones this opens the camera or gallery.
- A secondary toggle, "Use my camera instead" → `st.camera_input`, hidden by default so nobody gets an
  unexpected camera permission prompt.
- "No bill handy? Try a sample" → buttons for 2–3 train bills (served from the cache, so they're instant). These
  are also used by the UI tests and the demo.
- An expander, "Tips for a clear photo", with 3 icon rows: lay the bill flat · use bright light, no shadow ·
  get all four corners in.
- After upload, show a thumbnail of the bill (tap opens a larger view via `st.dialog`) and start reading
  automatically. No extra button press.
- A privacy line in small text: "Your photo is sent to AI services to read it. We don't keep names or account numbers."
- **Done when:** uploading, the camera and the sample buttons all lead to the reading step, and the screen fits a
  phone without horizontal scrolling.

### [ ] T6.4 Reading progress (P0)
- `st.status` with friendly step text driven by the pipeline's `progress` callback:
  "Opening your photo…" → "Reading your bill (this can take up to a minute)…" → "Double-checking the
  numbers with a second reader…" → ("Looking closer at a few numbers…") → "Done!". Add a progress bar.
- Then `st.toast("Your bill is ready")`. Keep the result in `st.session_state` keyed by image sha, so a rerun
  never calls the models again.
- **Done when:** progress text changes during a live read, and switching pages or tabs doesn't re-read the bill.

### [ ] T6.5 Bill summary hero (P0)
- The first card after reading answers "how much, by when":
  **"Pay Rs 3,430 by 22 Sep 2026"** (large), then "After this date: Rs 3,773 (Rs 343 more)".
  If the due date is in the future, add a chip: "5 days left" / "Due today". If it has passed, say neutrally
  "Due date was 22 Sep 2026".
- Then a 2×2 grid of `st.metric` tiles, each with a `help=` tooltip (copy in Appendix C): Units used ·
  This month's bill · Earlier unpaid amount (arrears) · Taxes. Grids stack on phones.
- A one-sentence plain summary under the tiles, generated from Facts by a template (not an LLM), e.g.
  "You used 151 units this month. Taxes are about 16.6% of this month's bill."
- **Done when:** the KESC_0008 sample shows correct numbers in the hero and tiles, and null values show
  "Not shown on bill".

### [ ] T6.6 Details: readings, charges, taxes (P0)
- **Meter readings card:** "Previous reading 12,345 → This month 12,496 = 151 units", with ✓ if it matches the
  printed units or ⚠ "The printed units differ from the readings (this can happen with a meter multiplier)".
- **"What you're paying for" card:** a simple horizontal stacked bar (energy · other charges · taxes) with
  labels and amounts (Altair). Then two lists, Charges and Taxes, shown as rows, not wide tables:
  printed label · plain name · amount · an ⓘ popover with the glossary explanation. Credits and subsidies
  show in green with a minus sign and the word "credit". Totals at the bottom of each list.
- **"Show all details" expander:** every Level 1 field in a two-column key/value list with plain labels,
  plus a "Download details (JSON)" button. Raw JSON (`st.json`) goes in a nested "Technical view"
  expander for judges.
- **Done when:** every Level 1 field appears somewhere, every line item has an explanation, and the cards
  look right at 390 px.

### [ ] T6.7 Trust: verification badges (P0)
- A banner above the details: "✓ We read your bill twice with two different AI readers. 16 of 18 details
  matched." If there are uncertain fields: "⚠ 2 details need a quick look. Please compare them with your paper bill."
- For each field and line: ✓ (agreed / math / re-read) · ⚠ "Please check" (uncertain), with a tooltip "Our two
  readers saw different numbers here." · "—" for missing. Always icon plus words, never color alone.
- A "Checks we ran" expander: each validation check in plain words with ✓/✗ (e.g. "Charges add up to the total").
- **Done when:** a fixture with an uncertain field shows ⚠ in the banner and on that row.

### [ ] T6.8 Usage history chart (P1)
- An Altair bar chart of the printed history (oldest → newest), with the current month highlighted in the
  primary color and an average line. The y-axis says "Units", and the x-axis uses short month labels. Tooltips
  show month, units and bill amount. 220–260 px tall, full width.
- One sentence under it: "Your highest month was July 2025 (239 units). Your average is 162 units."
  (from Facts). If there's no history: "Your bill doesn't show past months."
- **Done when:** the chart renders for each train bill with history and degrades gracefully without it.

### [ ] T6.9 Ask about your bill (P0)
- Section title: "Ask about your bill". Six suggested questions as tappable pills (`st.pills` or
  buttons): "How much tax am I paying?" · "What if I pay late?" · "How many units did I use?" ·
  "Is this bill higher than last month?" · "What is FPA?" · "What's my average monthly use?". A tap asks
  the question right away.
- Free text: `st.chat_input` with the placeholder "Type your question, e.g. How much will I save if I use 50
  fewer units?". Answers appear in `st.chat_message` bubbles. Chat history is kept per bill in session state.
- Under each answer: an "Estimate" badge when relevant, a "How we worked this out" expander (steps and numbers
  from AnswerData), and a small caption "Based only on this bill."
- A spinner with "Thinking…" while answering. Errors show inside the bubble with a "Try again" button.
- **Done when:** the pills and free text work, and the template questions give the same text as the CSV.

### [ ] T6.10 Error and empty states (P0)
- Every `BillDecoderError` shows `st.error` with the user message (Appendix C) plus **one action button**
  ("Try another photo", "Try again"), and a "Technical details" expander with `tech_detail` for judges.
- Missing API key: the main area says the app isn't set up yet, in plain words. The Help page explains the fix for the
  installer. The app must not crash on start without keys. The sample bills still work from the cache.
- Partial read: an info banner, "We read most of your bill. Some details are hidden or unclear and are marked
  'Not shown on bill'."
- A "Start over with another bill" button at the bottom, which clears the current bill from the session.
- **Done when:** each error path is triggered in tests (corrupt file, tiny image, not-a-bill fixture, no keys,
  simulated model failure) and shows the right message and action.

### [ ] T6.11 Create Result Files page (for judges) (P0)
- Intro: "Create level1.csv and level2.csv for a folder of bills."
- Three text inputs with placeholders and tooltips: "Folder with bill pictures" (`../test/bills`),
  "Folder with the CSV templates" (`../test/csv`), "Save results to" (`../output`). Validate that the folders
  exist and show inline errors.
- A checkbox, "Use saved readings (faster, identical results)", on by default. Tooltip: "Re-uses earlier
  AI readings so results match exactly. Untick to read every bill fresh."
- A primary button, "Create result files". During the run: a progress bar and a live per-bill status list
  (⏳/✓/⚠/✗). After it: a summary table, the checker results (T5.2) as ✓/✗ lines, and download buttons for
  both CSVs.
- Show the equivalent command line in a small code box ("Prefer the terminal? Run: …").
- **Done when:** the page produces the same files as the CLI (same sha256 with the cache on).

### [ ] T6.12 Help page (P1)
- Plain-language FAQ (en + ur): What does this app do? · Which bills work? · Is my data safe? · Why do
  some details say "Not shown on bill"? · What does ⚠ mean? · What is a unit? · What are arrears?
  · Why are answers in English?
- "How it works" in 4 steps with icons: Photo → Two AI readers → Math checks → Plain answers.
- A "For the person installing this app" section: how to add keys, the run commands, a link to the README.
- **Done when:** the page renders in both languages.

### [ ] T6.13 Mobile and accessibility pass (P0)
- If Playwright is available (`pip install playwright && playwright install chromium`, dev only),
  write `tests/ui_screenshots.py`. It starts the app in fake mode, opens the sample bill flow, and saves screenshots
  at 390×844 and 1280×800 for each page into `/tmp/ui/`. View them yourself and fix overflow, tiny text,
  cramped buttons and low contrast. If Playwright isn't available, ask the user to check on a phone and
  send screenshots.
- Checklist: no horizontal scroll at 390 px · tap targets at least 48 px · body text at least 17 px · contrast at least
  4.5:1 · every icon has a text label · every input has a placeholder · every non-obvious number has a tooltip
  · Urdu mode is right-to-left with no clipped text · the main path works with no sidebar.
- **Done when:** the checklist is ticked with evidence (screenshots seen or the user confirmed).

### [ ] T6.14 UI tests (P0)
- Use `streamlit.testing.v1.AppTest` with `LLM_BACKEND=fake`: the app starts with no keys; the sample bill
  button shows the hero with the correct amount; tapping a pill shows an answer; the Urdu toggle changes the
  title; the error state appears for a not-a-bill fixture; the Create Result Files page validates bad folders.
  (Drive flows through the sample buttons and session state, since AppTest can't upload files.)
- **Done when:** UI tests pass offline.

---

## Phase 7: Stretch (P2, only after every P0 and P1 is done)

### [ ] T7.1 Compare two bills (P2)
- Pick two bills (upload or samples). Show side-by-side cards on desktop and stacked on phones: amount to pay,
  units, taxes, cost per unit (estimate), and the difference with ↑/↓ and words ("Rs 412 more than…").
  A one-sentence template summary.

### [ ] T7.2 Number grounding with local OCR (P2)
- Add `rapidocr` (onnxruntime, pip-only) as an **optional** extra. Run OCR on the image and collect every
  number token. Flag any extracted amount that never appears in the OCR tokens (after normalization) and
  send those fields to the focused re-read. Measure with the eval. Keep it only if accuracy goes up. Add it to
  README's AI usage section if kept.

### [ ] T7.3 Deploy (P2)
- Deploy to Streamlit Community Cloud with keys in `st.secrets` (copied into `os.environ` by
  `streamlit_app.py`) and the committed cache, so sample bills
  work instantly. Add the public URL to README. Never commit secrets.

---

## Phase 8: Docs, packaging and demo (M3, M4)

### [ ] T8.1 README.md (P0)
Sections: what it does (3 lines + screenshot) · runtime (Python 3.12) · setup commands for Windows and
macOS/Linux · `.env` setup · start the app · generate the CSVs · validate the CSVs · run the tests and the
eval · **AI usage** (see T8.3) · architecture (a short diagram and the determinism explanation from
CLAUDE.md) · key design decisions (link to docs/decisions.md and docs/model_selection.md) · the cache
(why it's committed, how to bypass it) · known limitations (e.g. heavily damaged photos, unseen layouts,
estimates use only this bill's average rate) · demo video link.
- **Done when:** someone following only the README on a clean venv can run the app and the batch (test it
  yourself in a fresh venv in `/tmp`).

### [ ] T8.2 `.env.example` (P0)
List every variable the code reads, with real non-secret defaults and placeholder keys:
```
GOOGLE_API_KEY=your-google-api-key-here
ANTHROPIC_API_KEY=your-anthropic-api-key-here
EXTRACTOR_A=google:gemini-3.1-pro-preview
EXTRACTOR_B=anthropic:claude-opus-5-5
ROUTER_MODEL=anthropic:claude-sonnet-5-5
FALLBACK_QA_MODEL=anthropic:claude-opus-5-5
LLM_BACKEND=live
USE_CACHE=true
SELF_CONSISTENCY_RUNS=3
GEMINI_MEDIA_RESOLUTION=high
MAX_PARALLEL_BILLS=4
LOG_LEVEL=INFO
```
Update the model defaults to the T3.5 winners. Add a test that fails if the code reads an env var that's
missing from `.env.example`.

### [ ] T8.3 AI usage and trajectory (P0)
- README "AI usage" lists the **models and APIs in the solution** (exact model IDs from config), **services**
  (Google Gemini API, Anthropic API; OCR: none, unless T7.2 was kept), and **AI coding tools** (Claude Code
  with its model, plus Claude chat used for planning these task files). Write "none" for any unused category.
- `source/docs/ai/`: copies of `CLAUDE.md`, `tasks.md` and both folder CLAUDE.md files (the coding-agent
  prompts). Add a pointer to `source/prompts/` (the AI API prompts) and to `source/logs/trajectory.jsonl`
  (the LLM API trajectory).
- Ask the user to export this project's Claude Code session transcripts (stored as `.jsonl` files under
  `~/.claude/projects/`) into `source/docs/ai/claude_code_sessions/`. Offer to copy them if the user
  confirms the path.
- **Done when:** all three trajectory and prompt items exist in `source/docs/ai/` or are linked from it.

### [ ] T8.4 Final run (P0)
- `pytest -q` → `python -m eval.run_eval --split train` → batch on the test bills (cache on) →
  `check_submission`. Fix anything red. Commit. Tell the user: "M3 reached. Submit version 2."

### [ ] T8.5 Package (P0)
- Build `dist/submission.zip` containing exactly `output/`, `source/` and `demo/` (if present). Exclude
  `.env`, `.venv`, `__pycache__`, `.pytest_cache` and `node_modules`. Unzip into `/tmp/check/`, list the tree, and
  confirm there's no `.env` and the CSVs are there. For GitHub: confirm the repo is public and the last commit is
  before 23:59 PKT.

### [ ] T8.6 Demo script (P1)
- Write `demo/script.md`: a 2:45 shot list. Start the app (0:00–0:15) → upload a test bill and show the image
  (0:15–0:35) → reading progress → hero, tiles, charges with tooltips, ⚠ badge (0:35–1:20) → tap 2 pills and
  type 1 question, open "How we worked this out" (1:20–2:00) → switch to Urdu, show the phone-width view
  (2:00–2:20) → Create Result Files page generating both CSVs with the checker ✓ (2:20–2:45).
  Text must stay readable (zoom the browser to 125%).

---

## Appendix A: Level 1 rules (summary of guide 5.2–5.4; the guide wins if anything differs)
- 18 keys, always present, in guide order. Numbers as numbers. PKR without labels or commas. `CR` → negative.
- Dates `YYYY-MM-DD`, bill month `YYYY-MM`. null when not available. `[]` for empty lists.
- charges: one entry per printed line in the charges section, skipping blank and 0 lines, keeping duplicates. Types:
  energy, fixed, fpa (FPA and FCA), quarterly_adjustment, surcharge, meter_rent, subsidy (negative), other.
- taxes: one entry per line in the tax or government section. The section decides. Types: gst (incl. GST on FPA),
  electricity_duty, income_tax, municipal_tax (e.g. KE MUCT (KMC)), other_tax (extra, further, TV fee…).
  Only a combined amount printed → `[]` + total_taxes.
- total_charges / total_taxes: the printed subtotal, or null if none is printed. Arrears keep their sign, null if blank.
- payable_after_due_date: the highest of several late amounts.

## Appendix B: Level 2 rules (guide 6.1)
Numbers must be right (computed in Python). Grounded in the bill only. Estimates labelled, with the method.
Ambiguity stated, or both readings answered. No identifiers. English.

## Appendix C: UI copy (English; Urdu goes in i18n.py)

**Tooltips (`help=`)**
- Units used: "Electricity you used this month. 1 unit = 1 kWh, about a 1,000-watt iron running for 1 hour."
- This month's bill: "Charges for this month only, including taxes, before any earlier unpaid amount."
- Earlier unpaid amount (arrears): "Money left unpaid from earlier bills and added to this one. A minus sign means you have credit."
- Taxes: "Government taxes and duties on your bill, such as sales tax and electricity duty."
- Pay by: "Pay this amount by the due date to avoid a late charge."
- After due date: "If you pay after the due date, this higher amount applies."
- Sanctioned load: "The most electricity your connection is approved to draw at once, in kilowatts (kW)."
- Tariff: "Your price category. For example, A-1 is for homes."
- Please check (⚠): "Our two readers saw different numbers here. Please compare with your paper bill."
- Not shown on bill: "This is blank, hidden or unreadable on your bill."

**Placeholders**
- Question box: "Type your question, e.g. How much will I save if I use 50 fewer units?"
- Folder inputs: "../test/bills", "../test/csv", "../output"

**Error messages (user_message)**
- ImageUnreadable: "We couldn't open this file. Please upload a photo (JPG, PNG or HEIC) of your bill."
- ImageTooSmall: "This photo is too small or blurry to read. Please take it again in bright light and hold the phone steady."
- NotAnElectricityBill: "This doesn't look like a K-Electric, LESCO or IESCO electricity bill. Please check the photo."
- MissingApiKey: "This app isn't fully set up yet. The person who installed it needs to add the AI service key (see Help)."
- ModelError / ModelTimeout: "We couldn't reach the reading service just now. Please try again in a minute."
- RateLimited: "The reading service is busy. Please wait a minute and try again."

**Progress text**: "Opening your photo…" · "Reading your bill (this can take up to a minute)…" ·
"Double-checking the numbers with a second reader…" · "Looking closer at a few numbers…" · "Done!"
