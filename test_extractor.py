import datetime as dt
from types import SimpleNamespace
from unittest.mock import patch

from config import MODEL_ID
from evaluate import score_example, skill_f1
from extractor import extract_resume, parse_result, years_from_ranges


def test_overlapping_ranges_are_merged():
    # Jan 2021 - Dec 2024 is 47 months (~3.9 yrs), not 47 + 23
    ranges = ["Jan 2021 - Dec 2024", "Jan 2022 - Dec 2023"]
    assert years_from_ranges(ranges) == 3.9


def test_mm_yyyy_and_present():
    today = dt.date(2026, 12, 29)
    assert years_from_ranges(["01/2025 - Present"], today=today) == 1.9


def test_year_only_ranges():
    assert years_from_ranges(["2019 - 2021", "2022 - 2025"]) == 6.8


def test_parse_result_dedupes_skills_and_lowercases_email():
    fake_doc = SimpleNamespace(
        extractions=[
            SimpleNamespace(extraction_class="name", extraction_text="Riya Sen"),
            SimpleNamespace(extraction_class="email", extraction_text="RIYA@EXAMPLE.COM"),
            SimpleNamespace(extraction_class="experience_period", extraction_text="Jan 2020 - Dec 2022"),
            SimpleNamespace(extraction_class="experience_period", extraction_text="Jan 2021 - Dec 2021"),
            SimpleNamespace(extraction_class="skill", extraction_text="Python"),
            SimpleNamespace(extraction_class="skill", extraction_text="python"),
            SimpleNamespace(extraction_class="skill", extraction_text="Docker"),
        ]
    )
    assert parse_result(fake_doc) == {
        "name": "Riya Sen",
        "email": "riya@example.com",
        "total_years_experience": 2.9,
        "skills": ["Python", "Docker"],
    }


def test_extract_resume_uses_config_model():
    fake_doc = SimpleNamespace(
        extractions=[
            SimpleNamespace(extraction_class="name", extraction_text="Sam Lee"),
            SimpleNamespace(extraction_class="email", extraction_text="sam@example.com"),
        ]
    )
    with patch("extractor.lx.extract", return_value=fake_doc) as mock_extract:
        out = extract_resume("Sam Lee sam@example.com")
    assert mock_extract.call_args.kwargs["model_id"] == MODEL_ID
    assert out["name"] == "Sam Lee"
    assert out["email"] == "sam@example.com"


def test_skill_f1_and_scoring():
    assert skill_f1(["Python", "Docker"], ["python", "SQL"]) == (0.5, 0.5, 0.5)
    scored = score_example(
        {"name": "A", "email": "a@b.com", "total_years_experience": 3.0, "skills": ["Python"]},
        {"file": "x.txt", "name": "A", "email": "a@b.com", "total_years_experience": 3.2, "skills": ["Python"]},
    )
    assert scored["name_ok"] and scored["email_ok"] and scored["yrs_ok"]
    assert scored["overall"] == 1.0
