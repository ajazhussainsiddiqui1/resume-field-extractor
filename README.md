# Resume Field Extractor

Reads a plain-text resume and prints JSON with `name`, `email`, `total_years_experience`, and `skills`.

Uses [`langextract`](https://github.com/google/langextract) with Gemini (model configured in `config.py`).

## Setup

```bash
pip install -r requirements.txt
```

Add your API key to `.env`:

```env
GEMINI_API_KEY=your-key
# Optional override:
# MODEL_ID=gemini-3.5-flash-lite
```

## Run

```bash
# Extract from one resume
python extractor.py eval_data/resumes/01_rahul_verma.txt

# Also write langextract's HTML highlight view (visualization.html)
python extractor.py eval_data/resumes/01_rahul_verma.txt --visualize

# Run tests
pytest -v
```

## Evaluation

```bash
# Reproduce numbers offline from saved predictions (no API key needed)
python evaluate.py --preds eval_data/preds.json

# Re-run live against Gemini and overwrite saved predictions
python evaluate.py --save-preds eval_data/preds.json
```

Results on 22 synthetic resumes (`python evaluate.py --preds eval_data/preds.json`):

| Field | Result |
|---|---|
| Name (exact match) | 100.0% |
| Email (exact match) | 95.5% |
| Years exp (±0.5 yr) | 95.5% (MAE: 0.27 yrs) |
| Skills (macro P / R / F1) | 99.4% / 100.0% / 99.7% |

Actual misses (only 3 of the 22 resumes had errors; the other 19 scored `1.00`):
1. `07_tomas_novak.txt` — years `0.0` vs `6.0` (resume only says "6+ years of experience", no job dates).
2. `06_claire_dubois.txt` — email kept as `claire.dubois [at] example.fr` instead of `claire.dubois@example.fr`.
3. `22_yuki_tanaka.txt` — extracted one extra skill: `nlp` (not in `labels.json`).

## Files

- `config.py` — `MODEL_ID`, fixed `TODAY` date, and paths (loads `.env`).
- `extractor.py` — `langextract` call, Python date-interval merging, optional `--visualize`.
- `evaluate.py` — per-field scoring and 5 worst failures.
- `test_extractor.py` — unit tests.
- `eval_data/` — 22 synthetic resumes, `labels.json`, and `preds.json`.
- `NOTES.md` — approach, tradeoffs, and what is unfinished.
