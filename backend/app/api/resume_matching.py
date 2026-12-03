from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, Field

MATCHER_VERSION = "deterministic-matcher/1"

SYNONYMS = {
    "javascript": {"javascript", "js", "ecmascript"},
    "typescript": {"typescript", "ts"},
    "react": {"react", "reactjs", "react.js"},
    "node.js": {"node", "node.js", "nodejs"},
    "postgresql": {"postgresql", "postgres", "psql"},
    "amazon web services": {"aws", "amazon web services"},
    "microsoft azure": {"azure", "microsoft azure"},
    "google cloud": {"gcp", "google cloud", "google cloud platform"},
    "machine learning": {"machine learning", "ml"},
    "artificial intelligence": {"artificial intelligence", "ai"},
}


class MatchEvidence(BaseModel):
    requirement: str
    resume_evidence: str


class MatchResult(BaseModel):
    resume_id: str
    resume_version: int
    overall_score: float = Field(ge=0, le=1)
    hard_eligible: bool
    components: dict[str, float]
    matched_evidence: list[MatchEvidence]
    missing_requirements: list[str]
    warnings: list[str]


def normalize_skill(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9+#.]+", " ", value.lower()).strip()
    normalized = re.sub(r"\s+", " ", normalized)
    for canonical, aliases in SYNONYMS.items():
        if normalized in aliases:
            return canonical
    return normalized


def has_skill(text: str, requirement: str) -> bool:
    requirement_key = normalize_skill(requirement)
    aliases = SYNONYMS.get(requirement_key, {requirement_key})
    lower_text = text.lower()
    for alias in aliases:
        escaped = re.escape(alias)
        if re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", lower_text):
            return True
    return False


def extract_experience_years(text: str) -> int | None:
    matches = re.findall(
        r"(?i)\b(\d{1,2})\s*(?:\+?\s*)?(?:years?|yrs?)\s*(?:of\s*)?(?:experience|exp)",
        text,
    )
    if not matches:
        matches = re.findall(
            r"(?i)\b(?:experience|exp)\s*(?:of)?\s*(\d{1,2})\s*(?:\+?\s*)?(?:years?|yrs?)",
            text,
        )
    if not matches:
        return None
    return max(int(value) for value in matches)


def extract_evidence(text: str, requirement: str) -> str | None:
    lower_requirement = normalize_skill(requirement)
    aliases = SYNONYMS.get(lower_requirement, {lower_requirement})
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines:
        lower_line = line.lower()
        if any(alias in lower_line for alias in aliases):
            return line[:500]
    compact = " ".join(lines)
    if lower_requirement and lower_requirement in compact.lower():
        return compact[:500]
    return None


def ratio(matched: int, total: int) -> float:
    if total == 0:
        return 1.0
    return round(matched / total, 4)


def calculate_match(job: dict[str, Any], resume: dict[str, Any]) -> MatchResult:
    resume_id = str(resume["id"])
    resume_version = int(resume.get("version_number", 1))
    parsed_profile = resume.get("parsed_profile")
    if isinstance(parsed_profile, str):
        profile_text = parsed_profile
    elif isinstance(parsed_profile, dict):
        profile_text = json.dumps(parsed_profile) if parsed_profile else ""
    else:
        profile_text = ""
    text = "\n".join(
        part
        for part in (
            str(resume.get("parsed_text") or ""),
            profile_text,
        )
        if part
    )
    if not text.strip():
        text = ""

    mandatory = [
        str(skill).strip()
        for skill in (job.get("mandatory_skills") or [])
        if str(skill).strip()
    ]
    optional = [
        str(skill).strip()
        for skill in (job.get("optional_skills") or [])
        if str(skill).strip()
    ]
    education_requirements = [
        str(item).strip()
        for item in (job.get("education_requirements") or [])
        if str(item).strip()
    ]

    evidence: list[MatchEvidence] = []
    missing: list[str] = []
    warnings: list[str] = []
    mandatory_matches = 0
    for requirement in mandatory:
        evidence_line = extract_evidence(text, requirement)
        if evidence_line and has_skill(text, requirement):
            mandatory_matches += 1
            evidence.append(
                MatchEvidence(
                    requirement=requirement,
                    resume_evidence=evidence_line,
                )
            )
        else:
            missing.append(requirement)

    optional_matches = 0
    for requirement in optional:
        evidence_line = extract_evidence(text, requirement)
        if evidence_line and has_skill(text, requirement):
            optional_matches += 1
            evidence.append(
                MatchEvidence(
                    requirement=requirement,
                    resume_evidence=evidence_line,
                )
            )
        else:
            missing.append(requirement)

    mandatory_score = ratio(mandatory_matches, len(mandatory))
    optional_score = ratio(optional_matches, len(optional))

    title = str(job.get("job_title") or "").lower()
    title_terms = {
        term for term in re.findall(r"[a-z0-9+#.]+", title) if len(term) >= 3
    }
    title_matches = sum(
        1
        for term in title_terms
        if re.search(rf"(?<![a-z0-9]){re.escape(term)}", text.lower())
    )
    title_score = ratio(title_matches, len(title_terms))

    project_score = 0.0
    project_terms = mandatory + optional
    if project_terms:
        project_matches = sum(1 for term in project_terms if has_skill(text, term))
        project_score = ratio(project_matches, len(project_terms))

    resume_experience = extract_experience_years(text)
    experience_min = job.get("experience_min_years")
    experience_max = job.get("experience_max_years")
    experience_score = 1.0
    experience_hard_fail = False
    if isinstance(experience_min, int):
        if resume_experience is None:
            experience_score = 0.0
            warnings.append(
                "Resume does not contain explicit years of experience; "
                "manual review required"
            )
        else:
            experience_score = (
                1.0
                if resume_experience >= experience_min
                else round(
                    resume_experience / experience_min,
                    4,
                )
            )
            experience_hard_fail = resume_experience < experience_min
            if experience_hard_fail:
                missing.append(
                    f"Minimum experience: {experience_min} years "
                    f"(resume indicates {resume_experience})"
                )
    if (
        isinstance(experience_max, int)
        and resume_experience is not None
        and resume_experience > experience_max
    ):
        warnings.append(
            f"Resume indicates {resume_experience} years, above stated maximum "
            f"{experience_max}"
        )

    education_score = 1.0
    education_hard_fail = False
    if education_requirements:
        education_matches = 0
        for requirement in education_requirements:
            evidence_line = extract_evidence(text, requirement)
            if evidence_line:
                education_matches += 1
                evidence.append(
                    MatchEvidence(
                        requirement=requirement,
                        resume_evidence=evidence_line,
                    )
                )
            else:
                missing.append(requirement)
                warnings.append(
                    f"Education requirement '{requirement}' has no supported "
                    "resume evidence"
                )
        education_score = ratio(education_matches, len(education_requirements))
        education_hard_fail = education_matches == 0

    hard_eligible = (
        mandatory_score == 1.0 and not experience_hard_fail and not education_hard_fail
    )
    overall = round(
        (
            mandatory_score * 0.35
            + optional_score * 0.15
            + project_score * 0.15
            + experience_score * 0.20
            + education_score * 0.10
            + title_score * 0.05
        )
        * (0.75 if not hard_eligible else 1.0),
        4,
    )
    overall = min(1.0, max(0.0, overall))
    if not text.strip():
        warnings.append("Resume text is empty or malformed")
        overall = 0.0

    if not hard_eligible:
        warnings.append(
            "Hard eligibility failure cannot be hidden by the overall score"
        )

    return MatchResult(
        resume_id=resume_id,
        resume_version=resume_version,
        overall_score=overall,
        hard_eligible=hard_eligible,
        components={
            "mandatory_skills": mandatory_score,
            "optional_skills": optional_score,
            "project_relevance": project_score,
            "experience": round(experience_score, 4),
            "education": education_score,
            "role_title": title_score,
        },
        matched_evidence=evidence,
        missing_requirements=list(dict.fromkeys(missing)),
        warnings=list(dict.fromkeys(warnings)),
    )
