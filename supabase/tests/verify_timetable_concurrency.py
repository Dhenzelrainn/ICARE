import re
import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "supabase" / "config.toml"
PROJECT_ID = re.search(
    r'^\s*project_id\s*=\s*"([^"]+)"',
    CONFIG.read_text(encoding="utf-8"),
    re.MULTILINE,
).group(1)
CONTAINER = f"supabase_db_{PROJECT_ID}"
SLEEP_SECONDS = 3


def run_psql(sql, *, check=True, timeout=20):
    result = subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            CONTAINER,
            "psql",
            "-X",
            "-A",
            "-t",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            "postgres",
        ],
        input=sql,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if check and result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return result


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run_rejection_race(name, first_sql, second_sql, expected_error, state_sql, state):
    with ThreadPoolExecutor(max_workers=1) as executor:
        first = executor.submit(run_psql, first_sql)
        time.sleep(0.25)
        started = time.monotonic()
        second = run_psql(second_sql, check=False)
        wait_seconds = time.monotonic() - started
        first_result = first.result(timeout=20)

    actual_state = run_psql(state_sql).stdout.strip()
    require(first_result.returncode == 0, f"{name}: first transaction failed")
    require(second.returncode != 0, f"{name}: conflicting transaction committed")
    require(
        expected_error in second.stderr,
        f"{name}: expected conflict was not reported: {second.stderr.strip()}",
    )
    require(wait_seconds >= 1, f"{name}: competing transaction did not wait on the guard")
    require(actual_state == state, f"{name}: unexpected final state {actual_state!r}")
    print(f"PASS {name}: conflict serialized; final state {actual_state}")


def main():
    teacher_one, teacher_two, daycare, year, section = [
        str(uuid.uuid4()) for _ in range(5)
    ]
    batch_a, batch_b, batch_c, batch_d = [
        str(uuid.uuid4()) for _ in range(4)
    ]
    student_id, placement_id = [str(uuid.uuid4()) for _ in range(2)]
    suffix = uuid.uuid4().hex
    pause_function = f"private.opencode_timetable_test_pause_{suffix[:12]}"
    pause_assignment_trigger = f"zz_opencode_timetable_pause_assignment_{suffix[:12]}"
    pause_schedule_trigger = f"zz_opencode_timetable_pause_schedule_{suffix[:12]}"
    pause_batch_trigger = f"zz_opencode_timetable_pause_batch_{suffix[:12]}"

    setup_sql = f"""
insert into auth.users (id, email) values
    ('{teacher_one}', 'timetable-one-{suffix}@example.test'),
    ('{teacher_two}', 'timetable-two-{suffix}@example.test');
insert into public.daycares (id, name, timezone_name)
values ('{daycare}', 'Timetable Concurrency Test {suffix}', 'UTC');
insert into public.profiles (id, username, role, status, daycare_id) values
    ('{teacher_one}', 'timetable-one-{suffix}', 'Teacher', 'active', '{daycare}'),
    ('{teacher_two}', 'timetable-two-{suffix}', 'Teacher', 'active', '{daycare}');
insert into public.school_years (id, daycare_id, name, starts_on, ends_on)
values ('{year}', '{daycare}', 'Timetable Test {suffix}', '2026-09-01', '2027-06-30');
insert into public.sections (id, daycare_id, school_year_id, name)
values ('{section}', '{daycare}', '{year}', 'Concurrency Test Section');
insert into public.batches (id, daycare_id, section_id, name) values
    ('{batch_a}', '{daycare}', '{section}', 'Conflict A'),
    ('{batch_b}', '{daycare}', '{section}', 'Conflict B'),
    ('{batch_c}', '{daycare}', '{section}', 'Archive Race'),
    ('{batch_d}', '{daycare}', '{section}', 'Lock Order D');
insert into public.batch_schedule_slots
    (daycare_id, batch_id, weekday, starts_at, ends_at, starts_on, ends_on)
values
    ('{daycare}', '{batch_a}', 1, '09:00', '10:00', '2026-09-01', '2027-06-30'),
    ('{daycare}', '{batch_d}', 2, '09:00', '10:00', '2026-09-01', '2027-06-30');
insert into public.teacher_batch_assignments
    (daycare_id, teacher_profile_id, batch_id, starts_on, ends_on)
values
    ('{daycare}', '{teacher_one}', '{batch_a}', '2026-09-01', '2027-06-30'),
    ('{daycare}', '{teacher_two}', '{batch_d}', '2026-09-01', '2027-06-30');
insert into public.students (id, daycare_id, first_name, last_name)
values ('{student_id}', '{daycare}', 'Concurrency', 'Student');
insert into public.student_batch_placements
    (id, daycare_id, student_id, batch_id, starts_on, ends_on)
values (
    '{placement_id}',
    '{daycare}',
    '{student_id}',
    '{batch_d}',
    '2026-09-01',
    '2027-06-30'
);

create function {pause_function}()
returns trigger
language plpgsql
set search_path = ''
as $function$
declare
    v_pause_mode text := current_setting('opencode.timetable_test_pause', true);
begin
    if v_pause_mode = 'assignment_insert'
       and tg_table_name = 'teacher_batch_assignments' then
        if tg_op = 'INSERT' and new.batch_id = '{batch_b}'::uuid then
            perform pg_catalog.pg_sleep({SLEEP_SECONDS});
        end if;
    elsif v_pause_mode = 'schedule_insert'
       and tg_table_name = 'batch_schedule_slots' then
        if tg_op = 'INSERT' and new.batch_id = '{batch_b}'::uuid then
            perform pg_catalog.pg_sleep({SLEEP_SECONDS});
        end if;
    elsif v_pause_mode = 'archive_update'
       and tg_table_name = 'batches' then
        if tg_op = 'UPDATE'
           and new.id = '{batch_c}'::uuid
           and new.archived_at is not null then
            perform pg_catalog.pg_sleep({SLEEP_SECONDS});
        end if;
    elsif v_pause_mode = 'assignment_end_update'
       and tg_table_name = 'teacher_batch_assignments' then
        if tg_op = 'UPDATE'
           and new.batch_id = '{batch_d}'::uuid
           and new.ends_on < old.ends_on then
            perform pg_catalog.pg_sleep({SLEEP_SECONDS});
        end if;
    end if;

    return new;
end;
$function$;
revoke all on function {pause_function}()
    from public, anon, authenticated, service_role;

create trigger {pause_assignment_trigger}
    before insert or update on public.teacher_batch_assignments
    for each row execute function {pause_function}();
create trigger {pause_schedule_trigger}
    before insert or update on public.batch_schedule_slots
    for each row execute function {pause_function}();
create trigger {pause_batch_trigger}
    before update of archived_at on public.batches
    for each row execute function {pause_function}();
"""

    cleanup_sql = f"""
drop trigger if exists {pause_assignment_trigger}
    on public.teacher_batch_assignments;
drop trigger if exists {pause_schedule_trigger}
    on public.batch_schedule_slots;
drop trigger if exists {pause_batch_trigger}
    on public.batches;
drop function if exists {pause_function}();
delete from public.teacher_batch_assignments where daycare_id = '{daycare}';
delete from public.batch_schedule_slots where daycare_id = '{daycare}';
delete from public.attendance_correction_history where daycare_id = '{daycare}';
delete from public.attendance_records where daycare_id = '{daycare}';
delete from public.student_batch_placements where daycare_id = '{daycare}';
delete from public.students where daycare_id = '{daycare}';
delete from public.batches where daycare_id = '{daycare}';
delete from public.sections where daycare_id = '{daycare}';
delete from public.school_years where daycare_id = '{daycare}';
delete from public.profiles where daycare_id = '{daycare}';
delete from public.daycares where id = '{daycare}';
delete from auth.users where id in ('{teacher_one}', '{teacher_two}');
"""

    try:
        run_psql(setup_sql)

        run_rejection_race(
            "assignment then conflicting schedule",
            f"""
begin isolation level read committed;
set local opencode.timetable_test_pause = 'assignment_insert';
insert into public.teacher_batch_assignments
    (daycare_id, teacher_profile_id, batch_id, starts_on, ends_on)
values ('{daycare}', '{teacher_one}', '{batch_b}', '2026-09-01', '2027-06-30');
commit;
""",
            f"""
begin isolation level read committed;
insert into public.batch_schedule_slots
    (daycare_id, batch_id, weekday, starts_at, ends_at, starts_on, ends_on)
values ('{daycare}', '{batch_b}', 1, '09:30', '10:30', '2026-09-01', '2027-06-30');
commit;
""",
            "Teacher has overlapping recurring batch schedules",
            f"""
select (select count(*) from public.teacher_batch_assignments where batch_id = '{batch_b}')
    || ',' ||
       (select count(*) from public.batch_schedule_slots where batch_id = '{batch_b}');
""",
            "1,0",
        )

        run_psql(
            f"delete from public.teacher_batch_assignments where batch_id = '{batch_b}';"
        )
        run_rejection_race(
            "schedule then conflicting assignment",
            f"""
begin isolation level read committed;
set local opencode.timetable_test_pause = 'schedule_insert';
insert into public.batch_schedule_slots
    (daycare_id, batch_id, weekday, starts_at, ends_at, starts_on, ends_on)
values ('{daycare}', '{batch_b}', 1, '09:30', '10:30', '2026-09-01', '2027-06-30');
commit;
""",
            f"""
begin isolation level read committed;
insert into public.teacher_batch_assignments
    (daycare_id, teacher_profile_id, batch_id, starts_on, ends_on)
values ('{daycare}', '{teacher_one}', '{batch_b}', '2026-09-01', '2027-06-30');
commit;
""",
            "Teacher has overlapping recurring batch schedules",
            f"""
select (select count(*) from public.teacher_batch_assignments where batch_id = '{batch_b}')
    || ',' ||
       (select count(*) from public.batch_schedule_slots where batch_id = '{batch_b}');
""",
            "0,1",
        )

        run_rejection_race(
            "batch archive then assignment",
            f"""
begin isolation level read committed;
set local opencode.timetable_test_pause = 'archive_update';
update public.batches set archived_at = now() where id = '{batch_c}';
commit;
""",
            f"""
begin isolation level read committed;
insert into public.teacher_batch_assignments
    (daycare_id, teacher_profile_id, batch_id, starts_on, ends_on)
values ('{daycare}', '{teacher_one}', '{batch_c}', '2026-09-01', '2027-06-30');
commit;
""",
            "Cannot create an assignment on archived school structure",
            f"""
select (select count(*) from public.teacher_batch_assignments where batch_id = '{batch_c}')
    || ',' ||
       (select (archived_at is not null)::integer from public.batches where id = '{batch_c}');
""",
            "0,1",
        )

        first_update = f"""
begin isolation level read committed;
update public.teacher_batch_assignments
set ends_on = '2027-06-29'
where teacher_profile_id = '{teacher_one}' and batch_id = '{batch_a}';
select pg_catalog.pg_sleep({SLEEP_SECONDS});
update public.batch_schedule_slots
set ends_on = '2027-06-29'
where batch_id = '{batch_d}';
commit;
"""
        second_update = f"""
begin isolation level read committed;
update public.batch_schedule_slots
set ends_on = '2027-06-28'
where batch_id = '{batch_d}';
update public.teacher_batch_assignments
set ends_on = '2027-06-28'
where teacher_profile_id = '{teacher_one}' and batch_id = '{batch_a}';
commit;
"""
        with ThreadPoolExecutor(max_workers=1) as executor:
            first = executor.submit(run_psql, first_update)
            time.sleep(0.25)
            started = time.monotonic()
            second = run_psql(second_update, check=False)
            wait_seconds = time.monotonic() - started
            first_result = first.result(timeout=20)

        require(first_result.returncode == 0, "multi-table update order: first transaction failed")
        require(second.returncode == 0, "multi-table update order deadlocked or failed")
        require(wait_seconds >= 1, "multi-table update order did not contend on the guard")
        final_dates = run_psql(
            f"""
select (select ends_on from public.teacher_batch_assignments
        where teacher_profile_id = '{teacher_one}' and batch_id = '{batch_a}')
    || ',' ||
       (select ends_on from public.batch_schedule_slots where batch_id = '{batch_d}');
"""
        ).stdout.strip()
        require(final_dates == "2027-06-28,2027-06-28", f"unexpected update state {final_dates!r}")
        print(f"PASS reversed multi-table updates: no deadlock; final dates {final_dates}")

        run_rejection_race(
            "assignment end then attendance",
            f"""
begin isolation level read committed;
set local opencode.timetable_test_pause = 'assignment_end_update';
update public.teacher_batch_assignments
set ends_on = current_date - 1
where teacher_profile_id = '{teacher_two}' and batch_id = '{batch_d}';
commit;
""",
            f"""
begin isolation level read committed;
set local role authenticated;
set local request.jwt.claim.sub = '{teacher_two}';
insert into public.attendance_records
    (daycare_id, placement_id, attendance_date, status)
values (
    '{daycare}',
    '{placement_id}',
    current_date,
    'Present'
);
commit;
""",
            "Attendance requires a current assignment",
            f"""
select (select ends_on < current_date
        from public.teacher_batch_assignments
        where teacher_profile_id = '{teacher_two}' and batch_id = '{batch_d}')
    || ',' ||
       (select count(*) from public.attendance_records
        where placement_id = '{placement_id}');
""",
            "true,0",
        )
    finally:
        cleanup = run_psql(cleanup_sql, check=False)
        if cleanup.returncode:
            print(f"Cleanup warning: {cleanup.stderr or cleanup.stdout}")


if __name__ == "__main__":
    main()
