insert into storage.buckets (id, name, public)
values ('resumes', 'resumes', false),
       ('job-posts', 'job-posts', false)
on conflict (id) do update set public = excluded.public;
