create table public.profiles (
    id uuid primary key references auth.users (id) on delete cascade,
    username text not null,
    role text not null,
    status text not null,
    created_at timestamptz not null default now(),
    constraint profiles_username_unique unique (username),
    constraint profiles_username_nonblank_check
        check (
            username !~ '^[[:space:]]*$'
            and username !~ '^[[:space:]]'
            and username !~ '[[:space:]]$'
        ),
    constraint profiles_role_check
        check (role in ('SuperAdmin', 'Admin', 'Teacher', 'Student')),
    constraint profiles_status_check
        check (status in ('active', 'inactive', 'archived'))
);

alter table public.profiles enable row level security;

revoke all on table public.profiles
    from public, anon, authenticated, service_role;

grant select (id, username, role, status)
    on table public.profiles to authenticated;

grant select (id, username)
    on table public.profiles to service_role;

create policy profiles_select_own
    on public.profiles
    for select
    to authenticated
    using ((select auth.uid()) = id);
