# Model selection

Measured on the 5 train bills against the developer-written goldens (`eval/goldens/train/`, marked `_verified: false`).
Cost and speed were ignored; availability on the provided keys decided the candidate list.

## What the keys can reach (live probe, `python -m billdecoder.doctor --also ...`, 2026-12-06)

| Model | Result |
|---|---|
| `google:gemini-3.1-pro-preview` | 404 not found on this key |
| `google:gemini-4-argon` | 404: no longer available to new users |
| `google:gemini-4-carbon`, `google:gemini-4-neon` | 429 quota exhausted |
| `google:gemini-3.8-flash`, `google:gemini-3.7-flash`, `google:gemini-4-hydrogen` | work |
| `anthropic:claude-opus-5-5`, `claude-sonnet-5-5`, `claude-fable-5-2` | work |

## Reader pair (reader A + reader B) and results

| Reader A | Reader B | Train field accuracy | Mismatches | Uncertain fields |
|---|---|---|---|---|
| `google:gemini-3.8-flash` | `anthropic:claude-opus-5-5` | 98.9% (89/90) | 1 | 0 |
| `google:gemini-4-hydrogen` | `anthropic:claude-opus-5-5` | 98.9% (89/90) | 1 | 0 |

The single mismatch in both runs is the same field (an arrears value printed as "39411 / 2" that the code cannot parse and
therefore returns as `null`; the golden itself is marked uncertain). A single-model comparison was not run for lack of time.

## Choice

- **Reader A: `google:gemini-3.8-flash`** (tie on accuracy; its responses are already in the committed cache).
- **Reader B: `anthropic:claude-opus-5-5`.** Independent provider from A, so errors are less correlated.
- **Router: `anthropic:claude-sonnet-5-5`** (maps unfamiliar question wording to an intent with a union-free JSON schema; the 12 template
  questions never reach it because the registry matches them first).
- **Stability:** two cache-off runs of the train set gave 100% identical Level 1 fields (`logs/stability_run.txt`).
- **Free-form fallback answerer: `anthropic:claude-opus-5-5`** (`FALLBACK_QA_MODEL`): only for app questions outside the known intents, text-only, number-grounded.
