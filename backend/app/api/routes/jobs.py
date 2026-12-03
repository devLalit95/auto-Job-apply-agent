from __future__ import annotations

from datetime import datetime
from typing import cast
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.dependencies import AuthenticatedUser, get_current_user
from app.api.job_understanding import extract_job
from app.api.resume_matching import MATCHER_VERSION, MatchResult, calculate_match
from app.api.supabase import rest_headers, supabase_url

router = APIRouter(prefix="/jobs", tags=["jobs"])
current_user = Depends(get_current_user)


class RecruiterContact(BaseModel):
    id: UUID
    email: str
    contact_type: str | None
    source_excerpt: str
    source_location: str | None
    syntax_valid: bool
    domain_check_status: str
    user_verified: bool
    created_at: datetime


class Job(BaseModel):
    id: UUID
    job_post_id: UUID
    company_name: str | None
    job_title: str | None
    description: str | None
    location: str | None
    work_mode: str | None
    employment_type: str | None
    experience_min_years: int | None
    experience_max_years: int | None
    mandatory_skills: list[str]
    optional_skills: list[str]
    education_requirements: list[str]
    application_method: str | None
    deadline: datetime | None
    risk_flags: list[str]
    extraction_confidence: float | None
    created_at: datetime
    updated_at: datetime


class JobDetails(BaseModel):
    job: Job
    recruiter_contacts: list[RecruiterContact]


class StoredMatch(BaseModel):
    id: UUID
    job_id: UUID
    resume_id: UUID
    resume_version: int
    overall_score: float
    hard_eligible: bool
    score_breakdown: dict[str, float]
    matched_evidence: list[dict[str, str]]
    missing_requirements: list[str]
    warnings: list[str]
    matcher_version: str
    manual_override: bool
    override_reason: str | None
    created_at: datetime


class MatchOverride(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manual_override: bool = True
    override_reason: str | None = Field(default=None, max_length=1000)


class JobCorrection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: str | None = None
    job_title: str | None = None
    description: str | None = None
    location: str | None = None
    work_mode: str | None = None
    employment_type: str | None = None
    experience_min_years: int | None = Field(default=None, ge=0)
    experience_max_years: int | None = Field(default=None, ge=0)
    mandatory_skills: list[str] | None = None
    optional_skills: list[str] | None = None
    education_requirements: list[str] | None = None
    application_method: str | None = None
    risk_flags: list[str] | None = None


async def _get_job_post(
    client: httpx.AsyncClient,
    user: AuthenticatedUser,
    job_post_id: UUID,
) -> dict[str, object]:
    response = await client.get(
        supabase_url("/rest/v1/job_posts"),
        params={
            "select": "id,original_text,extracted_text,extraction_status",
            "id": f"eq.{job_post_id}",
        },
        headers=rest_headers(user),
    )
    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve job post",
        )
    rows = response.json()
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job post not found",
        )
    return cast(dict[str, object], rows[0])


@router.post("/job-posts/{job_post_id}/understand", response_model=JobDetails)
@router.post("/{job_post_id}/reprocess", response_model=JobDetails)
async def understand_job_post(
    job_post_id: UUID,
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            post = await _get_job_post(client, user, job_post_id)
            source_text = cast(
                str,
                post.get("extracted_text") or post.get("original_text") or "",
            )
            extraction = await extract_job(source_text)

            existing = await client.get(
                supabase_url("/rest/v1/jobs"),
                params={"select": "*", "job_post_id": f"eq.{job_post_id}"},
                headers=rest_headers(user),
            )
            if existing.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to check existing job understanding",
                )
            existing_rows = existing.json()
            if isinstance(existing_rows, list) and existing_rows:
                job_row = cast(dict[str, object], existing_rows[0])
                job_id = UUID(str(job_row["id"]))
                patch = await client.patch(
                    supabase_url("/rest/v1/jobs"),
                    params={"id": f"eq.{job_id}"},
                    headers=rest_headers(user) | {"Prefer": "return=representation"},
                    json={
                        "company_name": extraction.company_name,
                        "job_title": extraction.job_title,
                        "description": source_text,
                        "location": extraction.location,
                        "work_mode": extraction.work_mode,
                        "employment_type": extraction.job_type,
                        "experience_min_years": extraction.experience_min_years,
                        "experience_max_years": extraction.experience_max_years,
                        "mandatory_skills": extraction.mandatory_skills,
                        "optional_skills": extraction.optional_skills,
                        "education_requirements": extraction.education_requirements,
                        "application_method": extraction.application_method,
                        "risk_flags": extraction.risk_flags,
                        "extraction_confidence": (
                            0.75
                            if extraction.recruiter_emails or extraction.job_title
                            else 0.4
                        ),
                    },
                )
                if patch.status_code not in (200, 204):
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Unable to refresh job understanding",
                    )
                patched = patch.json() if patch.status_code != 204 else []
                if isinstance(patched, list) and patched:
                    job_row = cast(dict[str, object], patched[0])
                await client.delete(
                    supabase_url("/rest/v1/recruiter_contacts"),
                    params={"job_id": f"eq.{job_id}"},
                    headers=rest_headers(user),
                )
            else:
                insert = await client.post(
                    supabase_url("/rest/v1/jobs"),
                    headers=rest_headers(user) | {"Prefer": "return=representation"},
                    json={
                        "user_id": user.id,
                        "job_post_id": str(job_post_id),
                        "company_name": extraction.company_name,
                        "job_title": extraction.job_title,
                        "description": source_text,
                        "location": extraction.location,
                        "work_mode": extraction.work_mode,
                        "employment_type": extraction.job_type,
                        "experience_min_years": extraction.experience_min_years,
                        "experience_max_years": extraction.experience_max_years,
                        "mandatory_skills": extraction.mandatory_skills,
                        "optional_skills": extraction.optional_skills,
                        "education_requirements": extraction.education_requirements,
                        "application_method": extraction.application_method,
                        "risk_flags": extraction.risk_flags,
                        "extraction_confidence": (
                            0.75
                            if extraction.recruiter_emails or extraction.job_title
                            else 0.4
                        ),
                    },
                )
                if insert.status_code not in (200, 201):
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Unable to save job understanding",
                    )
                inserted = insert.json()
                if not isinstance(inserted, list) or not inserted:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Invalid job understanding response",
                    )
                job_row = cast(dict[str, object], inserted[0])

            job_id = UUID(str(job_row["id"]))
            contacts: list[dict[str, object]] = []
            for candidate in extraction.recruiter_emails:
                email_lower = candidate.email.lower()
                if reclassify_no_reply(email_lower):
                    contact_type = "no-reply"
                elif any(term in email_lower for term in ("career", "hr", "talent")):
                    contact_type = "hr"
                else:
                    contact_type = "recruiter"
                inserted = await client.post(
                    supabase_url("/rest/v1/recruiter_contacts"),
                    headers=rest_headers(user) | {"Prefer": "return=representation"},
                    json={
                        "user_id": user.id,
                        "job_id": str(job_id),
                        "email": candidate.email,
                        "contact_type": contact_type,
                        "source_excerpt": candidate.source_excerpt,
                        "source_location": candidate.source_location,
                        "syntax_valid": is_valid_email(candidate.email),
                        "domain_check_status": "NOT_CHECKED",
                        "user_verified": False,
                    },
                )
                if inserted.status_code not in (200, 201):
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Unable to save recruiter contact evidence",
                    )
                rows = inserted.json()
                if isinstance(rows, list):
                    contacts.extend(
                        cast(list[dict[str, object]], rows),
                    )

            return {"job": job_row, "recruiter_contacts": contacts}
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job understanding service unavailable",
        ) from exc


def reclassify_no_reply(email: str) -> bool:
    return "noreply" in email or "no-reply" in email


def is_valid_email(email: str) -> bool:
    if len(email) > 254 or email.count("@") != 1:
        return False
    local, domain = email.rsplit("@", 1)
    if not local or len(local) > 64 or "." not in domain:
        return False
    return all(part and len(part) <= 63 for part in domain.split("."))


@router.post("/{job_id}/match")
async def match_job_resumes(
    job_id: UUID,
    user: AuthenticatedUser = current_user,
) -> list[dict[str, object]]:
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            job_response = await client.get(
                supabase_url("/rest/v1/jobs"),
                params={"select": "*", "id": f"eq.{job_id}"},
                headers=rest_headers(user),
            )
            resume_response = await client.get(
                supabase_url("/rest/v1/resumes"),
                params={
                    "select": (
                        "id,version_number,parsed_text,parsed_profile,"
                        "original_filename,parser_version,status,is_active"
                    ),
                    "status": "eq.READY",
                    "is_active": "eq.true",
                    "order": "version_number.desc",
                },
                headers=rest_headers(user),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Resume matching service unavailable",
        ) from exc

    if job_response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve job for matching",
        )
    jobs = job_response.json()
    if not isinstance(jobs, list) or len(jobs) != 1 or not isinstance(jobs[0], dict):
        raise HTTPException(status_code=404, detail="Job not found")
    if resume_response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve resumes for matching",
        )
    resumes = resume_response.json()
    if not isinstance(resumes, list) or not all(
        isinstance(resume, dict) for resume in resumes
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid resume list response",
        )
    if not resumes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No ready resumes available",
        )

    job = cast(dict[str, object], jobs[0])
    persisted: list[dict[str, object]] = []
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            await client.delete(
                supabase_url("/rest/v1/resume_match_results"),
                params={"job_id": f"eq.{job_id}"},
                headers=rest_headers(user),
            )
            for resume in cast(list[dict[str, object]], resumes):
                result: MatchResult = calculate_match(job, resume)
                response = await client.post(
                    supabase_url("/rest/v1/resume_match_results"),
                    headers=rest_headers(user) | {"Prefer": "return=representation"},
                    json={
                        "user_id": user.id,
                        "job_id": str(job_id),
                        "resume_id": result.resume_id,
                        "resume_version": result.resume_version,
                        "overall_score": result.overall_score,
                        "hard_eligible": result.hard_eligible,
                        "score_breakdown": result.components,
                        "matched_evidence": [
                            evidence.model_dump()
                            for evidence in result.matched_evidence
                        ],
                        "missing_requirements": result.missing_requirements,
                        "warnings": result.warnings,
                        "matcher_version": MATCHER_VERSION,
                        "manual_override": False,
                        "override_reason": None,
                    },
                )
                if response.status_code not in (200, 201):
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Unable to persist resume match result",
                    )
                rows = response.json()
                if not isinstance(rows, list) or not rows:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Invalid persisted match response",
                    )
                persisted.append(cast(dict[str, object], rows[0]))
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Resume matching service unavailable",
        ) from exc

    persisted.sort(
        key=lambda row: (
            bool(row.get("hard_eligible")),
            float(cast(int | float, row["overall_score"]))
            if isinstance(row.get("overall_score"), int | float)
            else 0.0,
        ),
        reverse=True,
    )
    return persisted


@router.get("/{job_id}/matches")
async def list_job_matches(
    job_id: UUID,
    user: AuthenticatedUser = current_user,
) -> list[dict[str, object]]:
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                supabase_url("/rest/v1/resume_match_results"),
                params={
                    "select": "*",
                    "job_id": f"eq.{job_id}",
                    "order": "overall_score.desc",
                },
                headers=rest_headers(user),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Resume matching service unavailable",
        ) from exc
    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve resume matches",
        )
    rows = response.json()
    if not isinstance(rows, list):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid resume match response",
        )
    return cast(list[dict[str, object]], rows)


@router.patch("/matches/{match_id}")
async def override_match(
    match_id: UUID,
    changes: MatchOverride,
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.patch(
                supabase_url("/rest/v1/resume_match_results"),
                params={"id": f"eq.{match_id}"},
                headers=rest_headers(user) | {"Prefer": "return=representation"},
                json={
                    "manual_override": changes.manual_override,
                    "override_reason": changes.override_reason,
                },
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Resume matching service unavailable",
        ) from exc
    if response.status_code not in (200, 204):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to override resume match",
        )
    rows = response.json() if response.status_code != 204 else []
    if not isinstance(rows, list) or not rows:
        raise HTTPException(status_code=404, detail="Match result not found")
    return cast(dict[str, object], rows[0])


@router.get("/{job_id}", response_model=JobDetails)
async def get_job(
    job_id: UUID,
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            job_response = await client.get(
                supabase_url("/rest/v1/jobs"),
                params={"select": "*", "id": f"eq.{job_id}"},
                headers=rest_headers(user),
            )
            contact_response = await client.get(
                supabase_url("/rest/v1/recruiter_contacts"),
                params={"select": "*", "job_id": f"eq.{job_id}"},
                headers=rest_headers(user),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job understanding service unavailable",
        ) from exc
    if job_response.status_code != 200 or contact_response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve job understanding",
        )
    rows = job_response.json()
    if not isinstance(rows, list) or len(rows) != 1:
        raise HTTPException(status_code=404, detail="Job understanding not found")
    contacts = contact_response.json()
    if not isinstance(contacts, list):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid recruiter contact response",
        )
    return {
        "job": cast(dict[str, object], rows[0]),
        "recruiter_contacts": cast(list[dict[str, object]], contacts),
    }


@router.patch("/{job_id}", response_model=JobDetails)
async def correct_job(
    job_id: UUID,
    changes: JobCorrection,
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    body = changes.model_dump(exclude_unset=True)
    if not body:
        raise HTTPException(status_code=422, detail="No correction fields supplied")
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.patch(
                supabase_url("/rest/v1/jobs"),
                params={"id": f"eq.{job_id}"},
                headers=rest_headers(user) | {"Prefer": "return=representation"},
                json=body,
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job understanding service unavailable",
        ) from exc
    if response.status_code not in (200, 204):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to correct job understanding",
        )
    return await get_job(job_id, user)
