begin;

select plan(44);

insert into auth.users (id, email)
values
    ('11111111-1111-1111-1111-111111111111', 'admin.one@example.test'),
    ('22222222-2222-2222-2222-222222222222', 'admin.two@example.test'),
    ('33333333-3333-3333-3333-333333333333', 'teacher.one@example.test'),
    ('44444444-4444-4444-4444-444444444444', 'teacher.ended@example.test'),
    ('55555555-5555-5555-5555-555555555555', 'teacher.unassigned@example.test'),
    ('66666666-6666-6666-6666-666666666666', 'teacher.inactive@example.test'),
    ('77777777-7777-7777-7777-777777777777', 'superadmin-attendance@example.test'),
    ('88888888-8888-8888-8888-888888888888', 'student.one@example.test'),
    ('99999999-9999-9999-9999-999999999999', 'teacher.other-daycare@example.test');

insert into public.daycares (id, name, timezone_name)
values
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'ICARE Daycare A', 'Asia/Manila'),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'ICARE Daycare B', 'America/Los_Angeles');

select throws_ok(
    $$
        insert into public.daycares (id, name, timezone_name)
        values (
            'cccccccc-cccc-cccc-cccc-cccccccccccc',
            'Invalid timezone',
            'Not/A_Real_Zone'
        )
    $$,
    '22023',
    null,
    'daycare timezone must be a recognized timezone name'
);

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('11111111-1111-1111-1111-111111111111', 'admin.one', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('22222222-2222-2222-2222-222222222222', 'admin.two', 'Admin', 'active', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'),
    ('33333333-3333-3333-3333-333333333333', 'teacher.one', 'Teacher', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('44444444-4444-4444-4444-444444444444', 'teacher.ended', 'Teacher', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('55555555-5555-5555-5555-555555555555', 'teacher.unassigned', 'Teacher', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('66666666-6666-6666-6666-666666666666', 'teacher.inactive', 'Teacher', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('77777777-7777-7777-7777-777777777777', 'superadmin', 'SuperAdmin', 'active', null),
    ('88888888-8888-8888-8888-888888888888', 'student.one', 'Student', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('99999999-9999-9999-9999-999999999999', 'teacher.other-daycare', 'Teacher', 'active', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb');

insert into public.school_years (id, daycare_id, name, starts_on, ends_on)
values
    (
        '10101010-1010-1010-1010-101010101010',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'Attendance Test Year A',
        timezone('Asia/Manila', clock_timestamp())::date - 365,
        timezone('Asia/Manila', clock_timestamp())::date + 365
    ),
    (
        '20202020-2020-2020-2020-202020202020',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        'Attendance Test Year B',
        timezone('America/Los_Angeles', clock_timestamp())::date - 365,
        timezone('America/Los_Angeles', clock_timestamp())::date + 365
    );

insert into public.sections (id, daycare_id, school_year_id, name)
values
    (
        '30303030-3030-3030-3030-303030303030',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '10101010-1010-1010-1010-101010101010',
        'Attendance Section A'
    ),
    (
        '40404040-4040-4040-4040-404040404040',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        '20202020-2020-2020-2020-202020202020',
        'Attendance Section B'
    );

insert into public.batches (id, daycare_id, section_id, name)
values
    (
        '50505050-5050-5050-5050-505050505050',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '30303030-3030-3030-3030-303030303030',
        'Attendance Batch A1'
    ),
    (
        '60606060-6060-6060-6060-606060606060',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '30303030-3030-3030-3030-303030303030',
        'Attendance Batch A2'
    ),
    (
        '70707070-7070-7070-7070-707070707070',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '30303030-3030-3030-3030-303030303030',
        'Attendance Batch Archived'
    ),
    (
        '80808080-8080-8080-8080-808080808080',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        '40404040-4040-4040-4040-404040404040',
        'Attendance Batch B1'
    );

insert into public.students (id, daycare_id, profile_id, first_name, last_name)
values
    (
        'a1111111-1111-1111-1111-111111111111',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '88888888-8888-8888-8888-888888888888',
        'Ava',
        'Reyes'
    ),
    (
        'a2222222-2222-2222-2222-222222222222',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        null,
        'Noah',
        'Santos'
    ),
    (
        'b1111111-1111-1111-1111-111111111111',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        null,
        'Lia',
        'Cruz'
    );

insert into public.student_batch_placements (
    id,
    daycare_id,
    student_id,
    batch_id,
    starts_on,
    ends_on
)
values
    (
        'c1111111-1111-1111-1111-111111111111',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'a1111111-1111-1111-1111-111111111111',
        '50505050-5050-5050-5050-505050505050',
        timezone('Asia/Manila', clock_timestamp())::date - 60,
        timezone('Asia/Manila', clock_timestamp())::date + 60
    ),
    (
        'c2222222-2222-2222-2222-222222222222',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'a1111111-1111-1111-1111-111111111111',
        '60606060-6060-6060-6060-606060606060',
        timezone('Asia/Manila', clock_timestamp())::date - 60,
        timezone('Asia/Manila', clock_timestamp())::date + 60
    ),
    (
        'c3333333-3333-3333-3333-333333333333',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'a2222222-2222-2222-2222-222222222222',
        '70707070-7070-7070-7070-707070707070',
        timezone('Asia/Manila', clock_timestamp())::date - 60,
        timezone('Asia/Manila', clock_timestamp())::date + 60
    ),
    (
        'c4444444-4444-4444-4444-444444444444',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        'b1111111-1111-1111-1111-111111111111',
        '80808080-8080-8080-8080-808080808080',
        timezone('America/Los_Angeles', clock_timestamp())::date - 60,
        timezone('America/Los_Angeles', clock_timestamp())::date + 60
    );

insert into public.teacher_batch_assignments (
    daycare_id,
    teacher_profile_id,
    batch_id,
    starts_on,
    ends_on
)
values
    (
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '33333333-3333-3333-3333-333333333333',
        '50505050-5050-5050-5050-505050505050',
        timezone('Asia/Manila', clock_timestamp())::date - 30,
        timezone('Asia/Manila', clock_timestamp())::date + 180
    ),
    (
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '33333333-3333-3333-3333-333333333333',
        '60606060-6060-6060-6060-606060606060',
        timezone('Asia/Manila', clock_timestamp())::date - 30,
        timezone('Asia/Manila', clock_timestamp())::date + 180
    ),
    (
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '33333333-3333-3333-3333-333333333333',
        '70707070-7070-7070-7070-707070707070',
        timezone('Asia/Manila', clock_timestamp())::date - 30,
        timezone('Asia/Manila', clock_timestamp())::date + 180
    ),
    (
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '44444444-4444-4444-4444-444444444444',
        '50505050-5050-5050-5050-505050505050',
        timezone('Asia/Manila', clock_timestamp())::date - 60,
        timezone('Asia/Manila', clock_timestamp())::date - 1
    ),
    (
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '66666666-6666-6666-6666-666666666666',
        '60606060-6060-6060-6060-606060606060',
        timezone('Asia/Manila', clock_timestamp())::date - 30,
        timezone('Asia/Manila', clock_timestamp())::date + 180
    ),
    (
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        '99999999-9999-9999-9999-999999999999',
        '80808080-8080-8080-8080-808080808080',
        timezone('America/Los_Angeles', clock_timestamp())::date - 30,
        timezone('America/Los_Angeles', clock_timestamp())::date + 180
    );

update public.profiles
set status = 'inactive'
where id = '66666666-6666-6666-6666-666666666666';

select set_config('request.jwt.claim.sub', '33333333-3333-3333-3333-333333333333', true);
insert into public.attendance_records (
    id,
    daycare_id,
    placement_id,
    attendance_date,
    status
)
values
    (
        'd1111111-1111-1111-1111-111111111111',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'c1111111-1111-1111-1111-111111111111',
        timezone('Asia/Manila', clock_timestamp())::date - 2,
        'Present'
    ),
    (
        'd2222222-2222-2222-2222-222222222222',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'c2222222-2222-2222-2222-222222222222',
        timezone('Asia/Manila', clock_timestamp())::date - 2,
        'Absent'
    ),
    (
        'd3333333-3333-3333-3333-333333333333',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'c3333333-3333-3333-3333-333333333333',
        timezone('Asia/Manila', clock_timestamp())::date - 2,
        'Present'
    );
select set_config('request.jwt.claim.sub', '99999999-9999-9999-9999-999999999999', true);
insert into public.attendance_records (
    id,
    daycare_id,
    placement_id,
    attendance_date,
    status
)
values (
    'd4444444-4444-4444-4444-444444444444',
    'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
    'c4444444-4444-4444-4444-444444444444',
    timezone('America/Los_Angeles', clock_timestamp())::date - 2,
    'Absent'
);

update public.batches
set archived_at = now()
where id = '70707070-7070-7070-7070-707070707070';

select ok(
    (
        select count(*) = 2
        from pg_class
        where oid in (
            'public.attendance_records'::regclass,
            'public.attendance_correction_history'::regclass
        )
          and relrowsecurity
    ),
    'row level security is enabled on attendance and correction history'
);
select ok(
    not has_table_privilege(
        'anon',
        'public.attendance_records',
        'select,insert,update,delete,truncate,references,trigger'
    )
    and not has_table_privilege(
        'anon',
        'public.attendance_correction_history',
        'select,insert,update,delete,truncate,references,trigger'
    ),
    'anonymous users have no attendance or correction-history grants'
);
select ok(
    has_table_privilege('authenticated', 'public.attendance_records', 'select')
    and has_column_privilege('authenticated', 'public.attendance_records', 'placement_id', 'insert')
    and has_column_privilege('authenticated', 'public.attendance_records', 'status', 'insert')
    and has_column_privilege('authenticated', 'public.attendance_records', 'status', 'update')
    and not has_column_privilege('authenticated', 'public.attendance_records', 'recorded_by', 'insert')
    and not has_column_privilege('authenticated', 'public.attendance_records', 'daycare_id', 'update')
    and not has_table_privilege('authenticated', 'public.attendance_records', 'delete')
    and has_table_privilege('authenticated', 'public.attendance_correction_history', 'select')
    and not has_table_privilege('authenticated', 'public.attendance_correction_history', 'insert,update,delete,truncate'),
    'authenticated can read attendance and change only status, while audit writes stay private'
);

set local role authenticated;
set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

select results_eq(
    $$
        select count(*)::text
        from public.attendance_records
    $$,
    array['3'],
    'an admin can read daycare attendance including archived history'
);
select is_empty(
    $$
        select id
        from public.attendance_records
        where daycare_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    $$,
    'an admin cannot read attendance from another daycare'
);
select results_eq(
    $$
        select count(*)::text
        from public.attendance_records as a
        join public.student_batch_placements as p
          on p.id = a.placement_id
         and p.daycare_id = a.daycare_id
        where p.student_id = 'a1111111-1111-1111-1111-111111111111'
          and a.attendance_date = timezone('Asia/Manila', clock_timestamp())::date - 2
    $$,
    array['2'],
    'separate placements for one student can each have attendance on the same date'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            timezone('Asia/Manila', clock_timestamp())::date - 2,
            'Present'
        )
    $$,
    '42501',
    null,
    'an admin cannot create attendance'
);
select results_eq(
    $$
        select count(*)::text
        from public.attendance_records as a
        where a.id = 'd1111111-1111-1111-1111-111111111111'
          and a.recorded_by = '33333333-3333-3333-3333-333333333333'
    $$,
    array['1'],
    'attendance records retain the authenticated Teacher who created them'
);

set local request.jwt.claim.sub = '33333333-3333-3333-3333-333333333333';

select results_eq(
    $$
        select count(*)::text
        from public.attendance_records
    $$,
    array['3'],
    'a Teacher can read records for assigned batches, including archived history'
);
select is_empty(
    $$
        select id
        from public.attendance_records
        where daycare_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    $$,
    'a Teacher cannot read another daycare attendance'
);
select results_eq(
    $$
        select count(*)::text
        from public.student_batch_placements
    $$,
    array['3'],
    'an assigned Teacher can read only placements in assigned batches'
);
select results_eq(
    $$
        select id
        from public.attendance_records
        where id = 'd3333333-3333-3333-3333-333333333333'
    $$,
    array['d3333333-3333-3333-3333-333333333333'::uuid],
    'archiving a batch preserves authorized attendance reads'
);
select results_eq(
    $$
        update public.attendance_records
        set status = 'Absent'
        where id = 'd1111111-1111-1111-1111-111111111111'
        returning status
    $$,
    array['Absent'],
    'a currently assigned Teacher can correct attendance status'
);
select results_eq(
    $$
        select old_status || ',' || new_status || ',' || changed_by::text
        from public.attendance_correction_history
        where attendance_id = 'd1111111-1111-1111-1111-111111111111'
    $$,
    array['Present,Absent,33333333-3333-3333-3333-333333333333'],
    'a correction records prior status, new status, and authenticated Teacher'
);
select results_eq(
    $$
        select count(*)::text
        from public.attendance_correction_history
        where attendance_id = 'd1111111-1111-1111-1111-111111111111'
          and changed_at is not null
    $$,
    array['1'],
    'a correction records its database timestamp'
);
update public.attendance_records
set status = 'Absent'
where id = 'd1111111-1111-1111-1111-111111111111';
select results_eq(
    $$
        select count(*)::text
        from public.attendance_correction_history
        where attendance_id = 'd1111111-1111-1111-1111-111111111111'
    $$,
    array['1'],
    'saving the existing status does not create a false correction event'
);
select throws_ok(
    $$
        update public.attendance_records
        set status = 'Present'
        where id = 'd3333333-3333-3333-3333-333333333333'
    $$,
    '55000',
    null,
    'a Teacher cannot correct attendance after its batch is archived'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c3333333-3333-3333-3333-333333333333',
            timezone('Asia/Manila', clock_timestamp())::date - 1,
            'Present'
        )
    $$,
    '55000',
    null,
    'a Teacher cannot create attendance for an archived batch'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            timezone('Asia/Manila', clock_timestamp())::date + 61,
            'Present'
        )
    $$,
    '23514',
    null,
    'attendance date must fall within the placement period'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            timezone('Asia/Manila', clock_timestamp())::date - 45,
            'Present'
        )
    $$,
    '42501',
    null,
    'attendance date must also fall within the Teacher assignment period'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            timezone('Asia/Manila', clock_timestamp())::date - 1,
            'Late'
        )
    $$,
    '23514',
    null,
    'attendance status is limited to Present or Absent'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            'infinity',
            'Present'
        )
    $$,
    '23514',
    null,
    'attendance dates must be finite'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            timezone('Asia/Manila', clock_timestamp())::date - 2,
            'Present'
        )
    $$,
    '23505',
    null,
    'one attendance row per placement and date is enforced by a unique constraint'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c4444444-4444-4444-4444-444444444444',
            timezone('Asia/Manila', clock_timestamp())::date - 1,
            'Present'
        )
    $$,
    '23503',
    null,
    'attendance cannot pair a placement with another daycare identifier'
);
set local request.jwt.claim.sub = '55555555-5555-5555-5555-555555555555';
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            timezone('Asia/Manila', clock_timestamp())::date - 1,
            'Present'
        )
    $$,
    '42501',
    null,
    'a Teacher cannot insert attendance without a current assignment'
);

set local request.jwt.claim.sub = '44444444-4444-4444-4444-444444444444';

select results_eq(
    $$
        select count(*)::text
        from public.attendance_records
        where id = 'd1111111-1111-1111-1111-111111111111'
    $$,
    array['1'],
    'an ended Teacher can read attendance dated within the assignment period'
);
select is_empty(
    $$
        update public.attendance_records
        set status = 'Present'
        where id = 'd1111111-1111-1111-1111-111111111111'
        returning id
    $$,
    'an ended Teacher cannot correct attendance'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            timezone('Asia/Manila', clock_timestamp())::date - 2,
            'Present'
        )
    $$,
    '42501',
    null,
    'an ended Teacher cannot create attendance'
);

set local request.jwt.claim.sub = '55555555-5555-5555-5555-555555555555';

select is_empty(
    $$
        select id
        from public.attendance_records
    $$,
    'an unassigned Teacher cannot read daycare attendance'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            timezone('Asia/Manila', clock_timestamp())::date - 1,
            'Present'
        )
    $$,
    '42501',
    null,
    'an unassigned Teacher cannot create attendance'
);

set local request.jwt.claim.sub = '66666666-6666-6666-6666-666666666666';

select is_empty(
    $$
        select id
        from public.attendance_records
    $$,
    'an inactive Teacher cannot read attendance despite a retained assignment'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c2222222-2222-2222-2222-222222222222',
            timezone('Asia/Manila', clock_timestamp())::date - 1,
            'Present'
        )
    $$,
    '42501',
    null,
    'an inactive Teacher cannot create attendance'
);

set local request.jwt.claim.sub = '99999999-9999-9999-9999-999999999999';

select is_empty(
    $$
        select id
        from public.attendance_records
        where daycare_id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
    $$,
    'a Teacher assigned in another daycare cannot read this daycare attendance'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            timezone('Asia/Manila', clock_timestamp())::date - 1,
            'Present'
        )
    $$,
    '42501',
    null,
    'a Teacher cannot write attendance for another daycare'
);

set local request.jwt.claim.sub = '88888888-8888-8888-8888-888888888888';

select is_empty(
    $$
        select id
        from public.attendance_records
    $$,
    'a Student cannot read attendance through the linked student profile'
);

set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

select results_eq(
    $$
        select count(*)::text
        from public.attendance_correction_history
    $$,
    array['1'],
    'an admin can inspect correction history within their daycare'
);
select is_empty(
    $$
        select id
        from public.attendance_correction_history
        where daycare_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    $$,
    'an admin cannot inspect correction history from another daycare'
);

set local request.jwt.claim.sub = '77777777-7777-7777-7777-777777777777';

select is_empty(
    $$
        select id
        from public.attendance_records
    $$,
    'SuperAdmin cannot read attendance records'
);
select is_empty(
    $$
        select attendance_id
        from public.attendance_correction_history
    $$,
    'SuperAdmin cannot read attendance correction history'
);
select throws_ok(
    $$
        insert into public.attendance_records (
            daycare_id,
            placement_id,
            attendance_date,
            status
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'c1111111-1111-1111-1111-111111111111',
            timezone('Asia/Manila', clock_timestamp())::date - 1,
            'Present'
        )
    $$,
    '42501',
    null,
    'SuperAdmin cannot create attendance'
);
select throws_ok(
    $$
        delete from public.attendance_records
        where id = 'd1111111-1111-1111-1111-111111111111'
    $$,
    '42501',
    null,
    'authenticated users cannot hard-delete attendance'
);
select throws_ok(
    $$
        delete from public.attendance_correction_history
        where attendance_id = 'd1111111-1111-1111-1111-111111111111'
    $$,
    '42501',
    null,
    'authenticated users cannot hard-delete correction history'
);
select throws_ok(
    $$
        update public.attendance_correction_history
        set new_status = 'Present'
        where attendance_id = 'd1111111-1111-1111-1111-111111111111'
    $$,
    '42501',
    null,
    'authenticated users cannot rewrite correction history'
);

select * from finish();
rollback;
