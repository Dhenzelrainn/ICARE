create table public.school_years (
    id uuid primary key default gen_random_uuid(),
    daycare_id uuid not null
        references public.daycares (id) on delete restrict,
    name text not null,
    starts_on date not null,
    ends_on date not null,
    archived_at timestamptz,
    created_at timestamptz not null default now(),
    constraint school_years_name_nonblank_check
        check (
            name !~ '^[[:space:]]*$'
            and name !~ '^[[:space:]]'
            and name !~ '[[:space:]]$'
        ),
    constraint school_years_date_range_check
        check (starts_on <= ends_on),
    constraint school_years_daycare_name_unique
        unique (daycare_id, name),
    constraint school_years_id_daycare_unique
        unique (id, daycare_id)
);

create table public.sections (
    id uuid primary key default gen_random_uuid(),
    daycare_id uuid not null,
    school_year_id uuid not null,
    name text not null,
    archived_at timestamptz,
    created_at timestamptz not null default now(),
    constraint sections_name_nonblank_check
        check (
            name !~ '^[[:space:]]*$'
            and name !~ '^[[:space:]]'
            and name !~ '[[:space:]]$'
        ),
    constraint sections_school_year_name_unique
        unique (school_year_id, name),
    constraint sections_id_daycare_unique
        unique (id, daycare_id),
    constraint sections_school_year_daycare_fkey
        foreign key (school_year_id, daycare_id)
        references public.school_years (id, daycare_id)
        on delete restrict
);

create table public.batches (
    id uuid primary key default gen_random_uuid(),
    daycare_id uuid not null,
    section_id uuid not null,
    name text not null,
    archived_at timestamptz,
    created_at timestamptz not null default now(),
    constraint batches_name_nonblank_check
        check (
            name !~ '^[[:space:]]*$'
            and name !~ '^[[:space:]]'
            and name !~ '[[:space:]]$'
        ),
    constraint batches_section_name_unique
        unique (section_id, name),
    constraint batches_id_daycare_unique
        unique (id, daycare_id),
    constraint batches_section_daycare_fkey
        foreign key (section_id, daycare_id)
        references public.sections (id, daycare_id)
        on delete restrict
);

create index sections_daycare_school_year_idx
    on public.sections (daycare_id, school_year_id);

create index batches_daycare_section_idx
    on public.batches (daycare_id, section_id);

alter table public.school_years enable row level security;
alter table public.sections enable row level security;
alter table public.batches enable row level security;

revoke all on table public.school_years
    from public, anon, authenticated, service_role;
revoke all on table public.sections
    from public, anon, authenticated, service_role;
revoke all on table public.batches
    from public, anon, authenticated, service_role;

grant select on table public.school_years to authenticated;
grant insert (daycare_id, name, starts_on, ends_on)
    on table public.school_years to authenticated;
grant update (name, starts_on, ends_on, archived_at)
    on table public.school_years to authenticated;

grant select on table public.sections to authenticated;
grant insert (daycare_id, school_year_id, name)
    on table public.sections to authenticated;
grant update (name, archived_at)
    on table public.sections to authenticated;

grant select on table public.batches to authenticated;
grant insert (daycare_id, section_id, name)
    on table public.batches to authenticated;
grant update (name, archived_at)
    on table public.batches to authenticated;

create policy school_years_select_admin
    on public.school_years
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = school_years.daycare_id
        )
    );

create policy school_years_insert_admin
    on public.school_years
    for insert
    to authenticated
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = school_years.daycare_id
        )
    );

create policy school_years_update_admin
    on public.school_years
    for update
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = school_years.daycare_id
        )
    )
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = school_years.daycare_id
        )
    );

create policy sections_select_admin
    on public.sections
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = sections.daycare_id
        )
    );

create policy sections_insert_admin
    on public.sections
    for insert
    to authenticated
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = sections.daycare_id
        )
    );

create policy sections_update_admin
    on public.sections
    for update
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = sections.daycare_id
        )
    )
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = sections.daycare_id
        )
    );

create policy batches_select_admin
    on public.batches
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = batches.daycare_id
        )
    );

create policy batches_insert_admin
    on public.batches
    for insert
    to authenticated
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = batches.daycare_id
        )
    );

create policy batches_update_admin
    on public.batches
    for update
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = batches.daycare_id
        )
    )
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = batches.daycare_id
        )
    );
