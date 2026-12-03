begin;

select plan(34);

select has_table('public', 'profiles', 'profiles table exists');
select has_table('public', 'resumes', 'resumes table exists');
select ok(
    exists (
        select 1
        from information_schema.columns
        where table_schema = 'public'
          and table_name = 'resumes'
          and column_name = 'series_id'
          and is_nullable = 'NO'
    ),
    'resume versions have a series identifier'
);
select ok(
    exists (
        select 1
        from pg_indexes
        where schemaname = 'public'
          and tablename = 'resumes'
          and indexname = 'resumes_one_active_series_idx'
          and indexdef like '%WHERE is_active%'
    ),
    'resume series permit only one active version'
);
select has_table('public', 'resume_facts', 'resume_facts table exists');
select has_table('public', 'job_posts', 'job_posts table exists');
select has_table('public', 'jobs', 'jobs table exists');
select has_table('public', 'recruiter_contacts', 'recruiter_contacts table exists');
select has_table('public', 'resume_match_results',
    'resume match results table exists');
select has_table('public', 'applications', 'applications table exists');
select has_table('public', 'email_drafts', 'email drafts table exists');
select has_table('public', 'audit_events', 'audit_events table exists');

select has_column('public', 'profiles', 'daily_application_limit',
    'profiles has configured daily limit');
select col_is_pk('public', 'profiles', 'id',
    'profiles id is primary key');
select col_is_fk('public', 'resumes', 'user_id',
    'resumes belongs to an auth user');
select col_is_fk('public', 'job_posts', 'user_id',
    'job posts belongs to an auth user');
select ok(
    exists (
        select 1
        from pg_constraint
        where conname = 'jobs_job_post_id_fkey'
           or (conrelid = 'public.jobs'::regclass
               and contype = 'f'
               and pg_get_constraintdef(oid) like '%job_post_id%')
    ),
    'jobs belongs to a job post');
select ok(
    exists (
        select 1
        from pg_constraint
        where conrelid = 'public.resumes'::regclass
          and conname = 'resumes_status_valid'
    ),
    'resume status is constrained');
select ok(
    exists (
        select 1
        from pg_constraint
        where conrelid = 'public.jobs'::regclass
          and conname = 'jobs_experience_range_valid'
    ),
    'job experience range is constrained');
select ok(exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'resumes' and policyname = 'resumes_select_own'), 'resume select policy exists');
select ok(exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'profiles' and policyname = 'profiles_select_own'), 'profile select policy exists');
select ok(exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'resume_facts' and policyname = 'resume_facts_select_own'), 'resume fact select policy exists');
select ok(exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'job_posts' and policyname = 'job_posts_select_own'), 'job post select policy exists');
select ok(exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'jobs' and policyname = 'jobs_select_own'), 'job select policy exists');
select ok(exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'recruiter_contacts' and policyname = 'recruiter_select_own'), 'recruiter contact select policy exists');
select ok(exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'applications' and policyname = 'applications_select_own'), 'application select policy exists');
select ok(exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'email_drafts' and policyname = 'email_drafts_select_own'), 'email draft select policy exists');
select ok(exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'audit_events' and policyname = 'audit_select_own'), 'audit select policy exists');

select ok(
    (select bool_and(c.relrowsecurity)
     from pg_class c
     join pg_namespace n on n.oid = c.relnamespace
     where n.nspname = 'public'
       and c.relname in ('profiles', 'resumes', 'resume_facts', 'job_posts',
                         'jobs', 'recruiter_contacts', 'applications',
                         'email_drafts', 'resume_match_results', 'audit_events')),
    'RLS is enabled on all user-owned tables'
);

select ok(
    not exists (
        select 1 from pg_policies
        where schemaname = 'public'
          and tablename = 'audit_events'
          and cmd in ('INSERT', 'UPDATE', 'DELETE', 'ALL')
    ),
    'audit events have no client mutation policy'
);

select ok(
    (select count(*) = 2 and bool_and(public = false)
     from storage.buckets
     where id in ('resumes', 'job-posts')),
    'both storage buckets exist and are private'
);

select ok(exists (select 1 from pg_policies where schemaname = 'storage' and tablename = 'objects' and policyname = 'resume_storage_select_own'), 'resume storage select is ownership restricted');
select ok(exists (select 1 from pg_policies where schemaname = 'storage' and tablename = 'objects' and policyname = 'resume_storage_insert_own'), 'resume storage insert is ownership restricted');
select ok(exists (select 1 from pg_policies where schemaname = 'storage' and tablename = 'objects' and policyname = 'resume_storage_update_own'), 'resume storage update is ownership restricted');
select ok(exists (select 1 from pg_policies where schemaname = 'storage' and tablename = 'objects' and policyname = 'resume_storage_delete_own'), 'resume storage delete is ownership restricted');
select ok(exists (select 1 from pg_policies where schemaname = 'storage' and tablename = 'objects' and policyname = 'job_post_storage_select_own'), 'job post storage select is ownership restricted');
select ok(exists (select 1 from pg_policies where schemaname = 'storage' and tablename = 'objects' and policyname = 'job_post_storage_insert_own'), 'job post storage insert is ownership restricted');
select ok(exists (select 1 from pg_policies where schemaname = 'storage' and tablename = 'objects' and policyname = 'job_post_storage_update_own'), 'job post storage update is ownership restricted');
select ok(exists (select 1 from pg_policies where schemaname = 'storage' and tablename = 'objects' and policyname = 'job_post_storage_delete_own'), 'job post storage delete is ownership restricted');

select * from finish();
rollback;
