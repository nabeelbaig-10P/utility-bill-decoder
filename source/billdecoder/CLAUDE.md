# billdecoder/: pipeline rules

This package reads bills and answers questions. It must never import Streamlit. The UI and the CLIs
use only the public API below. Root `CLAUDE.md` rules apply here too.

## Public API (`pipeline.py`)

```python
read_bill(image_bytes: bytes, filename: str, *, use_cache: bool = True,
          progress: Callable[[str, str, float], None] | None = None) -> BillResult
answer_question(result: BillResult, question: str, *, use_cache: bool = True) -> Answer
run_batch(bills_dir: Path, templates_dir: Path, out_dir: Path, *, use_cache: bool = True,
          progress: Callable[[str, str, float], None] | None = None) -> BatchReport
```
`progress(step_key, message, fraction)` step keys: `opening`, `reading`, `double_checking`,
`rereading`, `finishing` (batch adds `bill:<bill_id>`). The UI translates step keys into its own text.

## Data flow

```
bytes → imaging.prepare → extract A ∥ extract B (full image + zoom tiles)
      → normalize (raw → value) → consensus (agree / math / blind re-read / vote)
      → validate (report only) → ExtendedBill + field_status
      → level1.project → facts.compute → qa (registry → router → handler → template | fallback)
```

## Module map

| Module | Responsibility |
|---|---|
| `config.py` | Settings from env and `.env` only (no Streamlit import). Model specs `provider:model` |
| `errors.py` | `BillDecoderError` subclasses, each with `user_message` + `tech_detail` |
| `llm/` | Provider adapters, disk cache, trajectory log, fake backend, retries |
| `prompts.py` | Loads `source/prompts/*.md`, holds `PROMPT_VERSION` |
| `imaging.py` | Open, EXIF-orient, RGB, sha256, zoom tiles |
| `schema.py` | Pydantic models: `Printed`, `LineItem`, `HistoryRow`, `ExtendedBill`, `Level1`, `BillResult`, `Answer` |
| `normalize.py` | Deterministic raw-string → value rules |
| `extract.py` | One extraction call. Parallel candidates |
| `consensus.py` | Pure merge function + focused re-read orchestration |
| `validate.py` | Arithmetic and date checks. Never mutate |
| `level1.py` | Projection to the 18 guide keys + CSV cell serializer |
| `facts.py` | Every derived number, with calculation steps |
| `qa/` | `registry.yaml`, `router.py`, `handlers.py`, `templates.py`, `fallback.py`, `calculator.py` |
| `pii.py` | `scrub(text)` for all outgoing text |
| `batch.py`, `check_submission.py`, `doctor.py`, `read_one.py`, `ask.py` | CLIs (`python -m billdecoder.<name>`) |

## Extraction rules

- The schema stores both the printed text and the normalized value: `{"raw": "38,209CR", "value": -38209}`.
  The code recomputes `value` from `raw` with `normalize.py`. A disagreement with the model's own value
  goes to the warnings.
- The prompt asks for values **as printed**. Null + `unreadable_fields` for blank, grey-boxed or unreadable values.
- The **section** decides charge vs tax and the line type. Skip blank and 0 lines. Keep duplicates. Keep the printed order.
- No PII fields exist in any schema. The prompt says to ignore names, addresses, CNIC, and
  account, reference, consumer and meter numbers.
- Send the full image plus the zoom tiles in every extraction and re-read call, labelled in the prompt.
- Gemini: `media_resolution` high (or ultra_high per image if the eval says so), default temperature,
  default (high) thinking. Claude: structured JSON output, the strongest reasoning setting compatible with it.

## Normalization rules (`normalize.py`, unit-tested)

- Amounts: strip `Rs`, `Rs.`, `PKR`, `/-`, commas and spaces. `CR`, a minus sign or parentheses → negative.
  Urdu/Arabic-Indic digits → ASCII. `-`, blank and `N/A` → None. Int if printed without decimals, float if
  printed with decimals. Never round.
- Dates → `YYYY-MM-DD`. Bill month → `YYYY-MM`. Two-digit year → 20YY. Ambiguous numeric dates → DD/MM.
- Tariff: exactly as printed (outer whitespace trimmed only).

## LLM layer contract

- Every call goes through `LLMClient` (cache → provider → trajectory). No module calls an SDK directly.
- Cache key: sha256 of `provider|model|PROMPT_VERSION|task|prompt_text|image_sha256s|schema_hash|params|run_index`.
- The trajectory line is written for hits and misses. Image bytes and API keys are never logged.
- Retries: tenacity, exponential backoff, at most 4 attempts on 429, 5xx and timeouts, then a typed error.
- `LLM_BACKEND=fake` → cache and fixtures only. Raise a clear error on a miss. All tests use it.
- Bump `PROMPT_VERSION` when any prompt file changes (otherwise the cache serves stale answers).

## Consensus rules (pure, deterministic)

1. Equal after normalization → `agreed`.
2. Exactly one candidate passes the related validation checks → `math_resolved`.
3. Blind focused re-read of the disputed fields only (both models, no earlier candidates shown) → majority
   of all readings → `reread_resolved`.
4. Still tied → the primary model's latest reading → `uncertain`.
- Lists are compared as ordered `(type, value)` sequences. Prefer the one whose sum equals the printed total.
- Null vs value → re-read. Keep the value only if the re-read confirms it.

## Validation (report only)

Readings vs units (± multiplier) · charges sum vs total_charges · taxes sum vs total_taxes ·
charges + taxes vs current_bill · current_bill + arrears vs payable_within · after ≥ within ·
reading ≤ issue ≤ due dates · bill_month vs dates · consecutive history months · printed % ≈ 100.
Tolerance ±1 PKR for amounts. Each check returns `{name, passed|None, detail, fields}`.

## Level 2 rules

- Routing order: `registry.yaml` exact match (normalized text) → LLM router (enum + typed params, cached) →
  handler → template. `other` or low confidence → `fallback.py`.
- The registry maps question **wording to an intent and its params**, never to answer text.
- Handlers are pure: `(bill, facts, params) -> AnswerData`. All arithmetic happens in `facts.py` or the handlers.
- Answer style: direct answer first, then the supporting numbers, then the breakdown, then the interpretation. 1–4 sentences.
  Money `PKR 3,430.24` (printed decimals kept; computed values 2 dp). Percent 1 dp, plus the printed % if
  shown. Dates `22 Sep 2026`. Estimates start with "Estimate:" and state the method. Missing data:
  "Your bill doesn't show …, so I can't …", plus related facts the bill does show.
- Ambiguity: compute both readings. If they differ, give both. If they're the same, say so.
- Fallback: the calculator tool only (safe `ast` eval). The number-grounding check runs before returning. Retry once,
  then return the safe answer. Off-topic or PII requests → polite refusal.
- `pii.scrub()` on every answer and every UI string derived from model output.

## Tests you must keep green

Normalization table · projection key order and types · CSV quoting round-trip · every validation check ·
every consensus branch · facts with null inputs · every handler + template snapshot · registry routing for
all template questions · fallback grounding · checker pass/fail · guide facts for KESC_0008.
