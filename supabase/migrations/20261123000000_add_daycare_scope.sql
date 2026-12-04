create table public.daycares (
    id uuid primary key default gen_random_uuid(),
    name text not null,
    created_at timestamptz not null default now(),
    constraint daycares_name_nonblank_check
        check (
            name !~ '^[[:space:]]*$'
            and name !~ '^[[:space:]]'
            and name !~ '[[:space:]]$'
        )
);

alter table public.profiles
    add column daycare_id uuid
        references public.daycares (id) on delete restrict,
    add constraint profiles_daycare_role_check
        check (
            (role = 'SuperAdmin' and daycare_id is null)
            or (
                role in ('Admin', 'Teacher', 'Student')
                and daycare_id is not null
            )
        );

create index profiles_daycare_id_idx
    on public.profiles (daycare_id);

alter table public.daycares enable row level security;

revoke all on table public.daycares
    from public, anon, authenticated, service_role;

grant select on table public.daycares to authenticated;
grant select (daycare_id) on table public.profiles to authenticated;

create policy daycares_select_own
    on public.daycares
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.daycare_id = daycares.id
        )
    );
