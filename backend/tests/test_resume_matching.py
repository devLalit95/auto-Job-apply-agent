from __future__ import annotations

from app.api.resume_matching import (
    calculate_match,
    extract_experience_years,
    has_skill,
    normalize_skill,
)


def resume(resume_id: str, text: str, version: int = 1) -> dict[str, object]:
    return {
        "id": resume_id,
        "version_number": version,
        "parsed_text": text,
        "parsed_profile": {},
        "status": "READY",
        "is_active": True,
    }


def job(**changes: object) -> dict[str, object]:
    result: dict[str, object] = {
        "job_title": "Python Engineer",
        "mandatory_skills": ["Python", "PostgreSQL"],
        "optional_skills": ["React"],
        "experience_min_years": 3,
        "experience_max_years": None,
        "education_requirements": [],
    }
    result.update(changes)
    return result


def test_strong_match() -> None:
    result = calculate_match(
        job(),
        resume(
            "resume-1",
            "Python Engineer with 5 years of experience.\n"
            "Built services with PostgreSQL and React.",
        ),
    )

    assert result.hard_eligible
    assert result.overall_score >= 0.75
    assert result.missing_requirements == []


def test_missing_mandatory_skill_is_hard_failure() -> None:
    result = calculate_match(
        job(),
        resume(
            "resume-2",
            "Python Engineer with 5 years of experience.\nNo database skills listed.",
        ),
    )

    assert not result.hard_eligible
    assert "PostgreSQL" in result.missing_requirements
    assert result.overall_score < 0.75
    assert any("hard eligibility" in warning.lower() for warning in result.warnings)


def test_experience_mismatch_is_hard_failure() -> None:
    result = calculate_match(
        job(),
        resume("resume-3", "Python and PostgreSQL. 1 year of experience."),
    )

    assert not result.hard_eligible
    assert any("Minimum experience" in item for item in result.missing_requirements)


def test_project_text_counts_as_skill_evidence() -> None:
    result = calculate_match(
        job(),
        resume(
            "resume-4",
            "Software Engineer\n"
            "Projects: Inventory Dashboard, React TypeScript frontend.\n"
            "Python API using PostgreSQL. 4 years of experience.",
        ),
    )

    assert result.hard_eligible
    assert any(evidence.requirement == "React" for evidence in result.matched_evidence)


def test_empty_resume_is_not_hardly_silently_eligible() -> None:
    result = calculate_match(job(), resume("resume-5", ""))

    assert not result.hard_eligible
    assert result.overall_score == 0.0
    assert any("empty" in warning.lower() for warning in result.warnings)


def test_skill_normalization_and_evidence_rules() -> None:
    assert normalize_skill("React.js") == "react"
    assert normalize_skill("Amazon Web Services") == "amazon web services"
    assert has_skill("Built with AWS and PostgreSQL", "Amazon Web Services")
    assert extract_experience_years("I have 6 years of experience") == 6
