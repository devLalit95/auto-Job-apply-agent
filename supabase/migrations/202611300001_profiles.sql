create table if not exists public.profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    display_name text,
    timezone text not null default 'Asia/Kolkata',
    daily_application_limit integer not null default 5
        constraint profiles_daily_application_limit_check
        check (daily_application_limit between 1 and 100),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

alter table public.profiles enable row level security;

create policy "profiles_select_own" on public.profiles
    for select using ((select auth.uid()) = id);
create policy "profiles_insert_own" on public.profiles
    for insert with check ((select auth.uid()) = id);
create policy "profiles_update_own" on public.profiles
    for update using ((select auth.uid()) = id)
    with check ((select auth.uid()) = id);

create or replace function public.handle_new_auth_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
    insert into public.profiles (id)
    values (new.id)
    on conflict (id) do nothing;
    return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_auth_user();
