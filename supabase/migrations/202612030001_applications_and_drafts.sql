create table if not exists public.applications (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    job_id uuid not null,
    selected_resume_id uuid not null,
    selected_resume_version integer not null
        constraint applications_resume_version_positive
        check (selected_resume_version > 0),
    selected_resume_sha256 text not null
        constraint applications_resume_sha256_format
        check (selected_resume_sha256 ~ '^[a-f0-9]{64}$'),
    recipient_email text not null,
    status text not null default 'DRAFT_READY'
        constraint applications_status_valid
        check (
            status in (
                'RECEIVED', 'EXTRACTING', 'EXTRACTED', 'NEEDS_REVIEW',
                'VALIDATING', 'MATCHING', 'DRAFT_READY', 'AWAITING_APPROVAL',
                'APPROVED', 'RESERVED', 'SENDING', 'SENT', 'FAILED',
                'UNKNOWN', 'CANCELLED', 'BLOCKED'
            )
        ),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    foreign key (user_id, job_id)
        references public.jobs(user_id, id),
    foreign key (user_id, selected_resume_id, selected_resume_version)
        references public.resumes(user_id, id, version_number),
    unique (user_id, id)
);

create table if not exists public.email_drafts (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    application_id uuid not null,
    to_email text not null,
    subject text not null,
    body_text text not null,
    body_html text,
    draft_version integer not null default 1
        constraint email_drafts_version_positive check (draft_version > 0),
    model_provider text not null default 'local-template',
    model_name text not null default 'none',
    prompt_version text not null,
    content_hash text not null
        constraint email_drafts_content_hash_format
        check (content_hash ~ '^[a-f0-9]{64}$'),
    source_metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    foreign key (user_id, application_id)
        references public.applications(user_id, id) on delete cascade
);

alter table public.applications enable row level security;
alter table public.email_drafts enable row level security;

create policy "applications_select_own" on public.applications
    for select using ((select auth.uid()) = user_id);
create policy "applications_insert_own" on public.applications
    for insert with check ((select auth.uid()) = user_id);
create policy "applications_update_own" on public.applications
    for update using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
create policy "applications_delete_own" on public.applications
    for delete using ((select auth.uid()) = user_id);

create policy "email_drafts_select_own" on public.email_drafts
    for select using ((select auth.uid()) = user_id);
create policy "email_drafts_insert_own" on public.email_drafts
    for insert with check ((select auth.uid()) = user_id);
create policy "email_drafts_update_own" on public.email_drafts
    for update using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
create policy "email_drafts_delete_own" on public.email_drafts
    for delete using ((select auth.uid()) = user_id);

create index applications_user_created_idx
    on public.applications(user_id, created_at desc);
create index email_drafts_application_version_idx
    on public.email_drafts(application_id, draft_version desc);
