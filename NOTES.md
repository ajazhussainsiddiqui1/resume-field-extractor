# Notes

## Approach

I kept everything small across 4 files:
- `config.py` holds `MODEL_ID`, a fixed `TODAY` date (`2026-12-29`, so "Present" doesn't drift over time), and eval paths.
- `extractor.py` calls `langextract` with Gemini to pull `name`, `email`, `skills`, and raw `experience_period` spans. `--visualize` writes `visualization.html` to inspect the matched spans.
- `years_from_ranges()` parses those date strings and merges overlapping intervals in Python so concurrent jobs don't get double-counted.

## Eval set

22 synthetic `.txt` resumes in `eval_data/resumes/` with hand-written labels in `eval_data/labels.json`. They cover overlapping jobs (`02_maya_patel.txt`), career gaps (`03_david_kim.txt`), `MM/YYYY` and year-only dates (`04_sofia_rodriguez.txt`, `09_marcus_chen.txt`), `Name:` prefix (`11_kiran_rao.txt`), title above name (`20_rachel_lin.txt`), obfuscated/missing emails (`06_claire_dubois.txt`, `14_zara_ahmed.txt`), prose-only format (`22_yuki_tanaka.txt`), and skill traps (`JavaScript` vs `Java`, `Go`, `R`).

These synthetic resumes are cleaner than real ones, so the numbers (`100%` name, `99.7%` skills F1) are optimistic.

## Decisions made & rejected

1. **No agent framework (LangGraph, ADK) and no separate regex fallback.** This is a single extraction call per resume. I removed an earlier regex fallback so there's only one path to read and change.
2. **Do date math in Python, not in the LLM.** Asking the model to sum overlapping job ranges is error-prone. Merging `(start, end)` tuples takes ~25 lines and is easy to unit test.

## Known issues / unfinished

- `07_tomas_novak.txt`: returns `0.0` years instead of `6.0` because the resume only states `"6+ years of experience"` with no job date ranges.
- `06_claire_dubois.txt`: returns `claire.dubois [at] example.fr` verbatim instead of normalizing `[at]` to `@`.
- `22_yuki_tanaka.txt`: pulls `nlp` as an extra skill from prose even though `labels.json` didn't list it.
- Only `.txt` files are supported right now (no PDF input yet).

## One change that did not help

I tried simplifying `PROMPT` to ask for `"all date ranges"` instead of telling the model to skip education/certification dates:

| Prompt | Name | Email | Years (±0.5 yr) | Years MAE | Skills F1 |
|---|---|---|---|---|---|
| Current `PROMPT` (skip education dates) | 100.0% | 95.5% | **95.5%** | **0.27 yrs** | 99.7% |
| Simplified (`"all date ranges"`) | 100.0% | 95.5% | 68.2% | 1.16 yrs | 100.0% |

Years accuracy dropped from **95.5% to 68.2%** (MAE jumped from `0.27` to `1.16` years) because 7 resumes (`04`, `05`, `07`, `09`, `12`, `13`, `15`) pulled degree dates into work experience (e.g. `05_arjun_nair.txt`: `8.8` vs `3.9` yrs, `12_elena_petrova.txt`: `10.9` vs `6.3` yrs). Kept the explicit instruction in `PROMPT`.

Note: on the baseline run (`eval_data/preds.json`), only 3 of the 22 resumes had any error (listed above); the other 19 scored `1.00`.

## With another day

1. Add PDF text extraction with `pdfplumber` (no LLM needed).
2. Add a fallback extraction field for stated total experience (`"6+ years of experience"`) when no job dates exist.
3. Normalize obfuscated emails like `[at]` -> `@` in `parse_result()`.
4. Test on real anonymized resumes with messy formatting instead of only synthetic `.txt` files.
