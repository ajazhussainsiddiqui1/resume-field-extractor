import datetime as dt
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

MODEL_ID = "gemini-3.5-flash-lite"

# Fixed reference date so evaluation numbers don't drift over time.
TODAY = dt.date(2026, 12, 29)

ROOT_DIR = Path(__file__).parent
EVAL_DIR = ROOT_DIR / "eval_data"
LABELS_PATH = EVAL_DIR / "labels.json"
RESUMES_DIR = EVAL_DIR / "resumes"
