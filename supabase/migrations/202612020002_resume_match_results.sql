create table if not exists public.resume_match_results (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    job_id uuid not null,
    resume_id uuid not null,
    resume_version integer not null
        constraint resume_match_resume_version_positive
        check (resume_version > 0),
    overall_score numeric(5, 4) not null
        constraint resume_match_overall_score_valid
        check (overall_score between 0 and 1),
    hard_eligible boolean not null default false,
    score_breakdown jsonb not null default '{}'::jsonb,
    matched_evidence jsonb not null default '[]'::jsonb,
    missing_requirements jsonb not null default '[]'::jsonb,
    warnings jsonb not null default '[]'::jsonb,
    matcher_version text not null,
    manual_override boolean not null default false,
    override_reason text,
    created_at timestamptz not null default now(),
    foreign key (user_id, job_id)
        references public.jobs(user_id, id),
    foreign key (user_id, resume_id)
        references public.resumes(user_id, id),
    unique (user_id, job_id, resume_id)
);

alter table public.resume_match_results enable row level security;

create policy "resume_match_select_own" on public.resume_match_results
    for select using ((select auth.uid()) = user_id);
create policy "resume_match_insert_own" on public.resume_match_results
    for insert with check ((select auth.uid()) = user_id);
create policy "resume_match_update_own" on public.resume_match_results
    for update using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
create policy "resume_match_delete_own" on public.resume_match_results
    for delete using ((select auth.uid()) = user_id);

create index resume_match_job_idx
    on public.resume_match_results(job_id, overall_score desc);
