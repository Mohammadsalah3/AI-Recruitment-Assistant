"""Unit tests for the deterministic scoring helpers (no database needed)."""

import pytest

from app.services import scoring as m


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("3 years", 3.0),
        ("5+ years", 5.0),
        ("about 4 yrs", 4.0),
        ("Senior (8+ years)", 8.0),
        ("3-5 years", 3.0),  # a range commits only to its lower bound
        ("2 years 6 months", 2.5),
        ("18 months", 1.5),
        ("7", 7.0),
        ("2015-2020", 5.0),  # calendar years are a span, never "2015 years"
        ("2015 - present", 11.0),
        ("since 2018", 8.0),
        ("2015", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_years(text: str | None, expected: float | None) -> None:
    assert m.parse_years(text, current_year=2026) == expected


@pytest.mark.parametrize(
    ("required", "candidate"),
    [
        ("R", "React"),
        ("Java", "JavaScript"),
        ("C", "Objective-C"),
        ("C", "C++"),
        ("C", "C#"),
        ("Go", "Google Analytics"),
        ("SQL", "PostgreSQL"),
        ("Docker", "Kubernetes"),
    ],
)
def test_skill_does_not_match_on_substring(required: str, candidate: str) -> None:
    assert not m.skill_matches(m.normalize_skill(required), m.normalize_skill(candidate))


@pytest.mark.parametrize(
    ("required", "candidate"),
    [
        ("Python", "python"),
        ("Python", "Advanced Python"),
        ("Machine Learning", "Machine Learning Engineering"),
        ("JavaScript", "JS"),
        ("PostgreSQL", "Postgres"),
        ("React", "React.js"),
        ("Node.js", "NodeJS"),
        ("Kubernetes", "K8s"),
        ("Machine Learning", "ML"),
    ],
)
def test_skill_matches_equivalent_names(required: str, candidate: str) -> None:
    assert m.skill_matches(m.normalize_skill(required), m.normalize_skill(candidate))


def test_skill_score_no_false_positive_from_short_skill() -> None:
    result = m.skill_score(["R", "Python"], [], ["React", "Python"])
    assert result["matched_required_skills"] == ["python"]
    assert result["missing_required_skills"] == ["r"]
    assert result["score"] == pytest.approx(0.5)


def test_additional_skills_excludes_already_matched() -> None:
    assert m.additional_skills(["Python", "JS", "Kubernetes"], ["python"], ["javascript"]) == ["kubernetes"]


def test_experience_score_with_date_range_is_not_inflated() -> None:
    # Previously "2019-2021" parsed as 2019 years and scored a perfect 1.0 against 5 required.
    result = m.experience_score("5 years", "2019-2021")
    assert result["candidate_years"] == 2.0
    assert result["score"] == pytest.approx(0.4)
