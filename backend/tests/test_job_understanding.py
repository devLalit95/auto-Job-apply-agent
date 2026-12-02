from __future__ import annotations

import asyncio

from app.api.job_understanding import DeterministicJobProvider
from app.api.routes.jobs import is_valid_email, reclassify_no_reply


def extract(text: str):
    return asyncio.run(DeterministicJobProvider().extract(text))


def test_extracts_job_fields_and_visible_recruiter_email() -> None:
    result = extract(
        "Company: Example Corp\n"
        "Position: Senior Python Engineer\n"
        "Work from home\n"
        "Send your resume to careers@example.com.\n"
    )

    assert result.company_name == "Example Corp"
    assert result.job_title == "Senior Python Engineer"
    assert result.work_mode == "remote"
    assert result.application_method == "email"
    assert len(result.recruiter_emails) == 1
    assert result.recruiter_emails[0].email == "careers@example.com"
    assert "careers@example.com" in result.recruiter_emails[0].source_excerpt


def test_extracts_obfuscated_candidate_without_guessing() -> None:
    result = extract("Recruiter contact: hr-team [at] example [dot] com")

    assert len(result.recruiter_emails) == 1
    assert result.recruiter_emails[0].email == "hr-team@example.com"
    assert "[at]" in result.recruiter_emails[0].source_excerpt
    assert result.recruiter_emails[0].confidence == 0.70


def test_detects_portal_and_sensitive_document_risks() -> None:
    result = extract(
        "Apply on the careers portal only.\n"
        "Send your Aadhaar and bank password after applying."
    )

    assert result.is_explicitly_portal_only
    assert result.application_method == "portal"
    assert result.requires_sensitive_documents
    assert "PORTAL_ONLY" in result.risk_flags
    assert "SENSITIVE_DOCUMENT_REQUEST" in result.risk_flags


def test_payment_request_is_blocked_as_a_risk() -> None:
    result = extract("A processing fee is required before your application.")

    assert result.requires_payment
    assert "PAYMENT_REQUEST" in result.risk_flags


def test_no_reply_and_email_validation_rules() -> None:
    assert reclassify_no_reply("no-reply@example.com")
    assert reclassify_no_reply("noreply@example.com")
    assert is_valid_email("recruiter@example.com")
    assert not is_valid_email("not-an-email")
