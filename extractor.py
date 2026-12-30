import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

import langextract as lx

from config import MODEL_ID, TODAY

MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

DATE_PART = (
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}"
    r"|\d{1,2}/\d{4}"
    r"|\b(?:19|20)\d{2}\b)"
)
RANGE_RE = re.compile(
    rf"({DATE_PART})\s*(?:-|–|—|to)\s*({DATE_PART}|present|current|now|ongoing)",
    re.IGNORECASE,
)

PROMPT = (
    "Extract the candidate's full name, primary email address, each work "
    "experience date range (skip education/certification dates), and each "
    "technical skill or tool mentioned. Use exact text from the resume."
)

EXAMPLES = [
    lx.data.ExampleData(
        text=(
            "Priya Nair\n"
            "priya.nair@example.com\n\n"
            "Experience\n"
            "Backend Engineer, Acme Corp | Jan 2021 - Present\n"
            "Built APIs with Python, FastAPI, and PostgreSQL on AWS.\n"
            "Software Intern, Beta Labs | Jun 2020 - Dec 2020\n"
            "Worked with Docker and Git.\n\n"
            "Education\n"
            "B.Tech CS, 2016 - 2020\n"
        ),
        extractions=[
            lx.data.Extraction(extraction_class="name", extraction_text="Priya Nair"),
            lx.data.Extraction(extraction_class="email", extraction_text="priya.nair@example.com"),
            lx.data.Extraction(extraction_class="experience_period", extraction_text="Jan 2021 - Present"),
            lx.data.Extraction(extraction_class="experience_period", extraction_text="Jun 2020 - Dec 2020"),
            lx.data.Extraction(extraction_class="skill", extraction_text="Python"),
            lx.data.Extraction(extraction_class="skill", extraction_text="FastAPI"),
            lx.data.Extraction(extraction_class="skill", extraction_text="PostgreSQL"),
            lx.data.Extraction(extraction_class="skill", extraction_text="AWS"),
            lx.data.Extraction(extraction_class="skill", extraction_text="Docker"),
            lx.data.Extraction(extraction_class="skill", extraction_text="Git"),
        ],
    )
]


def _parse_date(token, today=TODAY, is_end=False):
    t = token.strip().lower().rstrip(".")
    if t in {"present", "current", "now", "ongoing"}:
        return today

    m = re.fullmatch(r"(\d{1,2})/(\d{4})", t)
    if m:
        month, year = int(m.group(1)), int(m.group(2))
        return dt.date(year, month, 1) if 1 <= month <= 12 else None

    m = re.fullmatch(r"([a-z]+)\.?\s+(\d{4})", t)
    if m and m.group(1) in MONTHS:
        return dt.date(int(m.group(2)), MONTHS[m.group(1)], 1)

    m = re.fullmatch(r"((?:19|20)\d{2})", t)
    if m:
        return dt.date(int(m.group(1)), 12 if is_end else 1, 1)

    return None


def years_from_ranges(ranges, today=TODAY):
    # Merge overlapping job intervals so concurrent roles aren't double-counted.
    intervals = []
    for raw in ranges:
        m = RANGE_RE.search(raw)
        if not m:
            continue
        start = _parse_date(m.group(1), today=today, is_end=False)
        end = _parse_date(m.group(2), today=today, is_end=True)
        if start and end and end >= start:
            intervals.append((start, end))

    if not intervals:
        return 0.0

    intervals.sort()
    merged = [intervals[0]]
    for start, end in intervals[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))

    total_months = 0
    for start, end in merged:
        months = (end.year - start.year) * 12 + (end.month - start.month)
        if months < 1:
            months = 1
        total_months += months

    return round(total_months / 12.0, 1)


def parse_result(doc, today=TODAY):
    name = None
    email = None
    periods = []
    skills = []
    seen = set()

    for item in getattr(doc, "extractions", []) or []:
        cls = item.extraction_class
        val = (item.extraction_text or "").strip()
        if not val:
            continue
        if cls == "name" and name is None:
            name = val
        elif cls == "email" and email is None:
            email = val.lower()
        elif cls == "experience_period":
            periods.append(val)
        elif cls == "skill" and val.lower() not in seen:
            seen.add(val.lower())
            skills.append(val)

    return {
        "name": name,
        "email": email,
        "total_years_experience": years_from_ranges(periods, today=today),
        "skills": skills,
    }


def save_visualization(doc, html_path="visualization.html"):
    jsonl_name = "out.jsonl"
    lx.io.save_annotated_documents([doc], output_name=jsonl_name, output_dir=".", show_progress=False)
    html_obj = lx.visualize(jsonl_name)
    html = html_obj.data if hasattr(html_obj, "data") else html_obj
    Path(html_path).write_text(html, encoding="utf-8")
    return html_path


def run_langextract(text, model_id=MODEL_ID):
    return lx.extract(
        text_or_documents=text,
        prompt_description=PROMPT,
        examples=EXAMPLES,
        model_id=model_id,
        show_progress=False,
    )


def extract_resume(text, model_id=MODEL_ID, today=TODAY, visualize_to=None):
    doc = run_langextract(text, model_id=model_id)
    if visualize_to:
        save_visualization(doc, visualize_to)
    return parse_result(doc, today=today)


def main():
    parser = argparse.ArgumentParser(description="Extract fields from a plain-text resume.")
    parser.add_argument("path", help="Path to a .txt resume file")
    parser.add_argument("--model", default=MODEL_ID, help="Override MODEL_ID from config.py")
    parser.add_argument("--visualize", action="store_true", help="Write visualization.html")
    args = parser.parse_args()

    text = Path(args.path).read_text(encoding="utf-8", errors="replace")
    viz = "visualization.html" if args.visualize else None
    result = extract_resume(text, model_id=args.model, visualize_to=viz)
    print(json.dumps(result, indent=2))
    if viz:
        print(f"Saved {viz}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
