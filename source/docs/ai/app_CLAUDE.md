# app/: UI/UX rules (Streamlit)

The UI is the main showcase. Root `CLAUDE.md` rules apply here too.

## Who uses this

A person in Pakistan holding a paper electricity bill and a phone. They may not read English well, may
never have uploaded a file, and may be on a slow connection. Every screen must work for them without help.
Judges will also use it on a laptop and look at the numbers closely.

## The ten UX rules

1. **One clear next step per screen.** The main path is: add photo → see "pay X by date" → understand
   the details → ask a question. No setup choices on the main path.
2. **Plain words.** Never show "JSON", "API", "LLM", "extract", "parse", "null", "schema" or "token" on the main
   path. Say "details", "reading your bill", "Not shown on bill". Technical words only inside the
   "Technical view" expander or on the Create Result Files page.
3. **Explain every unfamiliar thing.** Every metric, line item, badge and non-obvious button has a one-sentence
   tooltip (`help=` or an ⓘ popover). Copy comes from `i18n.py` and `glossary.py`.
4. **Every input shows an example** in its placeholder. Every button label is a verb phrase ("Read my bill",
   "Ask", "Try again", "Start over").
5. **Big and readable.** Body text 17–18 px. Buttons at least 48 px tall. Contrast at least 4.5:1. Never use color
   alone: always icon + words (✓ Checked · ⚠ Please check · — Not shown on bill).
6. **Mobile first.** `layout="centered"`, sidebar collapsed and never needed, at most 2 columns (they stack
   on phones), cards and rows instead of wide tables, no horizontal scrolling at 390 px. Check every
   page at 390×844 and 1280×800.
7. **Never leave people waiting in silence.** Anything over 1 s gets `st.status` or a spinner with friendly
   step text. A successful read ends with a toast.
8. **Errors say what happened and what to do next**, in at most two short sentences, with one action button.
   Technical detail goes only in a "Technical details" expander.
9. **Show the money first.** The first card after reading is "Pay Rs X by DATE", then the after-due-date
   amount and the difference. Everything else comes below.
10. **Build trust.** Show which details were double-checked (✓) and which need a look (⚠). Show "How we
    worked this out" under every answer. Say "Based only on this bill."

## Language

- Every visible string lives in `app/i18n.py` with `en` and `ur`. No string literals in page code.
- Urdu renders right-to-left (`<div dir="rtl">`) with an Urdu web font and a fallback.
- Level 2 answers are always English (a challenge rule). In Urdu mode, show a small note saying answers are in English.
  Glossary explanations and UI labels switch language.

## Formatting (`app/format.py`)

Money `Rs 3,430.24` in UI cards (keep printed decimals; the hero may round to whole rupees with the exact
value in a tooltip). Answers from the pipeline use `PKR …` (the guide's style), so don't rewrite them. Dates `22 Sep 2026`.
Units `151 units`. Credits in green with a minus sign and the word "credit". Null → "Not shown on bill".

## Structure

```
app/
├── streamlit_app.py      page config, theme CSS injection, language switch, st.navigation
├── pages/
│   ├── my_bill.py        upload → progress → hero → trust banner → details → history → ask
│   ├── compare.py        (P2) two bills side by side
│   ├── create_results.py batch CSV generation for judges
│   └── help.py           FAQ, how it works, installer notes
├── components/           upload.py, progress.py, hero.py, trust.py, details.py, history.py, ask.py, errors.py
├── i18n.py  glossary.py  format.py  theme.css
```

## Technical rules

- `streamlit run app/streamlit_app.py` puts `app/` on `sys.path`, not `source/`. At the very top of
  `streamlit_app.py`, add `source/` (its parent folder) to `sys.path` so `import billdecoder` and
  `from app.components import …` work. Load `st.secrets` into `os.environ` here too, if a secrets file
  exists (guard it: `st.secrets` raises when there's no secrets file). The pipeline itself never imports Streamlit.
- Call only `billdecoder.pipeline` functions. Never call an LLM SDK from the UI.
- Store results in `st.session_state` keyed by image sha256. Reruns, page switches and language changes
  must never trigger a new read. Wrap pipeline calls so a `BillDecoderError` turns into the error component.
- The app must start with no API keys. Sample bills work from the committed cache, and the missing-key message
  appears only when a live read is needed.
- Use built-in components (`st.metric(help=)`, `st.popover`, `st.pills`/`st.segmented_control`,
  `st.status`, `st.toast`, `st.dialog`, `st.chat_message`, `st.chat_input`, `st.container(border=True)`).
  Check each exists in the pinned Streamlit version before using it, and fall back gracefully if not.
- Charts use Altair with fixed height (220–260 px) and `use_container_width=True`, with labelled axes and tooltips.
- UI tests use `streamlit.testing.v1.AppTest` with `LLM_BACKEND=fake`, driven through the sample bill buttons
  and session state (AppTest can't upload files).

## Done checklist for any UI change

- Works at 390 px with no horizontal scroll · all text from i18n · tooltips on every number and badge ·
  placeholders on every input · error path shows message + action · Urdu mode readable · AppTest green.
