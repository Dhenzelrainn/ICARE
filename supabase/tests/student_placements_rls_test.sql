begin;

select plan(37);

insert into auth.users (id, email)
values
    ('11111111-1111-1111-1111-111111111111', 'admin.one@example.test'),
    ('22222222-2222-2222-2222-222222222222', 'admin.two@example.test'),
    ('33333333-3333-3333-3333-333333333333', 'student.one@example.test'),
    ('44444444-4444-4444-4444-444444444444', 'student.two@example.test'),
    ('55555555-5555-5555-5555-555555555555', 'teacher.one@example.test'),
    ('66666666-6666-6666-6666-666666666666', 'admin.inactive@example.test'),
    ('77777777-7777-7777-7777-777777777777', 'superadmin-student-placements@example.test'),
    ('88888888-8888-8888-8888-888888888888', 'student.unlinked@example.test');

insert into public.daycares (id, name, timezone_name)
values
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'ICARE Daycare A', 'UTC'),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'ICARE Daycare B', 'UTC');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('11111111-1111-1111-1111-111111111111', 'admin.one', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('22222222-2222-2222-2222-222222222222', 'admin.two', 'Admin', 'active', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'),
    ('33333333-3333-3333-3333-333333333333', 'student.one', 'Student', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('44444444-4444-4444-4444-444444444444', 'student.two', 'Student', 'active', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'),
    ('55555555-5555-5555-5555-555555555555', 'teacher.one', 'Teacher', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('66666666-6666-6666-6666-666666666666', 'admin.inactive', 'Admin', 'inactive', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('77777777-7777-7777-7777-777777777777', 'superadmin', 'SuperAdmin', 'active', null),
    ('88888888-8888-8888-8888-888888888888', 'student.unlinked', 'Student', 'active', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb');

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
    );

insert into public.sections (id, daycare_id, school_year_id, name)
values
    (
        '30303030-3030-3030-3030-303030303030',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '10101010-1010-1010-1010-101010101010',
        'Section A'
    ),
    (
        '40404040-4040-4040-4040-404040404040',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        '20202020-2020-2020-2020-202020202020',
        'Section B'
    );

insert into public.batches (id, daycare_id, section_id, name)
values
    (
        '50505050-5050-5050-5050-505050505050',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '30303030-3030-3030-3030-303030303030',
        'Batch A1'
    ),
    (
        '60606060-6060-6060-6060-606060606060',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '30303030-3030-3030-3030-303030303030',
        'Batch A2'
    ),
    (
        '70707070-7070-7070-7070-707070707070',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        '40404040-4040-4040-4040-404040404040',
        'Batch B1'
    );

insert into public.students (id, daycare_id, profile_id, first_name, last_name)
values
    (
        'a1111111-1111-1111-1111-111111111111',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '33333333-3333-3333-3333-333333333333',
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
        '44444444-4444-4444-4444-444444444444',
        'Lia',
        'Cruz'
    );

insert into public.student_batch_placements (
    id,
    daycare_id,
    student_id,
    batch_id,
    starts_on
)
values (
    'c1111111-1111-1111-1111-111111111111',
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    'a1111111-1111-1111-1111-111111111111',
    '50505050-5050-5050-5050-505050505050',
    '2026-09-01'
),
(
    'c2222222-2222-2222-2222-222222222222',
    'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
    'b1111111-1111-1111-1111-111111111111',
    '70707070-7070-7070-7070-707070707070',
    '2026-09-01'
);

select ok(
    (
        select count(*) = 2
        from pg_class
        where oid in (
            'public.students'::regclass,
            'public.student_batch_placements'::regclass
        )
          and relrowsecurity
    ),
    'row level security is enabled on student and placement tables'
);
select ok(
    not has_table_privilege(
        'anon',
        'public.students',
        'select,insert,update,delete,truncate,references,trigger'
    )
    and not has_table_privilege(
        'anon',
        'public.student_batch_placements',
        'select,insert,update,delete,truncate,references,trigger'
    ),
    'anonymous users have no student or placement grants'
);
select ok(
    has_any_column_privilege('authenticated', 'public.students', 'select')
    and has_column_privilege('authenticated', 'public.students', 'first_name', 'insert')
    and has_column_privilege('authenticated', 'public.students', 'profile_id', 'update')
    and not has_column_privilege('authenticated', 'public.students', 'daycare_id', 'update')
    and not has_table_privilege('authenticated', 'public.students', 'delete')
    and has_any_column_privilege(
        'authenticated',
        'public.student_batch_placements',
        'select'
    )
    and has_column_privilege('authenticated', 'public.student_batch_placements', 'batch_id', 'insert')
    and has_column_privilege('authenticated', 'public.student_batch_placements', 'ends_on', 'update')
    and not has_column_privilege('authenticated', 'public.student_batch_placements', 'starts_on', 'update')
    and not has_table_privilege('authenticated', 'public.student_batch_placements', 'delete'),
    'authenticated has scoped grants without tenant, identity, or hard-delete mutation'
);

set local role authenticated;
set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

select results_eq(
    $$
        select first_name
        from public.students
        order by first_name
    $$,
    array['Ava', 'Noah'],
    'an admin can read student records in their daycare'
);
select results_eq(
    $$
        select count(*)::text
        from public.student_batch_placements
    $$,
    array['1'],
    'an admin can read placements in their daycare'
);
select is_empty(
    $$
        select id
        from public.students
        where daycare_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    $$,
    'an admin cannot read another daycare student'
);
select is_empty(
    $$
        select id
        from public.student_batch_placements
        where daycare_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    $$,
    'an admin cannot read another daycare placement'
);

set local request.jwt.claim.sub = '66666666-6666-6666-6666-666666666666';

select is_empty(
    $$
        select id
        from public.students
        where daycare_id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
    $$,
    'an inactive admin cannot read student records'
);

set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

select throws_ok(
    $$
        insert into public.students (daycare_id, first_name, last_name)
        values (
            'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
            'Foreign',
            'Student'
        )
    $$,
    '42501',
    null,
    'an admin cannot create a student for another daycare'
);
insert into public.students (daycare_id, first_name, last_name)
values (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    'Mila',
    'Santos'
);
select results_eq(
    $$
        select first_name
        from public.students
        where first_name = 'Mila'
    $$,
    array['Mila'],
    'an admin can create a student in their daycare'
);
update public.students
set first_name = 'Mia'
where first_name = 'Mila';
select results_eq(
    $$
        select first_name
        from public.students
        where first_name = 'Mia'
    $$,
    array['Mia'],
    'an admin can update a student in their daycare'
);
select ok(
    (
        select profile_id is null
        from public.students
        where first_name = 'Noah'
    ),
    'a student may exist before login provisioning'
);
select throws_ok(
    $$
        insert into public.students (
            daycare_id,
            profile_id,
            first_name,
            last_name
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '33333333-3333-3333-3333-333333333333',
            'Duplicate',
            'Profile'
        )
    $$,
    '23505',
    null,
    'a student profile cannot link multiple student records'
);
select throws_ok(
    $$
        insert into public.students (
            daycare_id,
            profile_id,
            first_name,
            last_name
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '88888888-8888-8888-8888-888888888888',
            'Wrong',
            'Daycare'
        )
    $$,
    '23503',
    null,
    'a student profile must belong to the same daycare'
);
select throws_ok(
    $$
        insert into public.students (
            daycare_id,
            profile_id,
            first_name,
            last_name
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '55555555-5555-5555-5555-555555555555',
            'Teacher',
            'Profile'
        )
    $$,
    '23503',
    null,
    'only a Student profile can link to a student record'
);
select throws_ok(
    $$
        insert into public.student_batch_placements (
            daycare_id,
            student_id,
            batch_id,
            starts_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'a1111111-1111-1111-1111-111111111111',
            '50505050-5050-5050-5050-505050505050',
            '2026-10-01'
        )
    $$,
    '23P01',
    null,
    'overlapping placements for the same student and batch are rejected'
);
select throws_ok(
    $$
        insert into public.student_batch_placements (
            daycare_id,
            student_id,
            batch_id,
            starts_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'a2222222-2222-2222-2222-222222222222',
            '60606060-6060-6060-6060-606060606060',
            'infinity'
        )
    $$,
    '23514',
    null,
    'placement dates must be finite'
);
insert into public.student_batch_placements (
    daycare_id,
    student_id,
    batch_id,
    starts_on
)
values (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    'a1111111-1111-1111-1111-111111111111',
    '60606060-6060-6060-6060-606060606060',
    '2026-09-01'
);
select results_eq(
    $$
        select count(*)::text
        from public.student_batch_placements
        where student_id = 'a1111111-1111-1111-1111-111111111111'
    $$,
    array['2'],
    'one student may have placements in multiple batches'
);
select throws_ok(
    $$
        insert into public.student_batch_placements (
            daycare_id,
            student_id,
            batch_id,
            starts_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'a1111111-1111-1111-1111-111111111111',
            '70707070-7070-7070-7070-707070707070',
            '2026-09-01'
        )
    $$,
    '23503',
    null,
    'a placement cannot reference a batch from another daycare'
);
update public.student_batch_placements
set ends_on = '2027-06-01'
where id = 'c1111111-1111-1111-1111-111111111111';
select results_eq(
    $$
        select ends_on
        from public.student_batch_placements
        where id = 'c1111111-1111-1111-1111-111111111111'
    $$,
    array['2027-06-01'::date],
    'an admin can end a placement in their daycare'
);
select throws_ok(
    $$delete from public.students where id = 'a1111111-1111-1111-1111-111111111111'$$,
    '42501',
    null,
    'authenticated cannot hard-delete a student'
);
select throws_ok(
    $$delete from public.student_batch_placements where id = 'c1111111-1111-1111-1111-111111111111'$$,
    '42501',
    null,
    'authenticated cannot hard-delete a placement'
);

set local request.jwt.claim.sub = '66666666-6666-6666-6666-666666666666';
select is_empty(
    $$
        select id
        from public.student_batch_placements
    $$,
    'an inactive admin cannot read placements'
);

set local request.jwt.claim.sub = '77777777-7777-7777-7777-777777777777';
select is_empty(
    $$
        select id
        from public.students
    $$,
    'SuperAdmin cannot read student records'
);
select is_empty(
    $$
        select id
        from public.student_batch_placements
    $$,
    'SuperAdmin cannot read placement history'
);
select throws_ok(
    $$
        insert into public.students (daycare_id, first_name, last_name)
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'Unauthorized',
            'Student'
        )
    $$,
    '42501',
    null,
    'SuperAdmin cannot create student records'
);
select throws_ok(
    $$
        insert into public.student_batch_placements (
            daycare_id,
            student_id,
            batch_id,
            starts_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'a2222222-2222-2222-2222-222222222222',
            '60606060-6060-6060-6060-606060606060',
            '2027-07-01'
        )
    $$,
    '42501',
    null,
    'SuperAdmin cannot create placements'
);

set local request.jwt.claim.sub = '33333333-3333-3333-3333-333333333333';
select is_empty(
    $$
        update public.students
        set first_name = 'Changed'
        where id = 'a1111111-1111-1111-1111-111111111111'
        returning id
    $$,
    'a student cannot update their linked student record'
);
select results_eq(
    $$
        select first_name
        from public.students
        where id = 'a1111111-1111-1111-1111-111111111111'
    $$,
    array['Ava'],
    'the denied student update leaves the canonical record unchanged'
);
select results_eq(
    $$
        select first_name
        from public.students
    $$,
    array['Ava'],
    'a student can read only their linked student record'
);
select is_empty(
    $$
        select id
        from public.students
        where first_name = 'Noah'
    $$,
    'a student cannot read a student record without their profile link'
);
select results_eq(
    $$
        select count(*)::text
        from public.student_batch_placements
    $$,
    array['2'],
    'a student can read their own placement history'
);
select throws_ok(
    $$
        insert into public.students (daycare_id, first_name, last_name)
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'Unauthorized',
            'Student'
        )
    $$,
    '42501',
    null,
    'a student cannot create student records'
);

set local request.jwt.claim.sub = '55555555-5555-5555-5555-555555555555';
select throws_ok(
    $$
        insert into public.students (daycare_id, first_name, last_name)
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'Unauthorized',
            'Student'
        )
    $$,
    '42501',
    null,
    'a teacher cannot create student records'
);
select throws_ok(
    $$
        insert into public.student_batch_placements (
            daycare_id,
            student_id,
            batch_id,
            starts_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'a2222222-2222-2222-2222-222222222222',
            '60606060-6060-6060-6060-606060606060',
            '2027-07-01'
        )
    $$,
    '42501',
    null,
    'a teacher cannot create placements without an assignment'
);
select is_empty(
    $$
        select id
        from public.students
    $$,
    'a teacher without a batch assignment cannot read student records'
);
select is_empty(
    $$
        select id
        from public.student_batch_placements
    $$,
    'a teacher without a batch assignment cannot read placements'
);

select * from finish();
rollback;
