create policy "resume_storage_select_own"
    on storage.objects for select
    using (
        bucket_id = 'resumes'
        and (select auth.uid())::text = (storage.foldername(name))[1]
    );

create policy "resume_storage_insert_own"
    on storage.objects for insert
    with check (
        bucket_id = 'resumes'
        and (select auth.uid())::text = (storage.foldername(name))[1]
    );

create policy "resume_storage_update_own"
    on storage.objects for update
    using (
        bucket_id = 'resumes'
        and (select auth.uid())::text = (storage.foldername(name))[1]
    )
    with check (
        bucket_id = 'resumes'
        and (select auth.uid())::text = (storage.foldername(name))[1]
    );

create policy "resume_storage_delete_own"
    on storage.objects for delete
    using (
        bucket_id = 'resumes'
        and (select auth.uid())::text = (storage.foldername(name))[1]
    );

create policy "job_post_storage_select_own"
    on storage.objects for select
    using (
        bucket_id = 'job-posts'
        and (select auth.uid())::text = (storage.foldername(name))[1]
    );

create policy "job_post_storage_insert_own"
    on storage.objects for insert
    with check (
        bucket_id = 'job-posts'
        and (select auth.uid())::text = (storage.foldername(name))[1]
    );

create policy "job_post_storage_update_own"
    on storage.objects for update
    using (
        bucket_id = 'job-posts'
        and (select auth.uid())::text = (storage.foldername(name))[1]
    )
    with check (
        bucket_id = 'job-posts'
        and (select auth.uid())::text = (storage.foldername(name))[1]
    );

create policy "job_post_storage_delete_own"
    on storage.objects for delete
    using (
        bucket_id = 'job-posts'
        and (select auth.uid())::text = (storage.foldername(name))[1]
    );
