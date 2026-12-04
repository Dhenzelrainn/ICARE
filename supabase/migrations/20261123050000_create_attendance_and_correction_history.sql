alter table public.daycares
    add column timezone_name text;

do $block$
begin
    if exists (select 1 from public.daycares) then
        raise exception
            'A populated daycares table needs an explicit timezone backfill migration before attendance can be added';
    end if;
end;
$block$;

alter table public.daycares
    alter column timezone_name set not null,
    add constraint daycares_timezone_name_nonblank_check
        check (
            timezone_name !~ '^[[:space:]]*$'
            and timezone_name = btrim(timezone_name)
        );

create function private.validate_daycare_timezone_name()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
begin
    if not exists (
        select 1
        from pg_catalog.pg_timezone_names
        where name = new.timezone_name
    ) then
        raise exception 'Daycare timezone_name must be a recognized timezone'
            using errcode = '22023',
                  constraint = 'daycares_timezone_name_nonblank_check';
    end if;

    return new;
end;
$function$;

revoke all on function private.validate_daycare_timezone_name()
    from public, anon, authenticated, service_role;

create trigger b_validate_daycare_timezone_name
    before insert or update of timezone_name on public.daycares
    for each row
    execute function private.validate_daycare_timezone_name();

create trigger a_serialize_daycare_timezone_update
    before update of timezone_name on public.daycares
    for each statement
    execute function private.serialize_timetable_statement_mutation();

create trigger a_serialize_student_placement_update
    before update on public.student_batch_placements
    for each statement
    execute function private.serialize_timetable_statement_mutation();

create table public.attendance_records (
    id uuid primary key default gen_random_uuid(),
    daycare_id uuid not null,
    placement_id uuid not null,
    attendance_date date not null,
    status text not null,
    recorded_by uuid not null,
    recorded_by_role text generated always as ('Teacher'::text) stored not null,
    recorded_at timestamptz not null default now(),
    constraint attendance_records_date_finite_check
        check (isfinite(attendance_date)),
    constraint attendance_records_status_check
        check (status in ('Present', 'Absent')),
    constraint attendance_records_id_daycare_unique
        unique (id, daycare_id),
    constraint attendance_records_placement_date_unique
        unique (placement_id, attendance_date),
    constraint attendance_records_placement_daycare_fkey
        foreign key (placement_id, daycare_id)
        references public.student_batch_placements (id, daycare_id)
        on delete restrict,
    constraint attendance_records_recorder_daycare_role_fkey
        foreign key (recorded_by, daycare_id, recorded_by_role)
        references public.profiles (id, daycare_id, role)
        on delete restrict
);

create index attendance_records_daycare_date_idx
    on public.attendance_records (daycare_id, attendance_date);

create table public.attendance_correction_history (
    id uuid primary key default gen_random_uuid(),
    attendance_id uuid not null,
    daycare_id uuid not null,
    old_status text not null,
    new_status text not null,
    changed_by uuid not null,
    changed_by_role text generated always as ('Teacher'::text) stored not null,
    changed_at timestamptz not null default now(),
    constraint attendance_correction_history_status_check
        check (
            old_status in ('Present', 'Absent')
            and new_status in ('Present', 'Absent')
            and old_status <> new_status
        ),
    constraint attendance_correction_history_record_daycare_fkey
        foreign key (attendance_id, daycare_id)
        references public.attendance_records (id, daycare_id)
        on delete restrict,
    constraint attendance_correction_history_actor_daycare_role_fkey
        foreign key (changed_by, daycare_id, changed_by_role)
        references public.profiles (id, daycare_id, role)
        on delete restrict
);

create index attendance_correction_history_attendance_idx
    on public.attendance_correction_history (
        attendance_id,
        changed_at,
        id
    );

create function private.validate_attendance_record()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_actor_id uuid := auth.uid();
    v_timezone_name text;
    v_local_today date;
    v_placement_starts_on date;
    v_placement_ends_on date;
    v_batch_id uuid;
    v_batch_archived_at timestamptz;
    v_section_archived_at timestamptz;
    v_school_year_archived_at timestamptz;
    v_actor_role text;
    v_actor_status text;
    v_actor_daycare_id uuid;
begin
    select
        daycares.timezone_name,
        placements.starts_on,
        placements.ends_on,
        placements.batch_id,
        batches.archived_at,
        sections.archived_at,
        school_years.archived_at
    into
        v_timezone_name,
        v_placement_starts_on,
        v_placement_ends_on,
        v_batch_id,
        v_batch_archived_at,
        v_section_archived_at,
        v_school_year_archived_at
    from public.daycares
    join public.student_batch_placements as placements
      on placements.daycare_id = daycares.id
     and placements.id = new.placement_id
    join public.batches
      on batches.id = placements.batch_id
     and batches.daycare_id = placements.daycare_id
    join public.sections
      on sections.id = batches.section_id
     and sections.daycare_id = batches.daycare_id
    join public.school_years
      on school_years.id = sections.school_year_id
     and school_years.daycare_id = sections.daycare_id
    where daycares.id = new.daycare_id;

    if not found then
        raise exception 'Attendance placement does not exist in this daycare'
            using errcode = '23503',
                  constraint = 'attendance_records_placement_daycare_fkey';
    end if;

    if not isfinite(new.attendance_date)
       or new.attendance_date < v_placement_starts_on
       or (
           v_placement_ends_on is not null
           and new.attendance_date > v_placement_ends_on
       ) then
        raise exception 'Attendance date must fall within the placement period'
            using errcode = '23514',
                  constraint = 'attendance_records_placement_date_check';
    end if;

    if v_batch_archived_at is not null
       or v_section_archived_at is not null
       or v_school_year_archived_at is not null then
        raise exception 'Attendance writes are blocked for archived school structure'
            using errcode = '55000';
    end if;

    if v_actor_id is null then
        raise exception 'Attendance requires an authenticated Teacher'
            using errcode = '42501';
    end if;

    select profiles.role, profiles.status, profiles.daycare_id
    into v_actor_role, v_actor_status, v_actor_daycare_id
    from public.profiles
    where profiles.id = v_actor_id
    for share;

    if not found
       or v_actor_role <> 'Teacher'
       or v_actor_status <> 'active'
       or v_actor_daycare_id <> new.daycare_id then
        raise exception 'Attendance requires an active Teacher in this daycare'
            using errcode = '42501';
    end if;

    v_local_today := (clock_timestamp() at time zone v_timezone_name)::date;

    if not exists (
        select 1
        from public.teacher_batch_assignments as assignments
        where assignments.teacher_profile_id = v_actor_id
          and assignments.daycare_id = new.daycare_id
          and assignments.batch_id = v_batch_id
          and assignments.starts_on <= v_local_today
          and assignments.ends_on >= v_local_today
          and assignments.starts_on <= new.attendance_date
          and assignments.ends_on >= new.attendance_date
    ) then
        raise exception
            'Attendance requires a current assignment covering today and the attendance date'
            using errcode = '42501';
    end if;

    if tg_op = 'INSERT' then
        new.recorded_by := v_actor_id;
        new.recorded_at := clock_timestamp();
    else
        if new.id is distinct from old.id
           or new.daycare_id is distinct from old.daycare_id
           or new.placement_id is distinct from old.placement_id
           or new.attendance_date is distinct from old.attendance_date
           or new.recorded_by is distinct from old.recorded_by
           or new.recorded_at is distinct from old.recorded_at then
            raise exception 'Attendance identity and recording metadata are immutable'
                using errcode = '42501';
        end if;

        new.recorded_by := old.recorded_by;
        new.recorded_at := old.recorded_at;
    end if;

    return new;
end;
$function$;

revoke all on function private.validate_attendance_record()
    from public, anon, authenticated, service_role;

create function private.record_attendance_correction()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
begin
    if old.status is distinct from new.status then
        insert into public.attendance_correction_history (
            attendance_id,
            daycare_id,
            old_status,
            new_status,
            changed_by,
            changed_at
        )
        values (
            new.id,
            new.daycare_id,
            old.status,
            new.status,
            auth.uid(),
            clock_timestamp()
        );
    end if;

    return new;
end;
$function$;

revoke all on function private.record_attendance_correction()
    from public, anon, authenticated, service_role;

create function private.reject_attendance_correction_history_mutation()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
begin
    raise exception 'Attendance correction history is immutable'
        using errcode = '55000';
end;
$function$;

revoke all on function private.reject_attendance_correction_history_mutation()
    from public, anon, authenticated, service_role;

create trigger a_serialize_attendance_record
    before insert or update on public.attendance_records
    for each statement
    execute function private.serialize_timetable_statement_mutation();

create trigger b_validate_attendance_record
    before insert or update on public.attendance_records
    for each row
    execute function private.validate_attendance_record();

create trigger c_audit_attendance_correction
    after update on public.attendance_records
    for each row
    execute function private.record_attendance_correction();

create trigger attendance_correction_history_immutable
    before update or delete on public.attendance_correction_history
    for each row
    execute function private.reject_attendance_correction_history_mutation();

alter table public.attendance_records enable row level security;
alter table public.attendance_correction_history enable row level security;

revoke all on table public.attendance_records
    from public, anon, authenticated, service_role;
revoke all on table public.attendance_correction_history
    from public, anon, authenticated, service_role;

grant select on table public.attendance_records to authenticated;
grant insert (
    daycare_id,
    placement_id,
    attendance_date,
    status
)
    on table public.attendance_records to authenticated;
grant update (status)
    on table public.attendance_records to authenticated;
grant select on table public.attendance_correction_history to authenticated;

create policy attendance_records_select_admin
    on public.attendance_records
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Admin'
              and p.daycare_id = attendance_records.daycare_id
        )
    );

create policy attendance_records_select_superadmin
    on public.attendance_records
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

create policy attendance_records_select_assigned_teacher
    on public.attendance_records
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.student_batch_placements as placements
            join public.teacher_batch_assignments as assignments
              on assignments.batch_id = placements.batch_id
             and assignments.daycare_id = placements.daycare_id
            join public.profiles as p
              on p.id = assignments.teacher_profile_id
             and p.daycare_id = assignments.daycare_id
            where placements.id = attendance_records.placement_id
              and placements.daycare_id = attendance_records.daycare_id
              and assignments.teacher_profile_id = (select auth.uid())
              and assignments.starts_on <= attendance_records.attendance_date
              and assignments.ends_on >= attendance_records.attendance_date
              and p.status = 'active'
              and p.role = 'Teacher'
        )
    );

create policy attendance_records_insert_assigned_teacher
    on public.attendance_records
    for insert
    to authenticated
    with check (
        exists (
            select 1
            from public.daycares as d
            join public.profiles as p
              on p.id = (select auth.uid())
             and p.daycare_id = d.id
            join public.student_batch_placements as placements
              on placements.id = attendance_records.placement_id
             and placements.daycare_id = d.id
            join public.teacher_batch_assignments as assignments
              on assignments.batch_id = placements.batch_id
             and assignments.daycare_id = placements.daycare_id
            where d.id = attendance_records.daycare_id
              and p.status = 'active'
              and p.role = 'Teacher'
              and assignments.teacher_profile_id = p.id
              and assignments.starts_on <= attendance_records.attendance_date
              and assignments.ends_on >= attendance_records.attendance_date
              and assignments.starts_on
                  <= (clock_timestamp() at time zone d.timezone_name)::date
              and assignments.ends_on
                  >= (clock_timestamp() at time zone d.timezone_name)::date
        )
    );

create policy attendance_records_update_assigned_teacher
    on public.attendance_records
    for update
    to authenticated
    using (
        exists (
            select 1
            from public.daycares as d
            join public.profiles as p
              on p.id = (select auth.uid())
             and p.daycare_id = d.id
            join public.student_batch_placements as placements
              on placements.id = attendance_records.placement_id
             and placements.daycare_id = d.id
            join public.teacher_batch_assignments as assignments
              on assignments.batch_id = placements.batch_id
             and assignments.daycare_id = placements.daycare_id
            where d.id = attendance_records.daycare_id
              and p.status = 'active'
              and p.role = 'Teacher'
              and assignments.teacher_profile_id = p.id
              and assignments.starts_on <= attendance_records.attendance_date
              and assignments.ends_on >= attendance_records.attendance_date
              and assignments.starts_on
                  <= (clock_timestamp() at time zone d.timezone_name)::date
              and assignments.ends_on
                  >= (clock_timestamp() at time zone d.timezone_name)::date
        )
    )
    with check (
        exists (
            select 1
            from public.daycares as d
            join public.profiles as p
              on p.id = (select auth.uid())
             and p.daycare_id = d.id
            join public.student_batch_placements as placements
              on placements.id = attendance_records.placement_id
             and placements.daycare_id = d.id
            join public.teacher_batch_assignments as assignments
              on assignments.batch_id = placements.batch_id
             and assignments.daycare_id = placements.daycare_id
            where d.id = attendance_records.daycare_id
              and p.status = 'active'
              and p.role = 'Teacher'
              and assignments.teacher_profile_id = p.id
              and assignments.starts_on <= attendance_records.attendance_date
              and assignments.ends_on >= attendance_records.attendance_date
              and assignments.starts_on
                  <= (clock_timestamp() at time zone d.timezone_name)::date
              and assignments.ends_on
                  >= (clock_timestamp() at time zone d.timezone_name)::date
        )
    );

create policy attendance_correction_history_select_authorized
    on public.attendance_correction_history
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.attendance_records as attendance
            where attendance.id = attendance_correction_history.attendance_id
              and attendance.daycare_id = attendance_correction_history.daycare_id
        )
    );

create policy student_batch_placements_select_assigned_teacher
    on public.student_batch_placements
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.teacher_batch_assignments as assignments
            join public.profiles as p
              on p.id = assignments.teacher_profile_id
             and p.daycare_id = assignments.daycare_id
            where assignments.teacher_profile_id = (select auth.uid())
              and assignments.daycare_id = student_batch_placements.daycare_id
              and assignments.batch_id = student_batch_placements.batch_id
              and assignments.starts_on <= coalesce(
                  student_batch_placements.ends_on,
                  'infinity'::date
              )
              and assignments.ends_on >= student_batch_placements.starts_on
              and p.status = 'active'
              and p.role = 'Teacher'
        )
    );
