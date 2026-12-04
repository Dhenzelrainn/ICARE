drop trigger if exists a_serialize_teacher_batch_assignment
    on public.teacher_batch_assignments;
drop trigger if exists a_serialize_batch_schedule_slot
    on public.batch_schedule_slots;
drop trigger if exists a_serialize_student_placement_insert
    on public.student_batch_placements;
drop trigger if exists a_serialize_school_year_timetable_update
    on public.school_years;
drop trigger if exists a_serialize_section_archive_update
    on public.sections;
drop trigger if exists a_serialize_batch_archive_update
    on public.batches;

drop function private.serialize_timetable_mutation();

create function private.serialize_timetable_statement_mutation()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
begin
    -- One global revision row favors simple, atomic checks over cross-daycare
    -- write parallelism. The statement trigger acquires it before row locks.
    update private.teacher_schedule_write_guard
    set revision = revision + 1
    where singleton;

    if not found then
        raise exception 'Timetable write guard is missing'
            using errcode = '55000';
    end if;

    return null;
end;
$function$;

revoke all on function private.serialize_timetable_statement_mutation()
    from public, anon, authenticated, service_role;

create trigger a_serialize_teacher_batch_assignment
    before insert or update on public.teacher_batch_assignments
    for each statement
    execute function private.serialize_timetable_statement_mutation();

create trigger a_serialize_batch_schedule_slot
    before insert or update on public.batch_schedule_slots
    for each statement
    execute function private.serialize_timetable_statement_mutation();

create trigger a_serialize_student_placement_insert
    before insert on public.student_batch_placements
    for each statement
    execute function private.serialize_timetable_statement_mutation();

create trigger a_serialize_school_year_timetable_update
    before update of starts_on, ends_on, archived_at
    on public.school_years
    for each statement
    execute function private.serialize_timetable_statement_mutation();

create trigger a_serialize_section_archive_update
    before update of archived_at on public.sections
    for each statement
    execute function private.serialize_timetable_statement_mutation();

create trigger a_serialize_batch_archive_update
    before update of archived_at on public.batches
    for each statement
    execute function private.serialize_timetable_statement_mutation();
