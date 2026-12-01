alter table public.resumes
    add column if not exists series_id uuid not null default gen_random_uuid();

create unique index if not exists resumes_user_series_version_idx
    on public.resumes (user_id, series_id, version_number);

create unique index if not exists resumes_one_active_series_idx
    on public.resumes (user_id, series_id)
    where is_active;

create index if not exists resumes_user_series_created_idx
    on public.resumes (user_id, series_id, created_at desc);
