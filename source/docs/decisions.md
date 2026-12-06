# Decisions log

| date | change | eval before → after | why |
|---|---|---|---|
| 2026-12-06 | Gemini 3.1 Pro preview is not available on our key (404); gemini-4-carbon/neon hit quota 429; gemini-4-argon retired for new users; 3.8-flash, 3.7-flash and gemini-4-hydrogen answer. Model choice deferred to T3.5 bake-off | n/a | live probe via doctor |
| 2026-12-06 | Extraction wire schema made union-free (strings only, "" = blank) because Anthropic structured output rejects >16 nullable/union fields; Python converts to ExtendedBill | n/a | live 400 error, then verified OK |
| 2026-12-06 | Default extractor A = google:gemini-3.8-flash (3.1 Pro unavailable); PROMPT_VERSION p2: history month_raw must include the year; deterministic year inference fallback in materialize | KESC_0008 scalars 15/15 vs draft golden, history months unparsed -> fixed | live read_one on a train bill |
| 2026-12-06 | Subsidy lines always negative in Level 1 projection (code rule from guide 5.4) | train 97.8% -> 98.9% | both readers gave +3332 for a printed subsidy row |
| 2026-12-06 | Bake-off reader A: gemini-4-hydrogen vs gemini-3.8-flash | 98.9% vs 98.9% (same single mismatch) | tie, kept 3.8-flash (cached); see docs/model_selection.md |
| 2026-12-06 | Stability: 2 cache-off runs on train | 100% identical fields | target was 98% |
| 2026-12-06 | Q4 wording (no duplicated dates, extra over within-due), router units param for savings, Q8 singular | n/a | found by running the app's questions live |
| 2026-12-06 | Added prompts/fallback_answer.md and router.md without bumping PROMPT_VERSION (p2) | n/a | new files have no cache entries so nothing stale can be served; bumping would invalidate all committed extractions. Bump if either file is edited later |
