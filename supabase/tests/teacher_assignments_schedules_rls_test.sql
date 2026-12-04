begin;

select plan(50);

insert into auth.users (id, email)
values
    ('11111111-1111-1111-1111-111111111111', 'admin.one@example.test'),
    ('22222222-2222-2222-2222-222222222222', 'admin.two@example.test'),
    ('33333333-3333-3333-3333-333333333333', 'teacher.one@example.test'),
    ('44444444-4444-4444-4444-444444444444', 'teacher.two@example.test'),
    ('55555555-5555-5555-5555-555555555555', 'teacher.unassigned@example.test'),
    ('66666666-6666-6666-6666-666666666666', 'admin.inactive@example.test'),
    ('77777777-7777-7777-7777-777777777777', 'superadmin-teacher-assignments@example.test'),
    ('88888888-8888-8888-8888-888888888888', 'student.one@example.test'),
    ('99999999-9999-9999-9999-999999999999', 'teacher.other-daycare@example.test');

insert into public.daycares (id, name, timezone_name)
values
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'ICARE Daycare A', 'UTC'),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'ICARE Daycare B', 'UTC');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('11111111-1111-1111-1111-111111111111', 'admin.one', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('22222222-2222-2222-2222-222222222222', 'admin.two', 'Admin', 'active', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'),
    ('33333333-3333-3333-3333-333333333333', 'teacher.one', 'Teacher', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('44444444-4444-4444-4444-444444444444', 'teacher.two', 'Teacher', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('55555555-5555-5555-5555-555555555555', 'teacher.unassigned', 'Teacher', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('66666666-6666-6666-6666-666666666666', 'admin.inactive', 'Admin', 'inactive', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('77777777-7777-7777-7777-777777777777', 'superadmin', 'SuperAdmin', 'active', null),
    ('88888888-8888-8888-8888-888888888888', 'student.one', 'Student', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('99999999-9999-9999-9999-999999999999', 'teacher.other-daycare', 'Teacher', 'active', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb');

insert into public.school_years (id, daycare_id, name, starts_on, ends_on)
values
    (
        '10101010-1010-1010-1010-101010101010',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '2026-2027',
        '2026-09-01',
        '2027-06-30'
    ),
    (
        '20202020-2020-2020-2020-202020202020',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        '2026-2027',
        '2026-09-01',
        '2027-06-30'
    ),
    (
        '30303030-3030-3030-3030-303030303030',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '2025-2026',
        '2025-09-01',
        '2026-06-30'
    );

insert into public.sections (id, daycare_id, school_year_id, name)
values
    (
        '40404040-4040-4040-4040-404040404040',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '10101010-1010-1010-1010-101010101010',
        'Section A'
    ),
    (
        '50505050-5050-5050-5050-505050505050',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        '20202020-2020-2020-2020-202020202020',
        'Section B'
    ),
    (
        '60606060-6060-6060-6060-606060606060',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '30303030-3030-3030-3030-303030303030',
        'Section Archived Later'
    );

insert into public.batches (id, daycare_id, section_id, name)
values
    (
        '70707070-7070-7070-7070-707070707070',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '40404040-4040-4040-4040-404040404040',
        'Batch A1'
    ),
    (
        '80808080-8080-8080-8080-808080808080',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '40404040-4040-4040-4040-404040404040',
        'Batch A2'
    ),
    (
        '90909090-9090-9090-9090-909090909090',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '40404040-4040-4040-4040-404040404040',
        'Batch A3'
    ),
    (
        'a1010101-a101-a101-a101-a10101010101',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        '50505050-5050-5050-5050-505050505050',
        'Batch B1'
    ),
    (
        'a2020202-a202-a202-a202-a20202020202',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '60606060-6060-6060-6060-606060606060',
        'Batch History'
    );

insert into public.batch_schedule_slots (
    id,
    daycare_id,
    batch_id,
    weekday,
    starts_at,
    ends_at,
    starts_on,
    ends_on
)
values
    (
        'b1010101-b101-b101-b101-b10101010101',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '70707070-7070-7070-7070-707070707070',
        1,
        '09:00',
        '10:00',
        '2026-09-01',
        '2027-06-30'
    ),
    (
        'b2020202-b202-b202-b202-b20202020202',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '70707070-7070-7070-7070-707070707070',
        2,
        '13:00',
        '14:00',
        '2027-01-01',
        '2027-06-30'
    ),
    (
        'b3030303-b303-b303-b303-b30303030303',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '80808080-8080-8080-8080-808080808080',
        1,
        '09:30',
        '10:30',
        '2027-01-01',
        '2027-06-30'
    ),
    (
        'b4040404-b404-b404-b404-b40404040404',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        'a1010101-a101-a101-a101-a10101010101',
        1,
        '09:00',
        '10:00',
        '2026-09-01',
        '2027-06-30'
    ),
    (
        'b5050505-b505-b505-b505-b50505050505',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'a2020202-a202-a202-a202-a20202020202',
        1,
        '09:00',
        '10:00',
        '2025-09-01',
        '2025-12-31'
    );

insert into public.teacher_batch_assignments (
    id,
    daycare_id,
    teacher_profile_id,
    batch_id,
    starts_on,
    ends_on
)
values
    (
        'c1010101-c101-c101-c101-c10101010101',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '33333333-3333-3333-3333-333333333333',
        '70707070-7070-7070-7070-707070707070',
        '2026-09-01',
        '2026-12-31'
    ),
    (
        'c2020202-c202-c202-c202-c20202020202',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '44444444-4444-4444-4444-444444444444',
        '70707070-7070-7070-7070-707070707070',
        '2027-01-01',
        '2027-06-30'
    ),
    (
        'c3030303-c303-c303-c303-c30303030303',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '44444444-4444-4444-4444-444444444444',
        '70707070-7070-7070-7070-707070707070',
        '2026-09-01',
        '2026-12-31'
    ),
    (
        'c4040404-c404-c404-c404-c40404040404',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '33333333-3333-3333-3333-333333333333',
        '80808080-8080-8080-8080-808080808080',
        '2027-01-01',
        '2027-06-30'
    ),
    (
        'c5050505-c505-c505-c505-c50505050505',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '44444444-4444-4444-4444-444444444444',
        '90909090-9090-9090-9090-909090909090',
        '2026-09-01',
        '2026-12-31'
    ),
    (
        'c8080808-c808-c808-c808-c80808080808',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '33333333-3333-3333-3333-333333333333',
        'a2020202-a202-a202-a202-a20202020202',
        '2025-09-01',
        '2025-12-31'
    ),
    (
        'c9090909-c909-c909-c909-c90909090909',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        '99999999-9999-9999-9999-999999999999',
        'a1010101-a101-a101-a101-a10101010101',
        '2026-09-01',
        '2027-06-30'
    );

insert into public.students (id, daycare_id, first_name, last_name)
values
    (
        'd1010101-d101-d101-d101-d10101010101',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'Lia',
        'Current'
    ),
    (
        'd2020202-d202-d202-d202-d20202020202',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'Maya',
        'History'
    ),
    (
        'd3030303-d303-d303-d303-d30303030303',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        'Nico',
        'OtherDaycare'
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
        'e1010101-e101-e101-e101-e10101010101',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'd1010101-d101-d101-d101-d10101010101',
        '70707070-7070-7070-7070-707070707070',
        '2026-09-01',
        '2026-12-31'
    ),
    (
        'e2020202-e202-e202-e202-e20202020202',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        'd2020202-d202-d202-d202-d20202020202',
        'a2020202-a202-a202-a202-a20202020202',
        '2025-09-01',
        '2025-12-31'
    ),
    (
        'e3030303-e303-e303-e303-e30303030303',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        'd3030303-d303-d303-d303-d30303030303',
        'a1010101-a101-a101-a101-a10101010101',
        '2026-09-01',
        '2026-12-31'
    );

update public.school_years
set archived_at = now()
where id = '30303030-3030-3030-3030-303030303030';
update public.sections
set archived_at = now()
where id = '60606060-6060-6060-6060-606060606060';
update public.batches
set archived_at = now()
where id = 'a2020202-a202-a202-a202-a20202020202';

select ok(
    (
        select count(*) = 2
        from pg_class
        where oid in (
            'public.teacher_batch_assignments'::regclass,
            'public.batch_schedule_slots'::regclass
        )
          and relrowsecurity
    ),
    'row level security is enabled on assignments and schedule slots'
);
select ok(
    not has_table_privilege(
        'anon',
        'public.teacher_batch_assignments',
        'select,insert,update,delete,truncate,references,trigger'
    )
    and not has_table_privilege(
        'anon',
        'public.batch_schedule_slots',
        'select,insert,update,delete,truncate,references,trigger'
    ),
    'anonymous users have no assignment or schedule grants'
);
select ok(
    has_table_privilege('authenticated', 'public.teacher_batch_assignments', 'select')
    and has_column_privilege('authenticated', 'public.teacher_batch_assignments', 'teacher_profile_id', 'insert')
    and has_column_privilege('authenticated', 'public.teacher_batch_assignments', 'ends_on', 'update')
    and not has_column_privilege('authenticated', 'public.teacher_batch_assignments', 'starts_on', 'update')
    and not has_table_privilege('authenticated', 'public.teacher_batch_assignments', 'delete')
    and has_table_privilege('authenticated', 'public.batch_schedule_slots', 'select')
    and has_column_privilege('authenticated', 'public.batch_schedule_slots', 'starts_at', 'insert')
    and has_column_privilege('authenticated', 'public.batch_schedule_slots', 'ends_on', 'update')
    and not has_column_privilege('authenticated', 'public.batch_schedule_slots', 'weekday', 'update')
    and not has_table_privilege('authenticated', 'public.batch_schedule_slots', 'delete'),
    'authenticated has scoped grants without identity edits or hard deletes'
);

set local role authenticated;
set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

select results_eq(
    $$
        select count(*)::text
        from public.teacher_batch_assignments
    $$,
    array['6'],
    'an admin can read assignment history in their daycare, including archived history'
);
select is_empty(
    $$
        select id
        from public.teacher_batch_assignments
        where daycare_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    $$,
    'an admin cannot read assignments from another daycare'
);
select results_eq(
    $$
        select count(*)::text
        from public.batch_schedule_slots
    $$,
    array['4'],
    'an admin can read schedule history in their daycare'
);
select is_empty(
    $$
        select id
        from public.batch_schedule_slots
        where daycare_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    $$,
    'an admin cannot read schedules from another daycare'
);
select results_eq(
    $$
        select count(*)::text
        from public.batches
        where archived_at is not null
    $$,
    array['1'],
    'archived batches remain visible to their daycare admin'
);

insert into public.teacher_batch_assignments (
    daycare_id,
    teacher_profile_id,
    batch_id,
    starts_on,
    ends_on
)
values (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    '33333333-3333-3333-3333-333333333333',
    '80808080-8080-8080-8080-808080808080',
    '2026-09-01',
    '2026-12-31'
);
select results_eq(
    $$
        select count(*)::text
        from public.teacher_batch_assignments
        where teacher_profile_id = '33333333-3333-3333-3333-333333333333'
          and batch_id = '80808080-8080-8080-8080-808080808080'
    $$,
    array['2'],
    'an admin can retain non-overlapping assignment periods for the same teacher and batch'
);
select throws_ok(
    $$
        insert into public.teacher_batch_assignments (
            daycare_id,
            teacher_profile_id,
            batch_id,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '33333333-3333-3333-3333-333333333333',
            '70707070-7070-7070-7070-707070707070',
            '2026-09-01',
            '2026-12-31'
        )
    $$,
    '23P01',
    null,
    'overlapping assignment periods for one teacher and batch are rejected'
);
select throws_ok(
    $$
        insert into public.teacher_batch_assignments (
            daycare_id,
            teacher_profile_id,
            batch_id,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '33333333-3333-3333-3333-333333333333',
            '70707070-7070-7070-7070-707070707070',
            '2027-01-01',
            '2027-06-30'
        )
    $$,
    '23P01',
    null,
    'overlapping teacher schedules across batches are rejected on assignment'
);
select throws_ok(
    $$
        insert into public.batch_schedule_slots (
            daycare_id,
            batch_id,
            weekday,
            starts_at,
            ends_at,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '90909090-9090-9090-9090-909090909090',
            1,
            '09:30',
            '10:30',
            '2026-09-01',
            '2026-12-31'
        )
    $$,
    '23P01',
    null,
    'overlapping teacher schedules across batches are rejected on schedule insert'
);

insert into public.teacher_batch_assignments (
    daycare_id,
    teacher_profile_id,
    batch_id,
    starts_on,
    ends_on
)
values (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    '44444444-4444-4444-4444-444444444444',
    '90909090-9090-9090-9090-909090909090',
    '2027-01-01',
    '2027-06-30'
);
insert into public.batch_schedule_slots (
    daycare_id,
    batch_id,
    weekday,
    starts_at,
    ends_at,
    starts_on,
    ends_on
)
values (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    '90909090-9090-9090-9090-909090909090',
    2,
    '13:30',
    '14:30',
    '2026-09-01',
    '2026-12-31'
);
select throws_ok(
    $$
        update public.batch_schedule_slots
        set ends_on = '2027-06-30'
        where batch_id = '90909090-9090-9090-9090-909090909090'
          and weekday = 2
    $$,
    '23514',
    null,
    'schedule history cannot be extended after creation'
);
select throws_ok(
    $$
        insert into public.batch_schedule_slots (
            daycare_id,
            batch_id,
            weekday,
            starts_at,
            ends_at,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '80808080-8080-8080-8080-808080808080',
            1,
            '10:00',
            '11:00',
            '2027-01-01',
            '2027-06-30'
        )
    $$,
    '23P01',
    null,
    'overlapping weekly slots for one batch are rejected'
);
insert into public.batch_schedule_slots (
    daycare_id,
    batch_id,
    weekday,
    starts_at,
    ends_at,
    starts_on,
    ends_on
)
values (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    '80808080-8080-8080-8080-808080808080',
    1,
    '10:30',
    '11:00',
    '2027-01-01',
    '2027-06-30'
);
select results_eq(
    $$
        select count(*)::text
        from public.batch_schedule_slots
        where batch_id = '80808080-8080-8080-8080-808080808080'
    $$,
    array['2'],
    'adjacent weekly slots do not count as overlapping'
);
select throws_ok(
    $$
        insert into public.batch_schedule_slots (
            daycare_id,
            batch_id,
            weekday,
            starts_at,
            ends_at,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '70707070-7070-7070-7070-707070707070',
            3,
            '09:00',
            '10:00',
            '2026-08-31',
            '2026-12-31'
        )
    $$,
    '23514',
    null,
    'schedule dates must fit within the school year'
);
select throws_ok(
    $$
        insert into public.teacher_batch_assignments (
            daycare_id,
            teacher_profile_id,
            batch_id,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '55555555-5555-5555-5555-555555555555',
            '80808080-8080-8080-8080-808080808080',
            '2026-08-31',
            '2026-12-31'
        )
    $$,
    '23514',
    null,
    'assignment dates must fit within the school year'
);
select throws_ok(
    $$
        insert into public.teacher_batch_assignments (
            daycare_id,
            teacher_profile_id,
            batch_id,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '99999999-9999-9999-9999-999999999999',
            '70707070-7070-7070-7070-707070707070',
            '2026-09-01',
            '2026-12-31'
        )
    $$,
    '23503',
    null,
    'teacher assignments cannot cross daycare boundaries'
);
select throws_ok(
    $$
        insert into public.teacher_batch_assignments (
            daycare_id,
            teacher_profile_id,
            batch_id,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '88888888-8888-8888-8888-888888888888',
            '90909090-9090-9090-9090-909090909090',
            '2026-09-01',
            '2026-12-31'
        )
    $$,
    '23503',
    null,
    'only a Teacher profile can receive a batch assignment'
);
select throws_ok(
    $$
        insert into public.teacher_batch_assignments (
            daycare_id,
            teacher_profile_id,
            batch_id,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '33333333-3333-3333-3333-333333333333',
            'a1010101-a101-a101-a101-a10101010101',
            '2026-09-01',
            '2026-12-31'
        )
    $$,
    '23503',
    null,
    'an assignment cannot pair a teacher and batch from different daycares'
);
select throws_ok(
    $$
        insert into public.teacher_batch_assignments (
            daycare_id,
            teacher_profile_id,
            batch_id,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '33333333-3333-3333-3333-333333333333',
            'a2020202-a202-a202-a202-a20202020202',
            '2026-01-01',
            '2026-06-30'
        )
    $$,
    '55000',
    null,
    'new assignments to archived school structure are rejected'
);
select throws_ok(
    $$
        insert into public.batch_schedule_slots (
            daycare_id,
            batch_id,
            weekday,
            starts_at,
            ends_at,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'a2020202-a202-a202-a202-a20202020202',
            2,
            '10:00',
            '11:00',
            '2026-01-01',
            '2026-06-30'
        )
    $$,
    '55000',
    null,
    'new schedules on archived school structure are rejected'
);
set local request.jwt.claim.sub = '55555555-5555-5555-5555-555555555555';
select throws_ok(
    $$
        select private.teacher_can_read_student_roster(
            'd1010101-d101-d101-d101-d10101010101',
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
        )
    $$,
    '42501',
    null,
    'authenticated users cannot call the private roster policy helper directly'
);
select is_empty(
    $$
        select id
        from public.batches
    $$,
    'an unassigned teacher cannot read batches'
);
select is_empty(
    $$
        select id
        from public.students
    $$,
    'an unassigned teacher cannot read student records'
);
select is_empty(
    $$
        select id
        from public.sections
    $$,
    'an unassigned teacher cannot read sections'
);
set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';
update public.school_years
set archived_at = null
where id = '30303030-3030-3030-3030-303030303030';
update public.sections
set archived_at = null
where id = '60606060-6060-6060-6060-606060606060';
update public.batches
set archived_at = null
where id = 'a2020202-a202-a202-a202-a20202020202';
insert into public.teacher_batch_assignments (
    daycare_id,
    teacher_profile_id,
    batch_id,
    starts_on,
    ends_on
)
values (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    '55555555-5555-5555-5555-555555555555',
    'a2020202-a202-a202-a202-a20202020202',
    '2026-01-01',
    '2026-06-30'
);
select results_eq(
    $$
        select count(*)::text
        from public.teacher_batch_assignments
        where batch_id = 'a2020202-a202-a202-a202-a20202020202'
    $$,
    array['2'],
    'restoring school structure enables new operations without erasing history'
);

set local request.jwt.claim.sub = '33333333-3333-3333-3333-333333333333';
select results_eq(
    $$
        select count(*)::text
        from public.teacher_batch_assignments
        where teacher_profile_id = (select auth.uid())
    $$,
    array['4'],
    'a teacher can read their own current and ended assignment history'
);
select results_eq(
    $$
        select count(*)::text
        from public.batches
    $$,
    array['3'],
    'a teacher can read only batches assigned to them, including archived history'
);
select results_eq(
    $$
        select first_name
        from public.students
        order by first_name
    $$,
    array['Lia', 'Maya'],
    'a teacher can read roster students from current and ended assignments'
);
select results_eq(
    $$
        select name
        from public.sections
        order by name
    $$,
    array['Section A', 'Section Archived Later'],
    'a teacher can read only sections containing assigned batches'
);
select is_empty(
    $$
        select id
        from public.students
        where daycare_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    $$,
    'a teacher cannot read students from another daycare'
);
select results_eq(
    $$
        select id, timezone_name
        from public.daycares
    $$,
    $$
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'::uuid,
            'UTC'::text
        )
    $$,
    'an active teacher can read only their daycare identity and timezone'
);
select throws_ok(
    $$select name from public.daycares$$,
    '42501',
    null,
    'a teacher cannot read unneeded daycare name metadata'
);
select throws_ok(
    $$select created_at from public.daycares$$,
    '42501',
    null,
    'a teacher cannot read daycare creation metadata'
);
set local request.jwt.claim.sub = '44444444-4444-4444-4444-444444444444';
select results_eq(
    $$
        select first_name
        from public.students
        order by first_name
    $$,
    array['Lia'],
    'a teacher cannot read roster students outside their own assignments'
);
set local request.jwt.claim.sub = '99999999-9999-9999-9999-999999999999';
select results_eq(
    $$
        select first_name
        from public.students
        order by first_name
    $$,
    array['Nico'],
    'a teacher can read roster students only in their daycare'
);
select results_eq(
    $$
        select name
        from public.sections
    $$,
    array['Section B'],
    'a teacher can read sections only in their daycare'
);
set local request.jwt.claim.sub = '33333333-3333-3333-3333-333333333333';
select is_empty(
    $$
        select id
        from public.teacher_batch_assignments
        where daycare_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    $$,
    'a teacher cannot read assignments from another daycare'
);
select throws_ok(
    $$
        insert into public.teacher_batch_assignments (
            daycare_id,
            teacher_profile_id,
            batch_id,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '33333333-3333-3333-3333-333333333333',
            '90909090-9090-9090-9090-909090909090',
            '2027-01-01',
            '2027-06-30'
        )
    $$,
    '42501',
    null,
    'a Teacher cannot create assignments'
);

set local request.jwt.claim.sub = '66666666-6666-6666-6666-666666666666';
select is_empty(
    $$
        select id
        from public.teacher_batch_assignments
    $$,
    'an inactive admin cannot read assignment history'
);

set local request.jwt.claim.sub = '77777777-7777-7777-7777-777777777777';
select is_empty(
    $$
        select id
        from public.teacher_batch_assignments
    $$,
    'an active SuperAdmin cannot read teacher assignments'
);
select is_empty(
    $$
        select id
        from public.batch_schedule_slots
    $$,
    'an active SuperAdmin cannot read batch schedules'
);
select is_empty(
    $$
        select id
        from public.school_years
    $$,
    'an active SuperAdmin cannot read school years'
);
select is_empty(
    $$
        select id
        from public.sections
    $$,
    'an active SuperAdmin cannot read sections'
);
select is_empty(
    $$
        select id
        from public.batches
    $$,
    'an active SuperAdmin cannot read batches'
);
set local request.jwt.claim.sub = '88888888-8888-8888-8888-888888888888';
select is_empty(
    $$
        select id
        from public.daycares
    $$,
    'an active Student cannot read daycare metadata'
);
set local request.jwt.claim.sub = '77777777-7777-7777-7777-777777777777';
select throws_ok(
    $$
        insert into public.teacher_batch_assignments (
            daycare_id,
            teacher_profile_id,
            batch_id,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '33333333-3333-3333-3333-333333333333',
            '90909090-9090-9090-9090-909090909090',
            '2027-01-01',
            '2027-06-30'
        )
    $$,
    '42501',
    null,
    'a SuperAdmin cannot create assignments'
);

select throws_ok(
    $$delete from public.teacher_batch_assignments$$,
    '42501',
    null,
    'authenticated cannot hard-delete assignment history'
);
select throws_ok(
    $$delete from public.batch_schedule_slots$$,
    '42501',
    null,
    'authenticated cannot hard-delete schedule history'
);

select * from finish();
rollback;
