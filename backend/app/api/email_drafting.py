from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

TEMPLATE_VERSION = "application-email-template/1"
MAX_SUBJECT_LENGTH = 180
MAX_BODY_LENGTH = 10_000


@dataclass(frozen=True)
class EmailDraftContent:
    subject: str
    body_text: str
    warnings: tuple[str, ...]


def _clean(value: object, fallback: str) -> str:
    if not isinstance(value, str):
        return fallback
    cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", value)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or fallback


def create_draft(job: dict[str, object]) -> EmailDraftContent:
    """Create a factual, deterministic template without making candidate claims."""
    role = _clean(job.get("job_title"), "the open position")
    company = _clean(job.get("company_name"), "your organization")
    subject = f"Application for {role} at {company}"
    if len(subject) > MAX_SUBJECT_LENGTH:
        subject = subject[: MAX_SUBJECT_LENGTH - 1].rstrip() + "…"

    body = (
        f"Dear {company} hiring team,\n\n"
        f"I am writing to apply for the {role} position at {company}. "
        "My resume is available for your review. I would welcome the "
        "opportunity to discuss how my experience may fit the role.\n\n"
        "Thank you for your time and consideration.\n\n"
        "Kind regards,\n"
        "[Your name]"
    )
    warnings = (
        "Template draft uses only the job title and company supplied for this job.",
        "Review and personalize the draft before sending; no candidate "
        "qualifications are asserted.",
    )
    return EmailDraftContent(
        subject=subject[:MAX_SUBJECT_LENGTH],
        body_text=body[:MAX_BODY_LENGTH],
        warnings=warnings,
    )


def content_hash(to_email: str, subject: str, body_text: str) -> str:
    canonical = "\n".join((to_email.strip().lower(), subject, body_text))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_edit(subject: str, body_text: str) -> tuple[str, str]:
    subject = subject.strip()
    body_text = body_text.strip()
    if not subject or len(subject) > MAX_SUBJECT_LENGTH:
        raise ValueError(
            f"Subject must be between 1 and {MAX_SUBJECT_LENGTH} characters"
        )
    if not body_text or len(body_text) > MAX_BODY_LENGTH:
        raise ValueError(f"Body must be between 1 and {MAX_BODY_LENGTH} characters")
    if "\x00" in subject or "\x00" in body_text:
        raise ValueError("Draft cannot contain null characters")
    return subject, body_text
