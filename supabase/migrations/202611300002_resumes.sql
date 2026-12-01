create table if not exists public.resumes (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    storage_path text not null,
    original_filename text not null,
    mime_type text not null,
    file_size_bytes bigint not null
        constraint resumes_file_size_positive check (file_size_bytes > 0),
    sha256 text not null
        constraint resumes_sha256_format check (sha256 ~ '^[a-f0-9]{64}$'),
    version_number integer not null default 1
        constraint resumes_version_positive check (version_number > 0),
    parsed_text text,
    parsed_profile jsonb not null default '{}'::jsonb,
    parser_version text,
    status text not null default 'UPLOADED'
        constraint resumes_status_valid check (
            status in ('UPLOADED', 'PARSING', 'READY', 'FAILED', 'ARCHIVED')
        ),
    is_active boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (user_id, id),
    unique (user_id, id, version_number)
);

create table if not exists public.resume_facts (
    id uuid primary key default gen_random_uuid(),
    resume_id uuid not null,
    user_id uuid not null references auth.users(id) on delete cascade,
    fact_type text not null
        constraint resume_facts_type_valid check (
            fact_type in ('skill', 'project', 'education', 'experience',
                          'certification', 'link')
        ),
    fact_value jsonb not null,
    source_excerpt text,
    confidence numeric(4, 3),
    user_verified boolean not null default false,
    created_at timestamptz not null default now(),
    foreign key (user_id, resume_id)
        references public.resumes(user_id, id),
    constraint resume_facts_confidence_valid check (
        confidence is null or confidence between 0 and 1
    )
);

alter table public.resumes enable row level security;
alter table public.resume_facts enable row level security;

create policy "resumes_select_own" on public.resumes
    for select using ((select auth.uid()) = user_id);
create policy "resumes_insert_own" on public.resumes
    for insert with check ((select auth.uid()) = user_id);
create policy "resumes_update_own" on public.resumes
    for update using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
create policy "resumes_delete_own" on public.resumes
    for delete using ((select auth.uid()) = user_id);

create policy "resume_facts_select_own" on public.resume_facts
    for select using ((select auth.uid()) = user_id);
create policy "resume_facts_insert_own" on public.resume_facts
    for insert with check ((select auth.uid()) = user_id);
create policy "resume_facts_update_own" on public.resume_facts
    for update using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
create policy "resume_facts_delete_own" on public.resume_facts
    for delete using ((select auth.uid()) = user_id);

create index resumes_user_created_idx
    on public.resumes (user_id, created_at desc);
create index resume_facts_resume_idx
    on public.resume_facts (resume_id);
