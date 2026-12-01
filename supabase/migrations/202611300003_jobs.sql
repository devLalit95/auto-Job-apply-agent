create table if not exists public.job_posts (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    input_type text not null
        constraint job_posts_input_type_valid
        check (input_type in ('TEXT', 'IMAGE', 'PDF')),
    storage_path text,
    original_text text not null,
    extracted_text text,
    content_sha256 text not null
        constraint job_posts_sha256_format check (content_sha256 ~ '^[a-f0-9]{64}$'),
    extraction_status text not null default 'PENDING'
        constraint job_posts_status_valid check (
            extraction_status in ('PENDING', 'PROCESSING', 'READY', 'FAILED')
        ),
    parser_version text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (user_id, id)
);

create table if not exists public.jobs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    job_post_id uuid not null,
    company_name text,
    job_title text,
    description text,
    location text,
    work_mode text,
    employment_type text,
    experience_min_years integer,
    experience_max_years integer,
    mandatory_skills jsonb not null default '[]'::jsonb,
    optional_skills jsonb not null default '[]'::jsonb,
    education_requirements jsonb not null default '[]'::jsonb,
    application_method text,
    deadline timestamptz,
    risk_flags jsonb not null default '[]'::jsonb,
    extraction_confidence numeric(4, 3),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    foreign key (user_id, job_post_id)
        references public.job_posts(user_id, id),
    unique (user_id, id),
    constraint jobs_experience_range_valid check (
        experience_min_years is null
        or experience_max_years is null
        or experience_min_years <= experience_max_years
    ),
    constraint jobs_extraction_confidence_valid check (
        extraction_confidence is null
        or extraction_confidence between 0 and 1
    )
);

create table if not exists public.recruiter_contacts (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    job_id uuid not null,
    email text not null,
    contact_type text,
    source_excerpt text not null,
    source_location text,
    syntax_valid boolean not null default false,
    domain_check_status text not null default 'NOT_CHECKED',
    user_verified boolean not null default false,
    created_at timestamptz not null default now(),
    foreign key (user_id, job_id)
        references public.jobs(user_id, id)
);

alter table public.job_posts enable row level security;
alter table public.jobs enable row level security;
alter table public.recruiter_contacts enable row level security;

create policy "job_posts_select_own" on public.job_posts
    for select using ((select auth.uid()) = user_id);
create policy "job_posts_insert_own" on public.job_posts
    for insert with check ((select auth.uid()) = user_id);
create policy "job_posts_update_own" on public.job_posts
    for update using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
create policy "job_posts_delete_own" on public.job_posts
    for delete using ((select auth.uid()) = user_id);

create policy "jobs_select_own" on public.jobs
    for select using ((select auth.uid()) = user_id);
create policy "jobs_insert_own" on public.jobs
    for insert with check ((select auth.uid()) = user_id);
create policy "jobs_update_own" on public.jobs
    for update using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
create policy "jobs_delete_own" on public.jobs
    for delete using ((select auth.uid()) = user_id);

create policy "recruiter_select_own" on public.recruiter_contacts
    for select using ((select auth.uid()) = user_id);
create policy "recruiter_insert_own" on public.recruiter_contacts
    for insert with check ((select auth.uid()) = user_id);
create policy "recruiter_update_own" on public.recruiter_contacts
    for update using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
create policy "recruiter_delete_own" on public.recruiter_contacts
    for delete using ((select auth.uid()) = user_id);

create index job_posts_user_created_idx
    on public.job_posts (user_id, created_at desc);
create index jobs_user_created_idx
    on public.jobs (user_id, created_at desc);
create index recruiter_job_idx
    on public.recruiter_contacts (job_id);
