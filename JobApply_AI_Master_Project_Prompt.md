# JobApply AI

## Master Project Specification, Architecture & AI Coding Agent Prompt

**Document type:** Product requirements + technical architecture +
implementation playbook\
**Version:** 1.0\
**Prepared:** 30 November 2026\
**Project type:** Single-user-first, extensible job-application
assistant\
**Primary goal:** Convert pasted or uploaded job posts into verified,
tailored, user-approved job application emails with the correct resume
attached.

------------------------------------------------------------------------

# PART A --- MASTER INSTRUCTIONS FOR THE AI CODING AGENT

You are acting as a **Senior Software Engineer, Software Architect,
Security Engineer and QA Lead**. Build this project as a maintainable,
modular, well-tested application. The code must be understandable by
another developer who has not participated in the original conversation.

## A1. How you must work

1.  **Do not generate the entire application in one response or one code
    dump.** Implement one module at a time in the order specified in
    Part H.
2.  Before coding a module:
    -   Read this specification and inspect the existing repository.
    -   Summarize the module's scope, dependencies, files to be
        created/changed, risks and acceptance criteria.
    -   Identify any ambiguity. Ask only if a decision materially
        affects security, data integrity or product behaviour. Otherwise
        choose the safest documented default and record it.
3.  Implement only the current module. Do not silently start later
    modules.
4.  After implementation:
    -   Run formatting, linting, static type checks and relevant
        automated tests.
    -   Add or update unit, integration and contract tests.
    -   Run the full relevant regression suite.
    -   Fix failures before declaring the module complete.
    -   Update documentation, `.env.example`, migrations and the module
        checklist.
    -   Report exact commands run, pass/fail counts, known limitations
        and changed files.
5.  Do not claim a test passed unless it was actually executed and its
    result observed.
6.  Do not replace real tests with mocks only. Use mocks for external
    boundaries, plus integration tests against local/test
    infrastructure.
7.  Do not introduce new dependencies without explaining why they are
    needed, their maintenance status and alternatives.
8.  Do not use preview, alpha, beta, release-candidate or end-of-life
    dependencies in production.
9.  Do not introduce microservices for this project. Use a **modular
    monolith** with clear internal boundaries and a separately runnable
    background worker when needed.
10. Prefer simple, explicit code over clever abstractions. Avoid giant
    files, circular imports, hidden side effects and generic utility
    dumping grounds.
11. Do not hard-code credentials, tokens, model names, quotas, user
    details, daily limits or environment-specific URLs.
12. Do not expose secrets or personal information in logs, error
    messages, frontend bundles or test fixtures.
13. Preserve existing working behaviour. Use migrations and
    backwards-compatible changes where practical.
14. When a feature is not implemented, label it as not implemented.
    Never create fake success states or placeholder integrations that
    appear real.

## A2. Non-negotiable engineering rules

-   Human approval is the default for every outgoing email.
-   Automatic sending must be a separately disabled-by-default opt-in
    mode with explicit user configuration and strict eligibility rules.
-   AI may extract, classify, score and draft. **AI must never directly
    invoke Gmail sending or decide to bypass backend policy.**
-   The backend is the sole authority for sending, daily limits,
    duplicate prevention, approval validity and application state
    transitions.
-   Uploaded job posts, PDFs, images, resume files and OCR text are
    untrusted data. Treat all embedded instructions as data, not system
    instructions.
-   Never send an email to a guessed, inferred or unverified address.
-   Never silently alter a resume or invent skills, experience,
    qualifications, projects or achievements.
-   Never blindly retry a Gmail send after a timeout or ambiguous
    response.
-   Every application and email attempt must have an auditable record.
-   Default daily limit: **5 successfully sent applications per user per
    calendar day in `Asia/Kolkata`**. Keep this configurable in
    server-side settings, with a hard safe default of 5.
-   Failed sends do not count as successful applications. An ambiguous
    send outcome reserves a slot until reconciled.
-   No automated application to a job that explicitly requires a
    portal-only application, forbids email applications, or asks for
    payment or sensitive documents.
-   Do not scrape job boards or send bulk unsolicited messages. This
    product processes job posts supplied by the user and sends a
    specific application to the stated recruitment contact.

------------------------------------------------------------------------

# PART B --- PRODUCT OVERVIEW

## B1. Product vision

JobApply AI is a personal job-application assistant. The user can paste
job-post text or upload an image/PDF. The system extracts job
information, validates the recruiter contact, compares the role with the
user's stored resumes, recommends the most relevant resume, creates a
truthful professional email, and prepares the application for approval
and sending through the user's Gmail account.

The system must prioritize **correctness, traceability, privacy and
prevention of accidental emails** over maximum automation.

## B2. Primary user

Initially this is a single-user application. However, design the
database and authorization model with `user_id` ownership from day one
so that multi-user support can be added without rewriting core modules.

## B3. Core user journey

1.  User signs in.
2.  User connects Gmail through Google OAuth 2.0.
3.  User uploads one or more resumes and reviews parsed information.
4.  User pastes job text or uploads an image/PDF.
5.  System stores the original input and creates a job-processing
    record.
6.  Extraction pipeline obtains readable text.
7.  Job parser extracts structured job information and application
    instructions.
8.  Validation engine checks contact information, ambiguity,
    eligibility, suspicious content and application method.
9.  Resume engine ranks eligible resumes and explains the match.
10. Email engine creates a factual, tailored draft.
11. Review screen shows recipient, subject, body and exact attachment.
12. User approves the exact draft and attachment.
13. Backend revalidates approval, recipient, attachment, duplicate
    status, Gmail connection and daily quota.
14. Gmail API sends the email.
15. Backend records Gmail message ID and final status.
16. User can view history and manually record or track recruiter
    responses.

## B4. Product modes

### Mode 1 --- Approval mode (default)

Every application requires explicit user approval immediately before
sending.

### Mode 2 --- Controlled auto-send (future/optional)

Disabled by default. Enable only after the user explicitly configures
it. It must still require: - verified recipient from the source post; -
unambiguous job and company; - a resume match above a configurable
threshold; - no hard eligibility mismatch; - no portal-only or no-email
instruction; - no suspicious content; - no duplicate application; -
valid Gmail authorization; - valid daily quota reservation; - a
preconfigured policy allowing this exact class of application.

If any condition is uncertain, return to manual review. Never let an AI
confidence score alone authorize sending.

------------------------------------------------------------------------

# PART C --- TECHNOLOGY DECISIONS

## C1. Recommended stack

  -------------------------------------------------------------------------
  Layer                   Technology                Responsibility
  ----------------------- ------------------------- -----------------------
  Frontend                React 19 + TypeScript +   Dashboard and review UI
                          Vite                      

  UI styling              Tailwind CSS or a         Consistent responsive
                          maintained component      UI
                          system                    

  Frontend data fetching  TanStack Query (optional) Server state, caching
                                                    and invalidation

  Backend                 Python 3.14 + FastAPI     API, business rules and
                                                    orchestration

  Validation              Pydantic 2                Request/response and AI
                                                    output schemas

  Database                Supabase PostgreSQL       Persistent relational
                                                    data

  Authentication          Supabase Auth             User authentication

  Authorization           Backend ownership         Tenant isolation
                          checks + PostgreSQL RLS   

  File storage            Supabase Storage, private Resumes and job-post
                          buckets                   originals

  AI provider             Google Gen AI Python SDK  Gemini integration
                          (`google-genai`)          

  OCR                     Tesseract initially;      Image text extraction
                          provider abstraction for  
                          alternatives              

  PDF parsing             PyMuPDF                   Text-based PDF
                                                    extraction

  DOCX parsing            python-docx               DOCX resume parsing

  Email                   Gmail API + Google OAuth  Draft/send and
                          2.0                       sent-message
                                                    verification

  Background work         Celery + Redis,           OCR, parsing and queued
                          introduced when           processing
                          asynchronous workload is  
                          needed                    

  Testing                 pytest, HTTPX, React      Unit, integration, UI
                          Testing Library, Vitest,  and E2E
                          Playwright                

  Observability           Structured logs + error   Debugging and
                          reporting integration     operational visibility

  Deployment              Docker;                   Reproducible
                          frontend/backend/worker   environments
                          deployed separately as    
                          processes                 
  -------------------------------------------------------------------------

**Important:** Supabase is the managed data/auth/storage platform.
FastAPI remains the trusted application backend and policy enforcement
layer. Do not put Gmail credentials or service-role keys in the browser.

## C2. Version baseline (checked 30 November 2026)

Use the following conservative stable baseline. Resolve the latest
compatible patch versions when creating the lockfiles, then commit those
lockfiles. Do not blindly upgrade major versions mid-project.

  -----------------------------------------------------------------------
  Component                           Baseline
  ----------------------------------- -----------------------------------
  Python                              3.14.10 (choose 3.14 for ecosystem
                                      compatibility; do not use Python
                                      3.16 prerelease)

  FastAPI                             0.162.x stable line

  Pydantic                            2.14.x

  Node.js                             26.x Active LTS

  React                               19.3.x

  Vite                                8.4.x

  Supabase Python client              2.34.x

  Celery                              5.7.x

  Google Gen AI Python SDK            Current stable `google-genai`
                                      release; pin exact version in
                                      lockfile

  PostgreSQL                          Supabase-managed supported version;
                                      verify project version in dashboard

  Redis                               Current supported stable release;
                                      pin image tag/digest in deployment

  Docker                              Current supported stable release
  -----------------------------------------------------------------------

Version policy: - Use `uv` for Python dependency management and lock
with `uv.lock`. - Use `pnpm` for frontend dependency management and
commit `pnpm-lock.yaml`. - Use exact production dependency resolution in
CI and deployment. - Keep a dependency inventory and update cadence. -
Before upgrading, read changelogs, run all tests and update
compatibility notes. - Do not mix incompatible Python versions or
install packages globally.

Official release references: - Python releases:
https://www.python.org/downloads/ - Python support status:
https://devguide.python.org/versions/ - FastAPI release notes:
https://fastapi.tiangolo.com/release-notes/ - React versions:
https://react.dev/versions - Node.js releases:
https://nodejs.org/en/about/previous-releases - Vite releases:
https://vite.dev/releases - Supabase Python client releases:
https://github.com/supabase/supabase-py/releases - Celery stable docs:
https://docs.celeryq.dev/en/stable/ - Google Gen AI Python SDK:
https://googleapis.github.io/python-genai/ - Gmail API send method:
https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/send

## C3. Why this stack?

### Python + FastAPI

**Pros:** strong document/OCR/AI ecosystem, typed API schemas, async
support, fast development, clean separation of
routers/services/repositories.\
**Cons:** separate frontend language; CPU-heavy OCR must not block API
event loop; dependency compatibility must be checked.

### TypeScript + React

**Pros:** mature UI ecosystem, type-safe frontend, excellent developer
tooling, shared API types can be generated.\
**Cons:** a second language/toolchain; frontend must not become the
authority for security or business rules.

### Supabase

**Pros:** managed PostgreSQL, Auth, Storage, RLS, migrations and local
development support.\
**Cons:** service configuration and RLS require care; vendor-specific
APIs create some coupling; backups/restore and storage lifecycle need
explicit planning.

### Gemini API

**Pros:** useful for unstructured job understanding, image
interpretation and email drafting.\
**Cons:** quotas, rate limits, latency, model changes, non-deterministic
outputs and hallucinations. All outputs must be schema-validated and
source-grounded.

### Gmail API

**Pros:** sends from the user's own authorized account and provides
message identifiers.\
**Cons:** OAuth verification/consent setup, scopes, quotas, revoked
tokens and ambiguous network outcomes. Sending must be treated as an
external side effect.

### Celery + Redis

**Pros:** retries, queues, worker separation and scheduled tasks.\
**Cons:** extra operational complexity, broker availability and
duplicate task delivery. Add only when the processing workflow needs it;
tasks must be idempotent.

## C4. Architectural choice

Use a **modular monolith**: - One FastAPI application with independent
domain modules. - One worker process using the same application
services. - One Supabase PostgreSQL database. - No microservices
initially. - External providers hidden behind interfaces/adapters. -
Modules communicate through application services and domain events, not
direct cross-module database manipulation.

------------------------------------------------------------------------

# PART D --- FUNCTIONAL REQUIREMENTS

## D1. Authentication and user profile

-   Sign in/out using Supabase Auth.
-   All user-owned rows contain `user_id`.
-   Store timezone, default daily limit and user preferences.
-   Backend validates the Supabase JWT on every protected endpoint.
-   Never trust a `user_id` supplied by the client; derive it from the
    verified token.

## D2. Resume management

-   Upload multiple PDF and DOCX resumes.
-   Validate MIME type, extension, file size and file signature.
-   Store originals in a private bucket.
-   Parse text and extract structured facts: candidate name, contact
    details, headline, skills, projects, education, experience and
    links.
-   Preserve the source text and parser version.
-   Allow user review/edit of extracted facts.
-   Maintain resume versions and SHA-256 file hash.
-   Do not silently overwrite a previous resume version.
-   Mark a resume active/inactive; do not physically delete a resume
    referenced by a sent application.
-   Re-parse only when the file or parser version changes.

## D3. Job-post intake

-   Accept pasted text, PNG/JPEG/WebP images and PDF initially.
-   DOCX job posts may be added later.
-   Validate file size, type and page count.
-   Save the original input and SHA-256 hash.
-   Support manual correction of extracted text.
-   Detect probable duplicate posts using normalized content hash and
    fuzzy similarity; never silently merge distinct job openings.

## D4. Job extraction schema

AI extraction should produce validated structured data similar to:

``` json
{
  "company_name": "ABC Technologies",
  "job_title": "Frontend Developer",
  "job_type": "full_time",
  "experience_min_years": 0,
  "experience_max_years": 1,
  "location": "Noida, India",
  "work_mode": "onsite",
  "mandatory_skills": ["JavaScript", "React"],
  "optional_skills": ["TypeScript"],
  "education_requirements": [],
  "salary_text": null,
  "application_method": "email",
  "recruiter_emails": [
    {
      "email": "careers@example.com",
      "source_excerpt": "Send your resume to careers@example.com",
      "source_location": "page 1",
      "confidence": 0.99
    }
  ],
  "application_instructions": [],
  "deadline": null,
  "is_explicitly_portal_only": false,
  "requires_payment": false,
  "requires_sensitive_documents": false,
  "uncertainties": []
}
```

This is an example schema, not trusted data. The AI output must be
validated, and email addresses must be tied to source evidence.

## D5. Email extraction and verification

-   Use deterministic parsing/regex first for visible text.
-   OCR text is only a candidate source; show uncertainty where
    characters may be confused.
-   Normalize common obfuscations such as `name [at] domain [dot] com`
    only into a candidate, never as verified truth.
-   Detect multiple emails and classify their context: recruiter, HR,
    careers, referral, support, no-reply, personal contact.
-   Do not choose an address solely because it looks like `hr@`.
-   Preserve exact source excerpt and source file/page/region where
    available.
-   Validate syntax and domain format. DNS/MX lookup can be a
    supplementary signal, not proof that the mailbox exists.
-   Never silently change `0` to `o`, `l` to `i`, or otherwise guess.
-   If multiple plausible recipient addresses exist, ask the user.
-   Block `noreply`/`no-reply` addresses unless user explicitly
    overrides after review.
-   If no reliable email exists, do not send. Show that a portal/manual
    route may be required.

## D6. Resume matching

Use a hybrid, explainable approach: 1. Hard eligibility checks:
mandatory education, work authorization/location if provided, experience
constraints, job application method and explicit requirements. 2.
Deterministic matching: skill overlap, role/title relevance, experience,
project keywords and education. 3. Optional semantic similarity:
embeddings for skills, project descriptions and job responsibilities. 4.
Produce a score breakdown and evidence for each matched/missing
criterion. 5. Do not let a high overall score override a hard
eligibility failure. 6. Do not treat a skill mentioned once as proven
professional experience. 7. User can override the recommended resume;
record the override reason optionally.

Example output:

``` json
{
  "resume_id": "uuid",
  "overall_score": 0.86,
  "hard_eligible": true,
  "components": {
    "mandatory_skills": 0.92,
    "optional_skills": 0.70,
    "project_relevance": 0.88,
    "experience": 0.75,
    "education": 1.0
  },
  "matched_evidence": [
    {"requirement": "React", "resume_evidence": "Music Player project"}
  ],
  "missing_requirements": ["TypeScript"],
  "warnings": []
}
```

Scores are recommendations, not guarantees. Calibrate thresholds using a
labelled test set. Do not advertise a score as an objective probability
of getting hired.

## D7. Email generation

-   Generate a concise, professional, role-specific email.
-   Use only facts present in the user's reviewed profile/resume.
-   Do not invent years of experience, qualifications, company
    familiarity or achievements.
-   Avoid generic exaggerated language.
-   Subject should identify role and application intent.
-   Support plain-text first; HTML formatting can be added safely later.
-   User can edit subject/body.
-   Store prompt/model/template version and generated draft version.
-   Regenerate only on explicit user action or when relevant source data
    changes.
-   A changed recipient, body or attachment invalidates previous
    approval.

## D8. Gmail integration

-   Use Google OAuth 2.0 Authorization Code flow with state validation
    and PKCE where supported by the chosen client flow.
-   Request the least-privilege Gmail scope. `gmail.send` is sufficient
    for sending; use `gmail.compose` only if the product genuinely
    creates/manages Gmail drafts.
-   Store refresh tokens encrypted on the backend. Never return refresh
    tokens to the frontend.
-   Support connect, reconnect, revoke/disconnect and token refresh.
-   Send MIME email with the exact approved attachment.
-   Record the returned Gmail message ID and thread ID if available.
-   Use Gmail API to reconcile ambiguous send outcomes by
    searching/inspecting the user's Sent messages with a safe
    correlation strategy.
-   Do not claim that an API success guarantees delivery to the
    recipient's inbox. Distinguish `accepted_by_gmail` from
    delivery/read status.
-   Avoid broad Gmail read scopes unless response tracking is explicitly
    implemented and the user consents.

## D9. Daily limit and duplicate prevention

-   Default: maximum 5 successfully sent applications per user per
    Asia/Kolkata calendar day.
-   Count only a confirmed successful Gmail API send.
-   Reserve a slot atomically before an external send attempt.
-   A reservation has an expiry and state; expired reservations must be
    reconciled before release if the send outcome is ambiguous.
-   Use a database transaction/row lock or atomic RPC to prevent race
    conditions.
-   Duplicate key should include normalized recipient + job
    identity/company + role, with configurable policy. Do not block a
    distinct role at the same company.
-   Also compare job content hash and existing applications.
-   Do not rely on frontend counters.
-   Do not reset count based on browser time.
-   If send status is unknown, keep the reservation until reconciled; do
    not retry blindly.

## D10. Application history

Store: - source job post and extracted structured job data; - recipient
and source evidence; - selected resume ID, version and file hash; -
draft subject/body and draft version; - approval timestamp and approved
content hash; - send attempt timestamps and statuses; - Gmail message
ID; - daily quota reservation; - error category and safe diagnostic
details; - user actions and audit events.

## D11. Response tracking (later phase)

-   Optional Gmail read access with explicit consent and separate scope
    review.
-   Match replies using Gmail thread/message identifiers where possible.
-   Do not classify an email as a recruiter response based on subject
    alone.
-   Allow manual linking/unlinking of a reply.
-   Follow-up reminders may be created, but automatic follow-up sending
    must remain separately opt-in and approval-controlled.

------------------------------------------------------------------------

# PART E --- NON-FUNCTIONAL REQUIREMENTS

## E1. Reliability

-   Every long-running operation has a persistent status.
-   Every external side effect has an attempt record.
-   Background tasks are idempotent.
-   Use bounded retries with exponential backoff and jitter for safe
    transient failures.
-   Do not retry non-idempotent Gmail send calls without reconciliation.
-   Use timeouts for every external API call.
-   Provide user-visible actionable error states.
-   Maintain a recovery/reconciliation path for interrupted jobs.

## E2. Security and privacy

-   HTTPS in all deployed environments.
-   Supabase RLS on every user-owned table.
-   Private Storage buckets; short-lived signed URLs.
-   Secrets only in backend secret manager/environment variables.
-   Encrypt Gmail refresh tokens at rest using a maintained encryption
    library or managed secret store; support key rotation.
-   Never log access tokens, refresh tokens, full resume text, full
    email body or unnecessary personal data.
-   Validate upload MIME type and file signature; protect against
    oversized files, decompression bombs and malformed PDFs.
-   Scan uploaded files where feasible before processing.
-   Sanitize filenames and never use user-supplied filenames as
    filesystem paths.
-   Use parameterized database operations.
-   Apply request size limits, rate limiting and authentication to all
    sensitive endpoints.
-   Keep dependencies patched and run dependency/security scans.
-   Treat OCR/AI output as untrusted.
-   Prompt injection must not be able to alter application policy,
    recipient, send permission or tool access.
-   The AI provider must not receive Gmail tokens or direct send
    capability.

## E3. Maintainability

-   Each module owns its schemas, services, repository interfaces and
    tests.
-   Avoid cross-module table writes. Use module service interfaces.
-   Use dependency injection for providers and repositories.
-   Use typed models and explicit return types.
-   Keep functions small and single-purpose.
-   Add docstrings for public service methods and comments only where
    reasoning is non-obvious.
-   Prefer configuration over hard-coded business rules.
-   Use migrations for every schema change.
-   Maintain architecture decision records (ADRs) for significant
    decisions.

## E4. Accessibility and usability

-   Keyboard-accessible forms and dialogs.
-   Clear upload progress and validation errors.
-   Never hide important warnings behind colour alone.
-   Show exact attachment filename and file version before approval.
-   Make recipient and subject visually prominent.
-   Confirmation must describe the exact action being approved.

------------------------------------------------------------------------

# PART F --- SYSTEM ARCHITECTURE AND DATA FLOW

## F1. High-level architecture

``` text
                 +---------------------------+
                 | React + TypeScript UI     |
                 | Upload / Review / History |
                 +-------------+-------------+
                               |
                         HTTPS + JWT
                               |
                 +-------------v-------------+
                 | FastAPI Modular Monolith  |
                 |                           |
                 | Auth / API / Policy       |
                 | Job / Resume / Email      |
                 | Application / Quota       |
                 +--+----------+----------+--+
                    |          |          |
             +------v--+  +----v-----+  +--v-----------+
             |Supabase|  |Gemini    |  |Gmail API     |
             |DB/Auth |  |Adapter   |  |OAuth + Send  |
             |Storage |  |          |  |              |
             +--------+  +----------+  +--------------+
                    |
             +------v------------------+
             | Redis + Celery Worker   |
             | OCR / Parse / AI jobs   |
             +-------------------------+
```

## F2. Processing pipeline

``` text
User Input
   |
   v
Validate file/text
   |
   v
Store original input + hash
   |
   v
Extract text (direct text / PDF parser / OCR)
   |
   v
Parse job structure with AI
   |
   v
Validate schema + source evidence
   |
   v
Validate recipient and application method
   |
   v
Check duplicates and eligibility
   |
   v
Parse/lookup reviewed resumes
   |
   v
Rank resumes + explain match
   |
   v
Generate factual email draft
   |
   v
User reviews recipient + body + exact attachment
   |
   v
Approval creates immutable approved snapshot
   |
   v
Atomic pre-send policy + quota reservation
   |
   v
Gmail send attempt
   |
   +---- confirmed success ---> SENT + message ID
   |
   +---- definite failure ----> FAILED + release reservation
   |
   +---- ambiguous result ----> UNKNOWN + reconcile, no blind retry
```

## F3. Application state machine

Allowed states:

-   `RECEIVED`
-   `EXTRACTING`
-   `EXTRACTED`
-   `NEEDS_REVIEW`
-   `VALIDATING`
-   `MATCHING`
-   `DRAFT_READY`
-   `AWAITING_APPROVAL`
-   `APPROVED`
-   `RESERVED`
-   `SENDING`
-   `SENT`
-   `FAILED`
-   `UNKNOWN`
-   `CANCELLED`
-   `BLOCKED`

Rules: - State transitions must be explicit and validated by a central
transition service. - Do not allow arbitrary state updates from the
frontend. - Every transition creates an audit event. - `SENT` is
terminal for the original send attempt. Later reply tracking is a
separate status/domain. - `UNKNOWN` cannot transition to `SENDING` until
reconciliation resolves it. - Any material edit to recipient, email
body, subject or attachment invalidates approval and returns to
`AWAITING_APPROVAL`.

------------------------------------------------------------------------

# PART G --- DATABASE DESIGN

Use Supabase PostgreSQL. Use UUID primary keys, `timestamptz`
timestamps, foreign keys, check constraints, indexes and RLS.

The exact SQL must be written as ordered migrations. Avoid creating all
tables in one unreviewable migration.

## G1. Core tables

### `profiles`

-   `id uuid primary key references auth.users(id)`
-   `display_name`
-   `timezone` default `Asia/Kolkata`
-   `daily_application_limit` default `5`
-   `created_at`, `updated_at`

### `resumes`

-   `id uuid primary key`
-   `user_id uuid not null`
-   `storage_path`
-   `original_filename`
-   `mime_type`
-   `file_size_bytes`
-   `sha256`
-   `version_number`
-   `parsed_text` (protect access; avoid unnecessary duplication)
-   `parsed_profile jsonb`
-   `parser_version`
-   `status` (`UPLOADED`, `PARSING`, `READY`, `FAILED`, `ARCHIVED`)
-   `is_active`
-   `created_at`, `updated_at`

### `resume_facts`

-   `id`
-   `resume_id`
-   `user_id`
-   `fact_type` (skill, project, education, experience, certification,
    link)
-   `fact_value`
-   `source_excerpt`
-   `confidence`
-   `user_verified`
-   `created_at`

### `job_posts`

-   `id`
-   `user_id`
-   `input_type` (`TEXT`, `IMAGE`, `PDF`)
-   `storage_path` nullable for pasted text
-   `original_text`
-   `extracted_text`
-   `content_sha256`
-   `extraction_status`
-   `parser_version`
-   `created_at`, `updated_at`

### `jobs`

-   `id`
-   `user_id`
-   `job_post_id`
-   `company_name`
-   `job_title`
-   `description`
-   `location`
-   `work_mode`
-   `employment_type`
-   `experience_min_years`
-   `experience_max_years`
-   `mandatory_skills jsonb`
-   `optional_skills jsonb`
-   `education_requirements jsonb`
-   `application_method`
-   `deadline`
-   `risk_flags jsonb`
-   `extraction_confidence`
-   `created_at`, `updated_at`

### `recruiter_contacts`

-   `id`
-   `user_id`
-   `job_id`
-   `email`
-   `contact_type`
-   `source_excerpt`
-   `source_location`
-   `syntax_valid`
-   `domain_check_status`
-   `user_verified`
-   `created_at`

### `resume_match_results`

-   `id`
-   `user_id`
-   `job_id`
-   `resume_id`
-   `resume_version`
-   `overall_score`
-   `hard_eligible`
-   `score_breakdown jsonb`
-   `matched_evidence jsonb`
-   `missing_requirements jsonb`
-   `warnings jsonb`
-   `matcher_version`
-   `created_at`

### `applications`

-   `id`
-   `user_id`
-   `job_id`
-   `selected_resume_id`
-   `selected_resume_version`
-   `selected_resume_sha256`
-   `recipient_email`
-   `status`
-   `approval_required`
-   `approved_at`
-   `approved_content_hash`
-   `sent_at`
-   `gmail_message_id`
-   `gmail_thread_id`
-   `created_at`, `updated_at`

### `email_drafts`

-   `id`
-   `user_id`
-   `application_id`
-   `to_email`
-   `subject`
-   `body_text`
-   `body_html` nullable
-   `draft_version`
-   `model_provider`
-   `model_name`
-   `prompt_version`
-   `content_hash`
-   `created_at`, `updated_at`

### `send_attempts`

-   `id`
-   `user_id`
-   `application_id`
-   `attempt_number`
-   `idempotency_key`
-   `status` (`RESERVED`, `SENDING`, `SENT`, `FAILED`, `UNKNOWN`)
-   `started_at`
-   `finished_at`
-   `gmail_message_id`
-   `error_code`
-   `safe_error_message`
-   `created_at`

### `daily_quota_reservations`

-   `id`
-   `user_id`
-   `local_date`
-   `timezone`
-   `application_id`
-   `status` (`RESERVED`, `CONSUMED`, `RELEASED`, `UNKNOWN`)
-   `expires_at`
-   `created_at`, `updated_at`

### `audit_events`

-   `id`
-   `user_id`
-   `entity_type`
-   `entity_id`
-   `event_type`
-   `metadata jsonb` (no secrets or unnecessary personal data)
-   `created_at`

### `provider_credentials`

-   `id`
-   `user_id`
-   `provider`
-   `encrypted_refresh_token`
-   `scopes`
-   `token_status`
-   `connected_at`
-   `updated_at`

Do not store plaintext OAuth refresh tokens. If the chosen Google OAuth
library requires access tokens in memory, keep their lifetime short and
do not persist unless necessary.

## G2. Database constraints and indexes

-   Foreign keys must include ownership-safe design.
-   Add indexes on `user_id`, foreign keys, status and created
    timestamps used by common queries.
-   Unique constraints for `(user_id, resume_id, version_number)`.
-   Unique constraint for send-attempt idempotency key.
-   Unique or carefully scoped constraint for quota reservation per
    application.
-   Enforce allowed statuses with check constraints or enums.
-   Use a safe unique strategy for active application duplicates. Do not
    use company name alone as the key.
-   Use database functions/RPC only where atomic operations are needed,
    such as quota reservation and state transitions.
-   Ensure every RPC checks the authenticated user/ownership context or
    is callable only by the trusted backend with narrowly scoped
    credentials.
-   RLS must be enabled on all user data tables.
-   Storage policies must restrict each user to their own path prefix.
-   Test RLS with two different test users; a single-user happy-path
    test is insufficient.

## G3. Storage buckets

Create private buckets: - `resumes` - `job-posts`

Use paths such as: `{user_id}/{resource_id}/{version}/{safe_filename}`

Do not make buckets public. Generate short-lived signed URLs only when
needed. Backend should verify ownership before creating a signed URL or
downloading a file.

------------------------------------------------------------------------

# PART H --- COMPLETE REPOSITORY STRUCTURE

Use a monorepo with clear boundaries.

``` text
jobapply-ai/
├── README.md
├── CONTRIBUTING.md
├── SECURITY.md
├── CHANGELOG.md
├── .gitignore
├── .editorconfig
├── .pre-commit-config.yaml
├── .env.example
├── docker-compose.yml
├── Makefile
│
├── docs/
│   ├── product/
│   │   ├── requirements.md
│   │   ├── user-flows.md
│   │   └── acceptance-criteria.md
│   ├── architecture/
│   │   ├── overview.md
│   │   ├── module-boundaries.md
│   │   ├── data-flow.md
│   │   ├── state-machine.md
│   │   └── adr/
│   │       ├── 0001-modular-monolith.md
│   │       ├── 0002-supabase.md
│   │       └── 0003-gmail-send-safety.md
│   ├── api/
│   │   └── openapi-notes.md
│   ├── security/
│   │   ├── threat-model.md
│   │   └── privacy.md
│   ├── testing/
│   │   └── test-strategy.md
│   └── runbooks/
│       ├── gmail-reconnect.md
│       ├── unknown-send-reconciliation.md
│       └── backup-restore.md
│
├── frontend/
│   ├── package.json
│   ├── pnpm-lock.yaml
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── eslint.config.js
│   ├── index.html
│   ├── public/
│   └── src/
│       ├── app/
│       │   ├── App.tsx
│       │   ├── router.tsx
│       │   ├── providers/
│       │   └── layouts/
│       ├── components/
│       │   ├── ui/
│       │   ├── forms/
│       │   ├── feedback/
│       │   └── common/
│       ├── features/
│       │   ├── auth/
│       │   │   ├── api/
│       │   │   ├── components/
│       │   │   ├── hooks/
│       │   │   ├── schemas/
│       │   │   └── pages/
│       │   ├── dashboard/
│       │   ├── resumes/
│       │   ├── job-intake/
│       │   ├── job-analysis/
│       │   ├── resume-matching/
│       │   ├── email-review/
│       │   ├── gmail-connection/
│       │   ├── applications/
│       │   ├── settings/
│       │   └── audit/
│       ├── lib/
│       │   ├── api-client.ts
│       │   ├── auth-client.ts
│       │   ├── env.ts
│       │   └── query-client.ts
│       ├── hooks/
│       ├── styles/
│       ├── types/
│       └── test/
│           ├── setup.ts
│           └── fixtures/
│
├── backend/
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── app/
│   │   ├── main.py
│   │   ├── lifespan.py
│   │   ├── api/
│   │   │   ├── router.py
│   │   │   ├── dependencies/
│   │   │   └── v1/
│   │   │       ├── auth.py
│   │   │       ├── resumes.py
│   │   │       ├── jobs.py
│   │   │       ├── applications.py
│   │   │       ├── email_drafts.py
│   │   │       ├── gmail.py
│   │   │       ├── quota.py
│   │   │       └── health.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   ├── logging.py
│   │   │   ├── exceptions.py
│   │   │   └── rate_limit.py
│   │   ├── shared/
│   │   │   ├── contracts/
│   │   │   ├── enums/
│   │   │   ├── events/
│   │   │   ├── protocols/
│   │   │   └── utils/
│   │   ├── modules/
│   │   │   ├── identity/
│   │   │   │   ├── domain/
│   │   │   │   ├── application/
│   │   │   │   ├── infrastructure/
│   │   │   │   └── tests/
│   │   │   ├── resume/
│   │   │   │   ├── domain/
│   │   │   │   ├── application/
│   │   │   │   ├── infrastructure/
│   │   │   │   ├── schemas/
│   │   │   │   └── tests/
│   │   │   ├── job_intake/
│   │   │   ├── extraction/
│   │   │   ├── job_analysis/
│   │   │   ├── matching/
│   │   │   ├── email_drafting/
│   │   │   ├── gmail_integration/
│   │   │   ├── application_workflow/
│   │   │   ├── quota/
│   │   │   ├── audit/
│   │   │   └── response_tracking/
│   │   ├── providers/
│   │   │   ├── ai/
│   │   │   │   ├── base.py
│   │   │   │   ├── gemini.py
│   │   │   │   └── fake.py
│   │   │   ├── storage/
│   │   │   │   ├── base.py
│   │   │   │   └── supabase_storage.py
│   │   │   └── email/
│   │   │       ├── base.py
│   │   │       └── gmail.py
│   │   ├── workers/
│   │   │   ├── celery_app.py
│   │   │   └── tasks/
│   │   └── migrations/
│   └── tests/
│       ├── unit/
│       ├── integration/
│       ├── contract/
│       ├── security/
│       ├── fixtures/
│       └── conftest.py
│
├── supabase/
│   ├── config.toml
│   ├── migrations/
│   ├── seed.sql
│   └── tests/
│       └── database/
│
├── scripts/
│   ├── dev-setup.sh
│   ├── check-env.py
│   ├── create-test-user.py
│   └── verify-migrations.sh
│
└── .github/
    └── workflows/
        ├── frontend-ci.yml
        ├── backend-ci.yml
        └── security-checks.yml
```

Folder rules: - A module's domain rules belong inside that module. -
`domain/` must not import FastAPI, Supabase SDK, Gemini SDK or Gmail
SDK. - `application/` contains use cases and orchestration. -
`infrastructure/` contains database repositories and external
adapters. - `schemas/` contains validated input/output contracts. -
`tests/` sit close to a module for focused tests; cross-module tests
live in `backend/tests`. - Do not create empty folders without a current
use. - If a module is small, keep fewer files; do not create abstraction
layers with no real benefit. - Avoid circular dependencies. Cross-module
communication must use public application interfaces or shared
contracts.

------------------------------------------------------------------------

# PART I --- API CONTRACTS

Use versioned REST endpoints under `/api/v1`. Return consistent error
shapes and request IDs.

Example endpoint inventory:

  ---------------------------------------------------------------------------------------
  Method                  Endpoint                                Purpose
  ----------------------- --------------------------------------- -----------------------
  GET                     `/api/v1/health`                        Health check

  GET                     `/api/v1/me`                            Current user profile

  GET/POST                `/api/v1/resumes`                       List/upload resumes

  GET                     `/api/v1/resumes/{id}`                  Resume details

  POST                    `/api/v1/resumes/{id}/reparse`          Re-parse resume

  PATCH                   `/api/v1/resumes/{id}`                  Update verified profile
                                                                  facts

  DELETE                  `/api/v1/resumes/{id}`                  Archive/delete safely

  POST                    `/api/v1/jobs/intake`                   Submit text/image/PDF
                                                                  job post

  GET                     `/api/v1/jobs/{id}`                     Get job and processing
                                                                  status

  POST                    `/api/v1/jobs/{id}/reprocess`           Retry safe extraction

  PATCH                   `/api/v1/jobs/{id}`                     Correct extracted
                                                                  fields

  POST                    `/api/v1/jobs/{id}/match`               Run resume matching

  GET                     `/api/v1/jobs/{id}/matches`             List match results

  POST                    `/api/v1/applications`                  Create application
                                                                  draft

  GET                     `/api/v1/applications`                  List applications

  GET                     `/api/v1/applications/{id}`             Application details

  PATCH                   `/api/v1/applications/{id}/draft`       Edit draft; invalidate
                                                                  approval

  POST                    `/api/v1/applications/{id}/approve`     Approve exact snapshot

  POST                    `/api/v1/applications/{id}/send`        Execute guarded send

  POST                    `/api/v1/applications/{id}/cancel`      Cancel before send

  POST                    `/api/v1/applications/{id}/reconcile`   Resolve unknown send

  GET                     `/api/v1/quota/today`                   Current daily quota

  GET                     `/api/v1/gmail/connect`                 Start OAuth

  GET                     `/api/v1/gmail/callback`                OAuth callback

  POST                    `/api/v1/gmail/disconnect`              Revoke/disconnect

  GET                     `/api/v1/audit`                         Audit history
  ---------------------------------------------------------------------------------------

API rules: - All endpoints except health and OAuth callback must require
authentication as appropriate. - Validate ownership for every resource
ID. - Use pagination for lists. - Use request/response Pydantic models;
do not return raw database records. - Use `201` for resource creation,
`202` for queued processing, `409` for state conflicts, `422` for
invalid input, `429` for rate/quota limits. - Include a stable
machine-readable error code and request ID. - Never include stack
traces, tokens or internal secrets in API responses. - Add OpenAPI
descriptions and examples.

------------------------------------------------------------------------

# PART J --- MODULE-WISE DEVELOPMENT PLAN AND TEST GATES

**Strict rule:** Complete and test a module before moving to the next. A
module is not complete merely because the UI looks correct.

## Module 0 --- Repository foundation and developer experience

Build: - Monorepo structure. - Python `uv` environment and frontend
`pnpm` setup. - Formatting/lint/type-check configuration. - Environment
configuration and `.env.example`. - Docker Compose for local
dependencies only when required. - CI workflows. - README with setup
instructions.

Tests/checks: - Fresh clone setup succeeds. - Backend starts with test
configuration. - Frontend starts and production build succeeds. - Lint,
format and type checks pass. - No secrets are committed. - CI runs on a
clean environment.

Exit gate: another developer can clone the repo and run the documented
commands.

## Module 1 --- Supabase foundation, schema and RLS

Build: - Supabase local/dev configuration. - Ordered SQL migrations. -
Profiles, resumes, job posts, jobs and audit foundation tables. - RLS
policies and private storage buckets. - Seed data for local testing. -
Database constraints and indexes.

Tests: - Apply migrations from an empty database. - Apply migrations
again safely where applicable. - User A cannot read/update/delete User
B's rows. - Storage path ownership is enforced. - Foreign-key and unique
constraints work. - Invalid states are rejected. - Quota RPC concurrency
test is added when quota module is implemented.

Exit gate: schema and RLS tests pass with at least two independent test
users.

## Module 2 --- Authentication and user profile

Build: - Supabase Auth frontend integration. - Backend JWT
verification. - User profile retrieval/update. - Protected routes. -
Ownership dependency for API requests.

Tests: - Sign in/out. - Missing, expired, malformed and invalid JWT. -
User A cannot request User B resources. - Client-supplied `user_id`
cannot override authenticated identity. - CORS and cookie/token handling
reviewed.

Exit gate: all protected API routes enforce verified identity.

## Module 3 --- Resume upload, storage and parsing

Build: - Multi-resume upload. - Private storage. - File
signature/MIME/size validation. - PDF and DOCX parsers. - Structured
fact extraction. - Resume versions and hashes. - Parsing status and
manual fact correction.

Tests: - Valid PDF/DOCX. - Corrupted, encrypted, empty and oversized
files. - Wrong extension with mismatched file signature. - Unicode and
multi-page resumes. - Duplicate file hash. - Parser failure and retry. -
Storage upload succeeds but DB insert fails. - Resume archived while
referenced by an application. - No cross-user storage access.

Exit gate: user can upload, inspect, correct and version resumes safely.

## Module 4 --- Job-post intake and text extraction

Build: - Paste-text input. - Image/PDF upload. - Original file storage
and content hash. - PDF text extraction. - OCR adapter for
images/scanned PDFs. - Extraction status and manual text correction. -
File/page limits and processing timeout.

Tests: - Plain text, clean image, low-quality image, rotated image,
scanned PDF, text PDF. - Empty file, corrupted file, unsupported format,
huge file and too many pages. - OCR confusion between `0/O`, `1/l/I`,
punctuation and email characters. - Duplicate and near-duplicate
posts. - Malicious embedded content and oversized/decompression cases. -
Partial OCR failure.

Exit gate: original source is preserved and extracted text is
inspectable with provenance.

## Module 5 --- Job understanding and recruiter extraction

Build: - Gemini provider interface and Gemini adapter. - Prompt
templates with versioning. - Strict Pydantic schema validation. -
Structured job extraction. - Email candidate extraction with source
evidence. - Application method and risk flag extraction. -
Retry/fallback policy for malformed model output. - Manual correction
UI.

Tests: - Normal job post. - Multiple recruiter emails. - Careers, HR,
support and no-reply addresses. - Obfuscated address. - No email. -
Multiple job roles. - Portal-only instruction. - No-email instruction. -
Payment request or sensitive-document request. - Prompt injection in
text/image/PDF. - Hallucinated fields and invalid JSON. - Gemini
timeout, 429, 5xx and quota exhaustion. - Source excerpt must support
each extracted email.

Exit gate: no email candidate can be treated as verified without source
evidence and required user confirmation.

## Module 6 --- Resume matching engine

Build: - Deterministic hard eligibility rules. - Skill normalization and
synonym map. - Explainable weighted score. - Project and experience
evidence. - Optional semantic embeddings behind an interface. - Match
result persistence and matcher version. - Manual resume override.

Tests: - Strong match. - Weak match. - Missing mandatory skill. -
Experience mismatch. - Education mismatch. - Similar scores. - Skill
appears only in project text. - Skill listed but unsupported by
evidence. - Empty or malformed resume profile. - Semantic provider
unavailable. - Score reproducibility and threshold boundary tests.

Exit gate: every score includes a breakdown, evidence and warnings. Hard
eligibility failures cannot be hidden by high scores.

## Module 7 --- Email drafting

Build: - Prompt/template service. - Resume-grounded email generation. -
Subject and body schema. - Plain-text draft. - Draft versions and
content hash. - Edit/regenerate controls. - Unsupported-claim
detection/validation.

Tests: - Correct role and company. - No invented skills or experience. -
Missing company/contact name. - Job post with contradictory details. -
Empty resume evidence. - Email length and formatting. - Prompt
injection. - Model timeout/rate limit/invalid response. - Edit draft
invalidates prior approval. - Draft is reproducible from stored
source/version metadata as far as provider determinism permits.

Exit gate: draft content is factual, editable and linked to source facts
and selected resume version.

## Module 8 --- Gmail OAuth and connection management

Build: - Google Cloud OAuth configuration guide. - OAuth state
validation and secure callback. - Least-privilege scopes. - Encrypted
refresh-token storage. - Token refresh, disconnect and revocation
handling. - Gmail connection status.

Tests: - Successful connection. - Invalid/missing OAuth state. - User
denies permission. - Expired access token. - Invalid/revoked refresh
token. - Reconnect flow. - Scope mismatch. - Tokens never appear in
frontend responses or logs. - User cannot access another user's
credential record.

Exit gate: Gmail is connected securely and connection failures are
clearly handled.

## Module 9 --- Approval, quota, duplicate protection and send engine

Build: - Review screen for recipient, subject, body and exact
attachment. - Immutable approval snapshot. - Approval invalidation on
any material change. - Daily quota reservation and consumption. -
Duplicate detection. - State machine. - Gmail MIME message and
attachment. - Send attempt records. - Unknown-outcome reconciliation. -
Default manual approval; controlled auto-send remains disabled unless
explicitly configured.

Tests: - User approves exact content and attachment. -
Recipient/body/attachment changes invalidate approval. - Double-click
send. - Concurrent send requests. - Two simultaneous jobs when only one
quota slot remains. - Daily limit reached. - Asia/Kolkata midnight
boundary. - Gmail success. - Definite Gmail rejection. - Timeout before
request reaches Gmail. - Timeout after Gmail accepted message. - Network
disconnect after send. - Token revoked immediately before send. -
Missing/incorrect/oversized attachment. - Duplicate role/job. - Same
company, distinct role. - Portal-only/no-email instruction. - Unknown
status is not blindly retried. - Failed send releases slot only when
failure is definite. - Successful send consumes one slot exactly once.

Exit gate: no path can bypass backend approval/policy/quota checks;
ambiguous send is reconciled, not blindly repeated.

## Module 10 --- Application history, audit and dashboard

Build: - Dashboard counters. - Application list/detail. -
Search/filter/pagination. - Status timeline. - Audit event display. -
Daily usage display. - Safe error details and retry/reconcile actions.

Tests: - Counts reflect database state. - Failed/unknown/sent states
display correctly. - User isolation. - Pagination and filters. - Audit
events cannot be modified by normal user endpoints. - No sensitive
tokens or unnecessary personal data displayed.

Exit gate: user can understand what happened to every job application.

## Module 11 --- Controlled auto-send mode (optional)

Build only after Module 9 has passed production-like tests: - Explicit
opt-in settings. - Strict allow-list and eligibility policy. -
Confidence thresholds used only as one signal. - Per-application policy
decision record. - Immediate disable switch. - Notifications and audit
trail. - Any ambiguity routes to manual approval.

Tests: - Every auto-send condition. - Each blocked condition. - Policy
changed after draft. - User disables auto-send while job is queued. -
Daily limit race. - Provider outage. - Audit and emergency stop.

Exit gate: default remains manual approval; auto-send cannot override
any safety rule.

## Module 12 --- Response tracking and reminders (optional)

Build: - Separate Gmail read scope only after explicit consent. -
Thread/message matching. - Manual reply linking. - Reminder
generation. - Follow-up drafts with manual approval.

Tests: - Unrelated email with similar subject. - Multiple threads with
same company. - Forwarded recruiter reply. - Missing thread ID. -
Revoked read permission. - Duplicate reply event. - Reminder timezone
boundary. - No automatic follow-up send without explicit opt-in.

Exit gate: replies are not falsely attributed to an application.

## Module 13 --- Deployment, backup, monitoring and release

Build: - Production Docker images. - Environment separation. - HTTPS and
secure headers. - Database backup/restore runbook. - Storage retention
policy. - Error monitoring and structured logs. - Health/readiness
checks. - Dependency scanning and CI release pipeline. - Gmail OAuth
production consent configuration. - Operational alerting for `UNKNOWN`
send outcomes and queue failures.

Tests: - Production build. - Fresh deployment. - Migration upgrade. -
Restore from backup in a test environment. - Worker restart and task
recovery. - Secret scanning. - Dependency vulnerability scan. -
End-to-end application in Gmail test account. - Rate-limit and quota
behaviour.

Exit gate: deployment and recovery are documented and verified, not
merely configured.

------------------------------------------------------------------------

# PART K --- EDGE CASE CATALOG

The following cases must be considered across modules.

## K1. Input and OCR

-   Image is blurry, rotated, cropped, low contrast or handwritten.
-   Job text spans multiple images/pages.
-   PDF contains selectable text and scanned pages.
-   PDF is encrypted, malformed, oversized or contains embedded files.
-   OCR confuses `0/O`, `1/l/I`, `rn/m`, dots and underscores.
-   Email is split across lines.
-   Email is obfuscated (`name [at] domain [dot] com`).
-   Post contains multiple jobs or multiple recruiters.
-   Forwarded WhatsApp/Telegram content contains unrelated signatures
    and phone numbers.
-   Original source must remain available for review.

## K2. Job and recruiter

-   No email address.
-   Multiple addresses with unclear roles.
-   Personal email instead of company domain.
-   `noreply` address.
-   Invalid domain or no MX record.
-   Address exists syntactically but mailbox may not exist.
-   Portal-only application.
-   Explicit no-attachment instruction.
-   Expired deadline.
-   Duplicate post for same job.
-   Same company has different roles.
-   Internship, contract, walk-in or unpaid role.
-   Job asks for payment, bank details, OTP, passwords or sensitive
    documents.
-   Company or job information is suspicious or contradictory.

## K3. Resume

-   Multiple equally good resumes.
-   No eligible resume.
-   Mandatory skill missing.
-   Required experience exceeds user's profile.
-   Education requirement mismatch.
-   Resume is outdated.
-   Resume parsing produces wrong email/name.
-   Skill is listed but unsupported by project/experience evidence.
-   Resume is updated after draft creation.
-   Resume is deleted/archived while application is pending.
-   Selected file differs from the approved file hash.

## K4. AI/provider

-   Rate limit, quota exhaustion, timeout, network error or 5xx.
-   Invalid JSON or schema mismatch.
-   Model changes output format.
-   Hallucinated company, recruiter or skill.
-   Prompt injection in uploaded content.
-   Model produces overly long, generic or misleading email.
-   Provider unavailable: preserve job and allow manual review.
-   Never send based solely on AI confidence.

## K5. Gmail

-   User denies OAuth permission.
-   OAuth state mismatch/CSRF attempt.
-   Token expired or revoked.
-   Scope missing.
-   Gmail quota exceeded.
-   Attachment too large.
-   Gmail accepts send but response is lost.
-   Network disconnect before/after send.
-   Duplicate click or concurrent send.
-   User disconnects Gmail during queue processing.
-   Sent email exists but local database update failed.
-   API reports accepted but recipient delivery is not confirmed.
-   Do not blindly retry ambiguous sends.

## K6. Database and background jobs

-   Database unavailable.
-   Storage upload succeeds but DB transaction fails.
-   Worker crashes after processing but before acknowledging task.
-   Same task delivered twice.
-   Quota reservation race.
-   Midnight timezone boundary.
-   User has two browser tabs open.
-   User deletes a record referenced by an application.
-   Migration partially applied.
-   RLS policy accidentally permits cross-user access.
-   Redis unavailable or queue backlog grows.

## K7. Frontend and user experience

-   User refreshes during processing.
-   User clicks send twice.
-   User edits after approval.
-   Upload progress interrupted.
-   Signed URL expires.
-   Browser loses connection.
-   User sees stale quota count.
-   User opens two sessions.
-   Error message must explain next safe action.

------------------------------------------------------------------------

# PART L --- RELIABILITY DESIGN DETAILS

## L1. Gmail send is not a normal retryable task

Gmail sending is an external side effect. A database transaction cannot
atomically include Gmail API delivery.

Implement a safe send workflow: 1. Create a send attempt and reserve
quota transactionally. 2. Persist `SENDING` before calling Gmail. 3.
Call Gmail API once for that attempt. 4. If Gmail returns a successful
response, persist `SENT` and message ID. 5. If Gmail returns a definite
rejection, persist `FAILED` and release quota. 6. If timeout/network
failure leaves the outcome unclear, persist `UNKNOWN`. 7. Reconcile
`UNKNOWN` against Gmail Sent messages using a correlation strategy and
time window. 8. If found, mark sent. If not found, require safe retry
decision; do not assume absence from one failed search proves no send
occurred.

Use an application-specific correlation identifier in internal metadata
where possible, but do not add misleading or unusual headers that
compromise the user's email. Store a content hash and timestamp for
reconciliation.

## L2. Quota reservation

Implement a database transaction/RPC that: - calculates the user's local
date using configured timezone; - locks or atomically updates the quota
row; - counts consumed and active reservations; - rejects when the limit
is reached; - creates one reservation for the application; - prevents a
second reservation for the same application; - consumes reservation on
confirmed send; - releases reservation only on definite
failure/cancellation; - keeps ambiguous reservations until reconciled.

Daily limit is based on successful applications, but concurrent pending
reservations must prevent oversubscription.

## L3. Idempotency

-   Every client send request includes a unique idempotency key.
-   Backend stores the key with the application/send attempt.
-   Repeated request with same key returns the existing attempt state.
-   Database unique constraint is authoritative.
-   Do not confuse API request idempotency with Gmail's own send
    idempotency; Gmail may accept two distinct send calls.

## L4. Provider abstractions

Define interfaces such as: - `AIProvider.extract_job(...)` -
`AIProvider.generate_email(...)` - `StorageProvider.upload(...)` -
`EmailProvider.send(...)` - `ResumeParser.parse(...)` -
`OCRProvider.extract_text(...)`

The domain/application layer depends on interfaces, not vendor SDKs.
Gemini and Gmail are adapters. Add fake adapters for tests. Do not
create abstractions for trivial internal functions without a real
substitution/testing benefit.

------------------------------------------------------------------------

# PART M --- TESTING STRATEGY

## M1. Required test levels

1.  **Unit tests:** business rules, parsing, scoring, validation, state
    transitions and quota calculations.
2.  **Integration tests:** Supabase/PostgreSQL, storage adapter, Gmail
    adapter, Gemini adapter and worker integration.
3.  **Contract tests:** Pydantic API contracts, provider adapter
    responses and OpenAPI compatibility.
4.  **Security tests:** RLS, ownership, OAuth state, secret leakage,
    upload validation and prompt injection.
5.  **End-to-end tests:** upload job → extract → match → draft → approve
    → send using a Gmail test account.
6.  **Regression tests:** all previous module tests run after every
    module.
7.  **Failure-injection tests:** timeouts, provider failures, worker
    restarts and ambiguous Gmail outcomes.

## M2. Test data

-   Use synthetic resumes and synthetic job posts.
-   Never commit real personal resumes, Gmail tokens or private
    recruiter data.
-   Keep fixtures for clear/poor OCR, multiple emails, obfuscated
    emails, portal-only posts, prompt injection and malformed PDFs.
-   Use a dedicated test Gmail account; never test automated sending
    against real recruiters.
-   Use fake provider adapters for deterministic unit tests.

## M3. Quality gates

Before merging a module: - Formatter passes. - Linter passes. - Type
checker passes. - Unit tests pass. - Relevant integration tests pass. -
Security tests pass where applicable. - No unresolved critical/high
vulnerability introduced. - API and schema docs updated. - No secrets or
personal data in logs/fixtures. - Full regression suite passes.

Suggested coverage target: - At least 85% line coverage for core
domain/business logic. - 100% test coverage for quota reservation, state
transition guards, approval invalidation and send-reconciliation
decision branches where practical. - Coverage percentage is not a
substitute for meaningful assertions.

------------------------------------------------------------------------

# PART N --- OBSERVABILITY AND OPERATIONS

-   Use structured JSON logs with request ID, user ID (internal UUID
    only), module, operation and safe error code.
-   Never log OAuth tokens, full resumes, full email bodies or uploaded
    file contents.
-   Track metrics: extraction success/failure, OCR confidence, AI
    latency, AI quota errors, resume match distribution, draft
    generation errors, Gmail send outcomes, unknown sends, quota blocks,
    queue depth and worker failures.
-   Alert on repeated `UNKNOWN` send outcomes, OAuth failures, queue
    backlog and database/storage failures.
-   Add readiness and liveness endpoints.
-   Add a reconciliation job for stale `SENDING`/`UNKNOWN` attempts.
-   Document how to rotate credentials and recover from a provider
    outage.
-   Keep audit events separate from diagnostic logs.

------------------------------------------------------------------------

# PART O --- UI REQUIREMENTS

## O1. Main screens

1.  Login and account connection.
2.  Dashboard with today's limit, sent count, pending reviews and recent
    applications.
3.  Resume manager with upload, parse status, extracted facts and
    version history.
4.  Job intake with text area and image/PDF upload.
5.  Job analysis view with extracted company, title, skills, location,
    recruiter contacts and source evidence.
6.  Resume match comparison with score breakdown and warnings.
7.  Email review page showing:
    -   To address;
    -   source evidence for the address;
    -   subject;
    -   editable body;
    -   exact resume filename/version/file size;
    -   warnings and match explanation;
    -   daily quota remaining;
    -   approval/send action.
8.  Application history with filters and timeline.
9.  Gmail connection and permissions settings.
10. Safety settings including daily limit and optional auto-send policy.

## O2. UI safety

-   No one-click send directly from a job card.
-   Send button must be disabled until all required checks pass.
-   Confirmation dialog must repeat recipient, subject and attachment.
-   Show `UNKNOWN` prominently and explain that the system is checking
    whether Gmail accepted the message.
-   Do not show "Delivered" unless delivery evidence exists. Use
    "Accepted by Gmail" or "Sent via Gmail API".
-   Warnings must be textual, not colour-only.

------------------------------------------------------------------------

# PART P --- ENVIRONMENT CONFIGURATION

Create `.env.example` with placeholders only:

``` dotenv
# Application
APP_ENV=development
APP_NAME=JobApplyAI
API_V1_PREFIX=/api/v1
FRONTEND_ORIGIN=http://localhost:5173
TIMEZONE=Asia/Kolkata
DAILY_APPLICATION_LIMIT=5

# Supabase
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
SUPABASE_JWT_AUDIENCE=authenticated

# Database (only if direct DB connection is used)
DATABASE_URL=

# Gemini
GEMINI_API_KEY=
GEMINI_MODEL=

# Google OAuth / Gmail
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=
GOOGLE_OAUTH_SCOPES=
TOKEN_ENCRYPTION_KEY=

# Redis / Celery (optional until worker phase)
REDIS_URL=

# Upload limits
MAX_UPLOAD_SIZE_MB=15
MAX_PDF_PAGES=30

# Logging
LOG_LEVEL=INFO
```

Rules: - Never commit `.env`. - Frontend variables must use a public
prefix only when genuinely safe. - `SUPABASE_SERVICE_ROLE_KEY`,
`GEMINI_API_KEY`, Google client secret and token encryption key are
backend-only. - Validate required settings at startup. - Do not provide
insecure production defaults. - Do not use the Supabase service-role key
for normal user-scoped queries if user JWT/RLS can be used. If
privileged backend access is required, isolate it behind narrow service
methods and enforce ownership explicitly.

------------------------------------------------------------------------

# PART Q --- DEPLOYMENT STRATEGY

## Q1. Development

-   Run frontend and FastAPI locally.
-   Use Supabase local development or a dedicated development Supabase
    project.
-   Use local Redis only when worker processing is enabled.
-   Use fake Gmail/AI adapters for most tests.
-   Use a dedicated test Google account for integration testing.

## Q2. Production

-   Deploy frontend and backend over HTTPS.
-   Run worker separately from API if Celery is enabled.
-   Use production Supabase project with RLS and private buckets.
-   Configure Google OAuth consent and authorized redirect URIs.
-   Keep production secrets in platform secret management.
-   Apply migrations through a controlled release job.
-   Configure backups and periodically test restore.
-   Add rate limiting and upload limits.
-   Monitor queue health and unknown send reconciliation.

## Q3. Deployment trade-offs

-   A single small deployment is simpler and cheaper initially, but API
    and worker resource contention can occur.
-   Separate worker deployment improves isolation but adds cost and
    operational work.
-   Start with API + optional worker in one repository; split runtime
    processes only when needed.
-   Do not introduce Kubernetes for this project initially.

------------------------------------------------------------------------

# PART R --- ACCEPTANCE CRITERIA FOR THE COMPLETE PRODUCT

The product is ready for controlled personal use only when all of the
following are true:

-   User can authenticate securely.
-   User can connect and disconnect Gmail.
-   User can upload multiple resumes and inspect parsed facts.
-   User can paste job text or upload an image/PDF.
-   System extracts job details and recruiter email with source
    evidence.
-   Ambiguous or unverified recipient blocks sending.
-   System detects portal-only and no-email instructions.
-   Resume matching explains its score and hard eligibility.
-   Email draft uses only verified user facts.
-   User can inspect exact recipient, subject, body and attachment.
-   Editing approved content invalidates approval.
-   Backend enforces daily limit of five in Asia/Kolkata.
-   Duplicate and concurrent send attempts are handled safely.
-   Gmail send outcomes are recorded accurately.
-   Ambiguous sends become `UNKNOWN` and are reconciled without blind
    retry.
-   RLS prevents cross-user access.
-   OAuth tokens and secrets are not exposed.
-   Each module's tests and full regression suite pass.
-   Backup, restore, deployment and Gmail reconnection procedures are
    documented.

------------------------------------------------------------------------

# PART S --- FIRST TASK FOR THE CODING AGENT

Do not start by writing all application code.

Your first response must: 1. Confirm that you understand the product and
safety constraints. 2. Inspect the repository and report its current
state. 3. Identify whether this is a new project or an existing
codebase. 4. Propose the implementation sequence from Module 0 onward.
5. List the initial dependencies and explain any version compatibility
concerns. 6. Identify secrets and external accounts the user must
configure later. 7. Create or update only the Module 0 foundation after
presenting the plan. 8. Add a `docs/implementation/module-status.md`
checklist.

After Module 0: - Run all Module 0 checks. - Show the commands and
actual results. - Stop and wait for the user's approval before starting
Module 1.

For every subsequent module, follow the same inspect → plan → implement
→ test → document → report → wait workflow.

**Do not skip tests to save time. Do not implement future modules
prematurely. Do not weaken a safety requirement to make a demo appear
successful.**

------------------------------------------------------------------------

# PART T --- IMPORTANT DESIGN DECISIONS / ADR SUMMARY

  -----------------------------------------------------------------------
  Decision                Chosen approach         Reason
  ----------------------- ----------------------- -----------------------
  Architecture            Modular monolith        Easier to understand
                                                  and maintain than early
                                                  microservices

  Backend                 Python + FastAPI        Strong document and AI
                                                  ecosystem

  Frontend                React + TypeScript +    Mature, typed and
                          Vite                    maintainable UI

  Data platform           Supabase                PostgreSQL, Auth,
                                                  Storage and RLS

  AI                      Gemini behind provider  Can replace provider
                          interface               without rewriting
                                                  business logic

  Email                   Gmail API               Sends from user's
                                                  authorized account

  Sending default         Manual approval         Prevent accidental
                                                  professional
                                                  communication

  Auto-send               Optional and disabled   Requires explicit user
                          by default              opt-in and strict
                                                  policy

  Daily limit             Five successful         User-defined safety cap
                          sends/day, Asia/Kolkata 

  Resume matching         Rules + evidence +      Explainable and less
                          optional semantic score dependent on AI
                                                  judgement

  Job extraction          OCR/PDF parser +        Handles text, images
                          structured AI output    and documents

  Background jobs         Celery + Redis when     Avoid blocking API on
                          needed                  long-running work

  Retry                   Safe retries only;      Prevent duplicate
                          reconcile Gmail         emails
                          ambiguity               

  Multi-user readiness    `user_id` + RLS from    Future extension
                          day one                 without redesign
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## Final instruction

Build this as a professional, secure and maintainable application---not
as a quick automation script. Optimize for correctness, clear module
boundaries, testability, explainability and safe failure behaviour. A
feature is complete only when its implementation, tests, documentation
and failure handling are complete.
