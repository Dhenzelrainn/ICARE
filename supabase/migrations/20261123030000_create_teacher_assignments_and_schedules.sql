create extension if not exists btree_gist with schema extensions;

create schema if not exists private;
revoke all on schema private
    from public, anon, authenticated, service_role;

create table private.teacher_schedule_write_guard (
    singleton boolean primary key default true check (singleton),
    revision bigint not null default 0
);

insert into private.teacher_schedule_write_guard (singleton, revision)
values (true, 0);

revoke all on table private.teacher_schedule_write_guard
    from public, anon, authenticated, service_role;

create function private.serialize_timetable_mutation()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
begin
    -- The changed row makes concurrent checks observe each other or abort under
    -- stronger isolation, unlike a lock that does not advance the row version.
    update private.teacher_schedule_write_guard
    set revision = revision + 1
    where singleton;

    if not found then
        raise exception 'Timetable write guard is missing'
            using errcode = '55000';
    end if;

    return new;
end;
$function$;

revoke all on function private.serialize_timetable_mutation()
    from public, anon, authenticated, service_role;

create table public.teacher_batch_assignments (
    id uuid primary key default gen_random_uuid(),
    daycare_id uuid not null,
    teacher_profile_id uuid not null,
    profile_role text generated always as ('Teacher'::text) stored not null,
    batch_id uuid not null,
    starts_on date not null,
    ends_on date not null,
    created_at timestamptz not null default now(),
    constraint teacher_batch_assignments_date_range_check
        check (
            isfinite(starts_on)
            and isfinite(ends_on)
            and starts_on <= ends_on
        ),
    constraint teacher_batch_assignments_id_daycare_unique
        unique (id, daycare_id),
    constraint teacher_batch_assignments_teacher_daycare_role_fkey
        foreign key (teacher_profile_id, daycare_id, profile_role)
        references public.profiles (id, daycare_id, role)
        on delete restrict,
    constraint teacher_batch_assignments_batch_daycare_fkey
        foreign key (batch_id, daycare_id)
        references public.batches (id, daycare_id)
        on delete restrict,
    constraint teacher_batch_assignments_no_overlapping_pair
        exclude using gist (
            teacher_profile_id with =,
            batch_id with =,
            daterange(starts_on, ends_on, '[]') with &&
        )
);

create table public.batch_schedule_slots (
    id uuid primary key default gen_random_uuid(),
    daycare_id uuid not null,
    batch_id uuid not null,
    weekday smallint not null,
    starts_at time without time zone not null,
    ends_at time without time zone not null,
    starts_on date not null,
    ends_on date not null,
    created_at timestamptz not null default now(),
    constraint batch_schedule_slots_weekday_check
        check (weekday between 1 and 7),
    constraint batch_schedule_slots_time_range_check
        check (starts_at < ends_at),
    constraint batch_schedule_slots_date_range_check
        check (
            isfinite(starts_on)
            and isfinite(ends_on)
            and starts_on <= ends_on
        ),
    constraint batch_schedule_slots_id_daycare_unique
        unique (id, daycare_id),
    constraint batch_schedule_slots_batch_daycare_fkey
        foreign key (batch_id, daycare_id)
        references public.batches (id, daycare_id)
        on delete restrict,
    constraint batch_schedule_slots_no_overlapping_batch_slot
        exclude using gist (
            batch_id with =,
            weekday with =,
            daterange(starts_on, ends_on, '[]') with &&,
            numrange(
                extract(epoch from starts_at),
                extract(epoch from ends_at),
                '[)'
            ) with &&
        )
);

create index teacher_batch_assignments_daycare_batch_idx
    on public.teacher_batch_assignments (daycare_id, batch_id);

create index teacher_batch_assignments_teacher_period_idx
    on public.teacher_batch_assignments (
        teacher_profile_id,
        starts_on,
        ends_on
    );

create index batch_schedule_slots_daycare_batch_idx
    on public.batch_schedule_slots (daycare_id, batch_id);

create function private.validate_teacher_batch_assignment()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_school_year_starts_on date;
    v_school_year_ends_on date;
    v_batch_archived_at timestamptz;
    v_section_archived_at timestamptz;
    v_school_year_archived_at timestamptz;
begin
    select
        school_years.starts_on,
        school_years.ends_on,
        batches.archived_at,
        sections.archived_at,
        school_years.archived_at
    into
        v_school_year_starts_on,
        v_school_year_ends_on,
        v_batch_archived_at,
        v_section_archived_at,
        v_school_year_archived_at
    from public.batches
    join public.sections
      on sections.id = batches.section_id
     and sections.daycare_id = batches.daycare_id
    join public.school_years
      on school_years.id = sections.school_year_id
     and school_years.daycare_id = sections.daycare_id
    where batches.id = new.batch_id
      and batches.daycare_id = new.daycare_id;

    if not found then
        raise exception 'Assignment batch does not exist in this daycare'
            using errcode = '23503',
                  constraint = 'teacher_batch_assignments_batch_daycare_fkey';
    end if;

    if new.starts_on < v_school_year_starts_on
       or new.ends_on > v_school_year_ends_on then
        raise exception 'Assignment dates must fit within the school year'
            using errcode = '23514',
                  constraint = 'teacher_batch_assignments_school_year_check';
    end if;

    if tg_op = 'INSERT' then
        if v_batch_archived_at is not null
           or v_section_archived_at is not null
           or v_school_year_archived_at is not null then
            raise exception 'Cannot create an assignment on archived school structure'
                using errcode = '55000';
        end if;

        if exists (
            select 1
            from public.profiles
            where id = new.teacher_profile_id
              and daycare_id = new.daycare_id
              and role = 'Teacher'
              and status <> 'active'
        ) then
            raise exception 'Cannot assign an inactive Teacher'
                using errcode = '55000';
        end if;
    else
        if new.id is distinct from old.id
           or new.daycare_id is distinct from old.daycare_id
           or new.teacher_profile_id is distinct from old.teacher_profile_id
           or new.batch_id is distinct from old.batch_id
           or new.starts_on is distinct from old.starts_on then
            raise exception 'Assignment identity and start date are immutable'
                using errcode = '42501';
        end if;

        if new.ends_on > old.ends_on then
            raise exception 'Assignment history can only be shortened'
                using errcode = '23514',
                      constraint = 'teacher_batch_assignments_date_range_check';
        end if;
    end if;

    return new;
end;
$function$;

revoke all on function private.validate_teacher_batch_assignment()
    from public, anon, authenticated, service_role;

create function private.validate_batch_schedule_slot()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_school_year_starts_on date;
    v_school_year_ends_on date;
    v_batch_archived_at timestamptz;
    v_section_archived_at timestamptz;
    v_school_year_archived_at timestamptz;
begin
    select
        school_years.starts_on,
        school_years.ends_on,
        batches.archived_at,
        sections.archived_at,
        school_years.archived_at
    into
        v_school_year_starts_on,
        v_school_year_ends_on,
        v_batch_archived_at,
        v_section_archived_at,
        v_school_year_archived_at
    from public.batches
    join public.sections
      on sections.id = batches.section_id
     and sections.daycare_id = batches.daycare_id
    join public.school_years
      on school_years.id = sections.school_year_id
     and school_years.daycare_id = sections.daycare_id
    where batches.id = new.batch_id
      and batches.daycare_id = new.daycare_id;

    if not found then
        raise exception 'Schedule batch does not exist in this daycare'
            using errcode = '23503',
                  constraint = 'batch_schedule_slots_batch_daycare_fkey';
    end if;

    if new.starts_on < v_school_year_starts_on
       or new.ends_on > v_school_year_ends_on then
        raise exception 'Schedule dates must fit within the school year'
            using errcode = '23514',
                  constraint = 'batch_schedule_slots_school_year_check';
    end if;

    if tg_op = 'INSERT' then
        if v_batch_archived_at is not null
           or v_section_archived_at is not null
           or v_school_year_archived_at is not null then
            raise exception 'Cannot create a schedule on archived school structure'
                using errcode = '55000';
        end if;
    else
        if new.id is distinct from old.id
           or new.daycare_id is distinct from old.daycare_id
           or new.batch_id is distinct from old.batch_id
           or new.weekday is distinct from old.weekday
           or new.starts_at is distinct from old.starts_at
           or new.ends_at is distinct from old.ends_at
           or new.starts_on is distinct from old.starts_on then
            raise exception 'Schedule identity and start values are immutable'
                using errcode = '42501';
        end if;

        if new.ends_on > old.ends_on then
            raise exception 'Schedule history can only be shortened'
                using errcode = '23514',
                      constraint = 'batch_schedule_slots_date_range_check';
        end if;
    end if;

    return new;
end;
$function$;

revoke all on function private.validate_batch_schedule_slot()
    from public, anon, authenticated, service_role;

create function private.validate_new_placement_batch()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
begin
    if exists (
        select 1
        from public.batches
        join public.sections
          on sections.id = batches.section_id
         and sections.daycare_id = batches.daycare_id
        join public.school_years
          on school_years.id = sections.school_year_id
         and school_years.daycare_id = sections.daycare_id
        where batches.id = new.batch_id
          and batches.daycare_id = new.daycare_id
          and (
              batches.archived_at is not null
              or sections.archived_at is not null
              or school_years.archived_at is not null
          )
    ) then
        raise exception 'Cannot create a placement on archived school structure'
            using errcode = '55000';
    end if;

    return new;
end;
$function$;

revoke all on function private.validate_new_placement_batch()
    from public, anon, authenticated, service_role;

create function private.teacher_schedule_conflict_exists(
    p_assignment_id uuid,
    p_schedule_slot_id uuid
)
returns boolean
language sql
security definer
set search_path = ''
as $function$
    with candidate_conflicts as (
        select
            schedule_slot.weekday,
            greatest(
                assignment.starts_on,
                schedule_slot.starts_on,
                other_assignment.starts_on,
                other_schedule_slot.starts_on
            ) as conflict_starts_on,
            least(
                assignment.ends_on,
                schedule_slot.ends_on,
                other_assignment.ends_on,
                other_schedule_slot.ends_on
            ) as conflict_ends_on
        from public.teacher_batch_assignments as assignment
        join public.batch_schedule_slots as schedule_slot
          on schedule_slot.batch_id = assignment.batch_id
         and schedule_slot.daycare_id = assignment.daycare_id
        join public.teacher_batch_assignments as other_assignment
          on other_assignment.teacher_profile_id = assignment.teacher_profile_id
         and other_assignment.daycare_id = assignment.daycare_id
         and other_assignment.batch_id <> assignment.batch_id
         and other_assignment.id <> assignment.id
        join public.batch_schedule_slots as other_schedule_slot
          on other_schedule_slot.batch_id = other_assignment.batch_id
         and other_schedule_slot.daycare_id = other_assignment.daycare_id
         and other_schedule_slot.weekday = schedule_slot.weekday
         and schedule_slot.starts_at < other_schedule_slot.ends_at
         and other_schedule_slot.starts_at < schedule_slot.ends_at
        where (p_assignment_id is null or assignment.id = p_assignment_id)
          and (p_schedule_slot_id is null or schedule_slot.id = p_schedule_slot_id)
    )
    select exists (
        select 1
        from candidate_conflicts
        where conflict_starts_on <= conflict_ends_on
          and conflict_starts_on
              + (
                  (
                      weekday
                      - extract(isodow from conflict_starts_on)::integer
                      + 7
                  ) % 7
              ) <= conflict_ends_on
    );
$function$;

revoke all on function private.teacher_schedule_conflict_exists(uuid, uuid)
    from public, anon, authenticated, service_role;

create function private.reject_teacher_schedule_conflict()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_assignment_id uuid;
    v_schedule_slot_id uuid;
begin
    if tg_table_name = 'teacher_batch_assignments' then
        v_assignment_id := new.id;
    else
        v_schedule_slot_id := new.id;
    end if;

    if private.teacher_schedule_conflict_exists(
        v_assignment_id,
        v_schedule_slot_id
    ) then
        raise exception 'Teacher has overlapping recurring batch schedules'
            using errcode = '23P01',
                  constraint = 'teacher_schedule_no_overlap';
    end if;

    return null;
end;
$function$;

revoke all on function private.reject_teacher_schedule_conflict()
    from public, anon, authenticated, service_role;

create function private.validate_school_year_timetable_bounds()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
begin
    if new.starts_on is not distinct from old.starts_on
       and new.ends_on is not distinct from old.ends_on then
        return null;
    end if;

    if exists (
        select 1
        from public.sections
        join public.batches
          on batches.section_id = sections.id
         and batches.daycare_id = sections.daycare_id
        join public.batch_schedule_slots
          on batch_schedule_slots.batch_id = batches.id
         and batch_schedule_slots.daycare_id = batches.daycare_id
        where sections.school_year_id = new.id
          and sections.daycare_id = new.daycare_id
          and (
              batch_schedule_slots.starts_on < new.starts_on
              or batch_schedule_slots.ends_on > new.ends_on
          )
    ) or exists (
        select 1
        from public.sections
        join public.batches
          on batches.section_id = sections.id
         and batches.daycare_id = sections.daycare_id
        join public.teacher_batch_assignments
          on teacher_batch_assignments.batch_id = batches.id
         and teacher_batch_assignments.daycare_id = batches.daycare_id
        where sections.school_year_id = new.id
          and sections.daycare_id = new.daycare_id
          and (
              teacher_batch_assignments.starts_on < new.starts_on
              or teacher_batch_assignments.ends_on > new.ends_on
          )
    ) then
        raise exception 'School year dates cannot exclude schedule or assignment history'
            using errcode = '23514',
                  constraint = 'school_year_timetable_bounds_check';
    end if;

    return null;
end;
$function$;

revoke all on function private.validate_school_year_timetable_bounds()
    from public, anon, authenticated, service_role;

create trigger a_serialize_teacher_batch_assignment
    before insert or update on public.teacher_batch_assignments
    for each row
    execute function private.serialize_timetable_mutation();

create trigger b_validate_teacher_batch_assignment
    before insert or update on public.teacher_batch_assignments
    for each row
    execute function private.validate_teacher_batch_assignment();

create trigger c_reject_teacher_assignment_schedule_conflict
    after insert or update on public.teacher_batch_assignments
    for each row
    execute function private.reject_teacher_schedule_conflict();

create trigger a_serialize_batch_schedule_slot
    before insert or update on public.batch_schedule_slots
    for each row
    execute function private.serialize_timetable_mutation();

create trigger b_validate_batch_schedule_slot
    before insert or update on public.batch_schedule_slots
    for each row
    execute function private.validate_batch_schedule_slot();

create trigger c_reject_batch_schedule_conflict
    after insert or update on public.batch_schedule_slots
    for each row
    execute function private.reject_teacher_schedule_conflict();

create trigger a_serialize_student_placement_insert
    before insert on public.student_batch_placements
    for each row
    execute function private.serialize_timetable_mutation();

create trigger b_validate_student_placement_batch
    before insert on public.student_batch_placements
    for each row
    execute function private.validate_new_placement_batch();

create trigger a_serialize_school_year_timetable_update
    before update of starts_on, ends_on, archived_at
    on public.school_years
    for each row
    execute function private.serialize_timetable_mutation();

create trigger b_validate_school_year_timetable_bounds
    after update of starts_on, ends_on
    on public.school_years
    for each row
    execute function private.validate_school_year_timetable_bounds();

create trigger a_serialize_section_archive_update
    before update of archived_at on public.sections
    for each row
    execute function private.serialize_timetable_mutation();

create trigger a_serialize_batch_archive_update
    before update of archived_at on public.batches
    for each row
    execute function private.serialize_timetable_mutation();

alter table public.teacher_batch_assignments enable row level security;
alter table public.batch_schedule_slots enable row level security;

revoke all on table public.teacher_batch_assignments
    from public, anon, authenticated, service_role;
revoke all on table public.batch_schedule_slots
    from public, anon, authenticated, service_role;

grant select on table public.teacher_batch_assignments to authenticated;
grant insert (
    daycare_id,
    teacher_profile_id,
    batch_id,
    starts_on,
    ends_on
)
    on table public.teacher_batch_assignments to authenticated;
grant update (ends_on)
    on table public.teacher_batch_assignments to authenticated;

grant select on table public.batch_schedule_slots to authenticated;
grant insert (
    daycare_id,
    batch_id,
    weekday,
    starts_at,
    ends_at,
    starts_on,
    ends_on
)
    on table public.batch_schedule_slots to authenticated;
grant update (ends_on)
    on table public.batch_schedule_slots to authenticated;

create policy teacher_batch_assignments_select_admin
    on public.teacher_batch_assignments
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = teacher_batch_assignments.daycare_id
        )
    );

create policy teacher_batch_assignments_select_superadmin
    on public.teacher_batch_assignments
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

create policy teacher_batch_assignments_select_own
    on public.teacher_batch_assignments
    for select
    to authenticated
    using (
        teacher_profile_id = (select auth.uid())
        and exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Teacher'
              and p.daycare_id = teacher_batch_assignments.daycare_id
        )
    );

create policy teacher_batch_assignments_insert_admin
    on public.teacher_batch_assignments
    for insert
    to authenticated
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = teacher_batch_assignments.daycare_id
        )
    );

create policy teacher_batch_assignments_update_admin
    on public.teacher_batch_assignments
    for update
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = teacher_batch_assignments.daycare_id
        )
    )
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = teacher_batch_assignments.daycare_id
        )
    );

create policy batch_schedule_slots_select_admin
    on public.batch_schedule_slots
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = batch_schedule_slots.daycare_id
        )
    );

create policy batch_schedule_slots_select_superadmin
    on public.batch_schedule_slots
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

create policy batch_schedule_slots_select_assigned_teacher
    on public.batch_schedule_slots
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.teacher_batch_assignments as a
            join public.profiles as p
              on p.id = a.teacher_profile_id
             and p.daycare_id = a.daycare_id
            where a.teacher_profile_id = (select auth.uid())
              and a.daycare_id = batch_schedule_slots.daycare_id
              and a.batch_id = batch_schedule_slots.batch_id
              and a.starts_on <= batch_schedule_slots.ends_on
              and a.ends_on >= batch_schedule_slots.starts_on
              and p.status = 'active'
              and p.role = 'Teacher'
        )
    );

create policy batch_schedule_slots_insert_admin
    on public.batch_schedule_slots
    for insert
    to authenticated
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = batch_schedule_slots.daycare_id
        )
    );

create policy batch_schedule_slots_update_admin
    on public.batch_schedule_slots
    for update
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = batch_schedule_slots.daycare_id
        )
    )
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = batch_schedule_slots.daycare_id
        )
    );

create policy school_years_select_superadmin
    on public.school_years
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

create policy sections_select_superadmin
    on public.sections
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

create policy batches_select_superadmin
    on public.batches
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

create policy batches_select_assigned_teacher
    on public.batches
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.teacher_batch_assignments as a
            join public.profiles as p
              on p.id = a.teacher_profile_id
             and p.daycare_id = a.daycare_id
            where a.teacher_profile_id = (select auth.uid())
              and a.daycare_id = batches.daycare_id
              and a.batch_id = batches.id
              and p.status = 'active'
              and p.role = 'Teacher'
        )
    );
