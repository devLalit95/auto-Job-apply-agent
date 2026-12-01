create table if not exists public.audit_events (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    entity_type text not null,
    entity_id uuid not null,
    event_type text not null,
    metadata jsonb not null default '{}'::jsonb,
    created_at timestamptz not null default now(),
    constraint audit_metadata_no_secrets check (
        (metadata ? 'secret') = false
        and (metadata ? 'access_token') = false
        and (metadata ? 'refresh_token') = false
        and (metadata ? 'token') = false
    )
);

alter table public.audit_events enable row level security;

create policy "audit_select_own" on public.audit_events
    for select using ((select auth.uid()) = user_id);

create index audit_events_user_created_idx
    on public.audit_events (user_id, created_at desc);
create index audit_events_entity_idx
    on public.audit_events (entity_type, entity_id);
