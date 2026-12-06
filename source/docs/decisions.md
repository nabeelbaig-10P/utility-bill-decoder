# Decisions log

| date | change | eval before → after | why |
|---|---|---|---|
| 2026-12-06 | Gemini 3.1 Pro preview is not available on our key (404); gemini-4-carbon/neon hit quota 429; gemini-4-argon retired for new users; 3.8-flash, 3.7-flash and gemini-4-hydrogen answer. Model choice deferred to T3.5 bake-off | n/a | live probe via doctor |
| 2026-12-06 | Extraction wire schema made union-free (strings only, "" = blank) because Anthropic structured output rejects >16 nullable/union fields; Python converts to ExtendedBill | n/a | live 400 error, then verified OK |
| 2026-12-06 | Default extractor A = google:gemini-3.8-flash (3.1 Pro unavailable); PROMPT_VERSION p2: history month_raw must include the year; deterministic year inference fallback in materialize | KESC_0008 scalars 15/15 vs draft golden, history months unparsed -> fixed | live read_one on a train bill |
