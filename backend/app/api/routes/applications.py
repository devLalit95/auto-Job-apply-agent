from __future__ import annotations

import re
from typing import cast
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.api.dependencies import AuthenticatedUser, get_current_user
from app.api.email_drafting import (
    TEMPLATE_VERSION,
    content_hash,
    create_draft,
    validate_edit,
)
from app.api.supabase import rest_headers, supabase_url

router = APIRouter(prefix="/applications", tags=["applications"])
current_user = Depends(get_current_user)


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    resume_id: UUID
    recipient_email: str = Field(min_length=3, max_length=254)
    override_no_reply: bool = False

    @field_validator("recipient_email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip()
        if not re.fullmatch(
            r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
            r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
            r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+",
            value,
        ):
            raise ValueError("Enter a valid recipient email address")
        return value


class DraftEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: str = Field(min_length=1, max_length=180)
    body_text: str = Field(min_length=1, max_length=10_000)


async def _one_row(
    client: httpx.AsyncClient,
    path: str,
    params: dict[str, str],
    user: AuthenticatedUser,
    not_found: str,
) -> dict[str, object]:
    response = await client.get(
        supabase_url(path),
        params=params,
        headers=rest_headers(user),
    )
    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unable to retrieve {not_found}",
        )
    rows = response.json()
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise HTTPException(status_code=404, detail=f"{not_found} not found")
    return cast(dict[str, object], rows[0])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_application_draft(
    payload: ApplicationCreate,
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            job = await _one_row(
                client,
                "/rest/v1/jobs",
                {"select": "*", "id": f"eq.{payload.job_id}"},
                user,
                "Job",
            )
            resume = await _one_row(
                client,
                "/rest/v1/resumes",
                {
                    "select": (
                        "id,version_number,sha256,parsed_text,parsed_profile,"
                        "status,is_active"
                    ),
                    "id": f"eq.{payload.resume_id}",
                    "status": "eq.READY",
                    "is_active": "eq.true",
                },
                user,
                "Active resume",
            )
            if not isinstance(resume.get("version_number"), int):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Resume version is invalid",
                )
            if not isinstance(resume.get("sha256"), str):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Resume content hash is unavailable",
                )

            email = str(payload.recipient_email).strip().lower()
            contact = await _one_row(
                client,
                "/rest/v1/recruiter_contacts",
                {
                    "select": "id,email,syntax_valid,contact_type",
                    "job_id": f"eq.{payload.job_id}",
                    "email": f"eq.{email}",
                },
                user,
                "Selected recruiter contact",
            )
            if (
                not contact.get("syntax_valid")
                or str(contact.get("email", "")).lower() != email
            ):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=(
                        "Recipient must be a source-backed recruiter contact "
                        "for this job"
                    ),
                )
            contact_type = str(contact.get("contact_type") or "").lower()
            if (
                "noreply" in email or "no-reply" in email or contact_type == "no-reply"
            ) and not payload.override_no_reply:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="No-reply contacts require an explicit override",
                )

            confirmation = await client.patch(
                supabase_url("/rest/v1/recruiter_contacts"),
                params={"id": f"eq.{contact['id']}"},
                headers=rest_headers(user) | {"Prefer": "return=minimal"},
                json={"user_verified": True},
            )
            if confirmation.status_code not in (200, 204):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to confirm selected recruiter contact",
                )

            generated = create_draft(job)
            digest = content_hash(email, generated.subject, generated.body_text)
            application_response = await client.post(
                supabase_url("/rest/v1/applications"),
                headers=rest_headers(user) | {"Prefer": "return=representation"},
                json={
                    "user_id": user.id,
                    "job_id": str(payload.job_id),
                    "selected_resume_id": str(payload.resume_id),
                    "selected_resume_version": resume["version_number"],
                    "selected_resume_sha256": resume["sha256"],
                    "recipient_email": email,
                    "status": "DRAFT_READY",
                },
            )
            if application_response.status_code not in (200, 201):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to create application",
                )
            applications = application_response.json()
            if (
                not isinstance(applications, list)
                or len(applications) != 1
                or not isinstance(applications[0], dict)
            ):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Invalid application response",
                )
            application = cast(dict[str, object], applications[0])
            draft_response = await client.post(
                supabase_url("/rest/v1/email_drafts"),
                headers=rest_headers(user) | {"Prefer": "return=representation"},
                json={
                    "user_id": user.id,
                    "application_id": application["id"],
                    "to_email": email,
                    "subject": generated.subject,
                    "body_text": generated.body_text,
                    "draft_version": 1,
                    "model_provider": "local-template",
                    "model_name": "none",
                    "prompt_version": TEMPLATE_VERSION,
                    "content_hash": digest,
                    "source_metadata": {
                        "job_id": str(payload.job_id),
                        "resume_id": str(payload.resume_id),
                        "resume_version": resume["version_number"],
                        "resume_sha256": resume["sha256"],
                        "warnings": list(generated.warnings),
                    },
                },
            )
            if draft_response.status_code not in (200, 201):
                cleanup = await client.delete(
                    supabase_url("/rest/v1/applications"),
                    params={"id": f"eq.{application['id']}"},
                    headers=rest_headers(user),
                )
                if cleanup.status_code not in (200, 204):
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=(
                            "Unable to save email draft and failed to clean up "
                            "the incomplete application"
                        ),
                    )
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to save email draft",
                )
            drafts = draft_response.json()
            if (
                not isinstance(drafts, list)
                or len(drafts) != 1
                or not isinstance(drafts[0], dict)
            ):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Invalid email draft response",
                )
            return {
                "application": application,
                "draft": cast(dict[str, object], drafts[0]),
                "warnings": list(generated.warnings),
            }
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Application drafting service unavailable",
        ) from exc


@router.patch("/{application_id}/draft")
async def edit_application_draft(
    application_id: UUID,
    changes: DraftEdit,
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    try:
        subject, body_text = validate_edit(changes.subject, changes.body_text)
        async with httpx.AsyncClient(timeout=20.0) as client:
            application = await _one_row(
                client,
                "/rest/v1/applications",
                {
                    "select": "id,recipient_email",
                    "id": f"eq.{application_id}",
                },
                user,
                "Application",
            )
            drafts_response = await client.get(
                supabase_url("/rest/v1/email_drafts"),
                params={
                    "select": "*",
                    "application_id": f"eq.{application_id}",
                    "order": "draft_version.desc",
                    "limit": "1",
                },
                headers=rest_headers(user),
            )
            if drafts_response.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to retrieve current email draft",
                )
            drafts = drafts_response.json()
            if not isinstance(drafts, list) or len(drafts) != 1:
                raise HTTPException(status_code=404, detail="Email draft not found")
            current = cast(dict[str, object], drafts[0])
            version = current.get("draft_version")
            if not isinstance(version, int):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Current draft version is invalid",
                )
            email = str(application["recipient_email"])
            response = await client.post(
                supabase_url("/rest/v1/email_drafts"),
                headers=rest_headers(user) | {"Prefer": "return=representation"},
                json={
                    "user_id": user.id,
                    "application_id": str(application_id),
                    "to_email": email,
                    "subject": subject,
                    "body_text": body_text,
                    "draft_version": version + 1,
                    "model_provider": "user-edited",
                    "model_name": "none",
                    "prompt_version": current["prompt_version"],
                    "content_hash": content_hash(email, subject, body_text),
                    "source_metadata": current.get("source_metadata", {}),
                },
            )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Application drafting service unavailable",
        ) from exc
    if response.status_code not in (200, 201):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to save edited email draft",
        )
    rows = response.json()
    if not isinstance(rows, list) or len(rows) != 1:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid edited draft response",
        )
    return cast(dict[str, object], rows[0])


@router.post("/{application_id}/draft/regenerate")
async def regenerate_application_draft(
    application_id: UUID,
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            application = await _one_row(
                client,
                "/rest/v1/applications",
                {
                    "select": "id,job_id,recipient_email,selected_resume_id,"
                    "selected_resume_version,selected_resume_sha256",
                    "id": f"eq.{application_id}",
                },
                user,
                "Application",
            )
            job = await _one_row(
                client,
                "/rest/v1/jobs",
                {
                    "select": "*",
                    "id": f"eq.{application['job_id']}",
                },
                user,
                "Job",
            )
            existing_response = await client.get(
                supabase_url("/rest/v1/email_drafts"),
                params={
                    "select": "draft_version",
                    "application_id": f"eq.{application_id}",
                    "order": "draft_version.desc",
                    "limit": "1",
                },
                headers=rest_headers(user),
            )
            if existing_response.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to retrieve current email draft",
                )
            existing = existing_response.json()
            if not isinstance(existing, list) or len(existing) != 1:
                raise HTTPException(status_code=404, detail="Email draft not found")
            current_version = existing[0].get("draft_version")
            if not isinstance(current_version, int):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Current draft version is invalid",
                )
            generated = create_draft(job)
            email = str(application["recipient_email"])
            response = await client.post(
                supabase_url("/rest/v1/email_drafts"),
                headers=rest_headers(user) | {"Prefer": "return=representation"},
                json={
                    "user_id": user.id,
                    "application_id": str(application_id),
                    "to_email": email,
                    "subject": generated.subject,
                    "body_text": generated.body_text,
                    "draft_version": current_version + 1,
                    "model_provider": "local-template",
                    "model_name": "none",
                    "prompt_version": TEMPLATE_VERSION,
                    "content_hash": content_hash(
                        email, generated.subject, generated.body_text
                    ),
                    "source_metadata": {
                        "job_id": str(application["job_id"]),
                        "resume_id": str(application["selected_resume_id"]),
                        "resume_version": application["selected_resume_version"],
                        "resume_sha256": application["selected_resume_sha256"],
                        "warnings": list(generated.warnings),
                    },
                },
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Application drafting service unavailable",
        ) from exc
    if response.status_code not in (200, 201):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to regenerate email draft",
        )
    rows = response.json()
    if not isinstance(rows, list) or len(rows) != 1:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid regenerated draft response",
        )
    return cast(dict[str, object], rows[0])
