begin;

select plan(32);

select has_table('public', 'profiles', 'profiles table exists');
select has_table('public', 'resumes', 'resumes table exists');
select has_table('public', 'resume_facts', 'resume_facts table exists');
select has_table('public', 'job_posts', 'job_posts table exists');
select has_table('public', 'jobs', 'jobs table exists');
select has_table('public', 'recruiter_contacts', 'recruiter_contacts table exists');
select has_table('public', 'audit_events', 'audit_events table exists');

select has_column('public', 'profiles', 'daily_application_limit',
    'profiles has configured daily limit');
select col_is_pk('public', 'profiles', 'id',
    'profiles id is primary key');
select col_is_fk('public', 'resumes', 'user_id',
    'resumes belongs to an auth user');
select col_is_fk('public', 'job_posts', 'user_id',
    'job posts belongs to an auth user');
select col_is_fk('public', 'jobs', 'job_post_id',
    'jobs belongs to a job post');
select has_check('public', 'resumes', 'resumes_status_valid',
    'resume status is constrained');
select has_check('public', 'jobs', 'jobs_experience_range_valid',
    'job experience range is constrained');
select has_policy('public', 'resumes', 'resumes_select_own',
    'resume select policy exists');
select has_policy('public', 'profiles', 'profiles_select_own',
    'profile select policy exists');
select has_policy('public', 'resume_facts', 'resume_facts_select_own',
    'resume fact select policy exists');
select has_policy('public', 'job_posts', 'job_posts_select_own',
    'job post select policy exists');
select has_policy('public', 'jobs', 'jobs_select_own',
    'job select policy exists');
select has_policy('public', 'recruiter_contacts', 'recruiter_select_own',
    'recruiter contact select policy exists');
select has_policy('public', 'audit_events', 'audit_select_own',
    'audit select policy exists');

select ok(
    (select bool_and(c.relrowsecurity)
     from pg_class c
     join pg_namespace n on n.oid = c.relnamespace
     where n.nspname = 'public'
       and c.relname in ('profiles', 'resumes', 'resume_facts', 'job_posts',
                         'jobs', 'recruiter_contacts', 'audit_events')),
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

select has_policy('storage', 'objects', 'resume_storage_select_own',
    'resume storage select is ownership restricted');
select has_policy('storage', 'objects', 'resume_storage_insert_own',
    'resume storage insert is ownership restricted');
select has_policy('storage', 'objects', 'resume_storage_update_own',
    'resume storage update is ownership restricted');
select has_policy('storage', 'objects', 'resume_storage_delete_own',
    'resume storage delete is ownership restricted');
select has_policy('storage', 'objects', 'job_post_storage_select_own',
    'job post storage select is ownership restricted');
select has_policy('storage', 'objects', 'job_post_storage_insert_own',
    'job post storage insert is ownership restricted');
select has_policy('storage', 'objects', 'job_post_storage_update_own',
    'job post storage update is ownership restricted');
select has_policy('storage', 'objects', 'job_post_storage_delete_own',
    'job post storage delete is ownership restricted');

select * from finish();
rollback;
