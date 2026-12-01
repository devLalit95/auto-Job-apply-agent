# Supabase Cloud Setup

Module 1 targets the existing Supabase cloud project only. Do not run or use
a local Supabase stack.

## Required configuration

Place application values and remote CLI credentials in the uncommitted
`backend/.env` file:

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `SUPABASE_PROJECT_REF`
- `SUPABASE_ACCESS_TOKEN`
- `SUPABASE_DB_PASSWORD`

The service-role key is server-only. Never add it to frontend environment
variables or source control. The CLI access token and database password are
also secrets; they are used only for remote migrations and are not needed by
the running application.

`DATABASE_URL` is optional and is only needed for a direct PostgreSQL
connection. It is not the Supabase API URL and must never be exposed to the
frontend. If using the Supabase dashboard SQL editor, no database connection
string is needed.

## Apply migrations remotely

This repository includes Supabase CLI metadata for remote migrations. It does
not start or configure a local Supabase stack.

From the repository root, source the trusted local environment file and link
to the cloud project:

```bash
set -a
. backend/.env
set +a
npx --yes supabase@3.4.0 link --project-ref "$SUPABASE_PROJECT_REF"
```

Then preview, apply, and test the migrations:

```bash
npx --yes supabase@3.4.0 db push --remote --password "$SUPABASE_DB_PASSWORD" --dry-run
npx --yes supabase@3.4.0 db push --remote --password "$SUPABASE_DB_PASSWORD" --yes
npx --yes supabase@3.4.0 test db --remote
```

Review the dry-run output before applying. These commands target the linked
cloud project; do not run `supabase start`.

## Validation

Create two independent authenticated test users in Supabase Auth, then verify:

- Each user can read and update only their own profile.
- Neither user can read, insert, update, or delete the other user's rows.
- Storage access for `resumes/{user_id}/...` and
  `job-posts/{user_id}/...` is isolated by user.
- Invalid status values and positive-size constraints are rejected.
- Cross-user foreign keys cannot be created.

The automated pgTAP file `supabase/tests/database/foundation.sql` checks schema,
RLS policy presence, and private storage-bucket configuration. It does not by
itself prove two-user isolation; complete that verification with two distinct
authenticated test accounts before marking Module 1 complete.

The CLI credential placeholders are currently blank, so migrations and
database tests have not been run against the cloud project.

## Rollback

Restore from the project backup or remove newly added objects in a reviewed
database migration. Do not use destructive SQL in normal application startup.
