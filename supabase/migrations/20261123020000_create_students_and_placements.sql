create extension if not exists btree_gist with schema extensions;

alter table public.profiles
    add constraint profiles_id_daycare_role_unique
        unique (id, daycare_id, role);

create table public.students (
    id uuid primary key default gen_random_uuid(),
    daycare_id uuid not null
        references public.daycares (id) on delete restrict,
    profile_id uuid,
    -- The composite foreign key below requires the linked profile to be a Student.
    profile_role text generated always as ('Student'::text) stored not null,
    first_name text not null,
    last_name text not null,
    created_at timestamptz not null default now(),
    constraint students_first_name_nonblank_check
        check (
            first_name !~ '^[[:space:]]*$'
            and first_name !~ '^[[:space:]]'
            and first_name !~ '[[:space:]]$'
        ),
    constraint students_last_name_nonblank_check
        check (
            last_name !~ '^[[:space:]]*$'
            and last_name !~ '^[[:space:]]'
            and last_name !~ '[[:space:]]$'
        ),
    constraint students_id_daycare_unique
        unique (id, daycare_id),
    constraint students_profile_daycare_role_fkey
        foreign key (profile_id, daycare_id, profile_role)
        references public.profiles (id, daycare_id, role)
        on delete restrict
);

create unique index students_profile_id_unique
    on public.students (profile_id)
    where profile_id is not null;

create index students_daycare_id_idx
    on public.students (daycare_id);

create table public.student_batch_placements (
    id uuid primary key default gen_random_uuid(),
    daycare_id uuid not null,
    student_id uuid not null,
    batch_id uuid not null,
    starts_on date not null,
    ends_on date,
    created_at timestamptz not null default now(),
    constraint student_batch_placements_date_range_check
        check (
            isfinite(starts_on)
            and (
                ends_on is null
                or (isfinite(ends_on) and starts_on <= ends_on)
            )
        ),
    constraint student_batch_placements_id_daycare_unique
        unique (id, daycare_id),
    constraint student_batch_placements_student_daycare_fkey
        foreign key (student_id, daycare_id)
        references public.students (id, daycare_id)
        on delete restrict,
    constraint student_batch_placements_batch_daycare_fkey
        foreign key (batch_id, daycare_id)
        references public.batches (id, daycare_id)
        on delete restrict,
    constraint student_batch_placements_no_overlapping_pair
        exclude using gist (
            student_id with =,
            batch_id with =,
            daterange(
                starts_on,
                coalesce(ends_on, 'infinity'::date),
                '[]'
            ) with &&
        )
);

create index student_batch_placements_daycare_id_idx
    on public.student_batch_placements (daycare_id);

alter table public.students enable row level security;
alter table public.student_batch_placements enable row level security;

revoke all on table public.students
    from public, anon, authenticated, service_role;
revoke all on table public.student_batch_placements
    from public, anon, authenticated, service_role;

grant select (id, daycare_id, profile_id, first_name, last_name, created_at)
    on table public.students to authenticated;
grant insert (daycare_id, profile_id, first_name, last_name)
    on table public.students to authenticated;
grant update (profile_id, first_name, last_name)
    on table public.students to authenticated;

grant select (
    id,
    daycare_id,
    student_id,
    batch_id,
    starts_on,
    ends_on,
    created_at
)
    on table public.student_batch_placements to authenticated;
grant insert (
    daycare_id,
    student_id,
    batch_id,
    starts_on,
    ends_on
)
    on table public.student_batch_placements to authenticated;
grant update (ends_on)
    on table public.student_batch_placements to authenticated;

create policy students_select_admin
    on public.students
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = students.daycare_id
        )
    );

create policy students_select_superadmin
    on public.students
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'SuperAdmin'
              and p.daycare_id is null
        )
    );

create policy students_select_own
    on public.students
    for select
    to authenticated
    using (
        profile_id = (select auth.uid())
        and exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Student'
              and p.daycare_id = students.daycare_id
        )
    );

create policy students_insert_admin
    on public.students
    for insert
    to authenticated
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = students.daycare_id
        )
    );

create policy students_update_admin
    on public.students
    for update
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = students.daycare_id
        )
    )
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = students.daycare_id
        )
    );

create policy student_batch_placements_select_admin
    on public.student_batch_placements
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = student_batch_placements.daycare_id
        )
    );

create policy student_batch_placements_select_superadmin
    on public.student_batch_placements
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'SuperAdmin'
              and p.daycare_id is null
        )
    );

create policy student_batch_placements_select_own
    on public.student_batch_placements
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.students as s
            join public.profiles as p
              on p.id = s.profile_id
             and p.daycare_id = s.daycare_id
            where s.id = student_batch_placements.student_id
              and s.daycare_id = student_batch_placements.daycare_id
              and p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Student'
        )
    );

create policy student_batch_placements_insert_admin
    on public.student_batch_placements
    for insert
    to authenticated
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = student_batch_placements.daycare_id
        )
    );

create policy student_batch_placements_update_admin
    on public.student_batch_placements
    for update
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = student_batch_placements.daycare_id
        )
    )
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = student_batch_placements.daycare_id
        )
    );
