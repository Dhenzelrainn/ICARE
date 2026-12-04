begin;

select plan(72);

insert into auth.users (id, email)
values
    ('d0000000-0000-4000-8000-000000000001', 'teacher-active-superadmin@example.test'),
    ('d0000000-0000-4000-8000-000000000002', 'teacher-inactive-superadmin@example.test'),
    ('d0000000-0000-4000-8000-000000000003', 'teacher-active@example.test'),
    ('d0000000-0000-4000-8000-000000000004', 'teacher-inactive@example.test'),
    ('d0000000-0000-4000-8000-000000000005', 'teacher-archived@example.test'),
    ('d0000000-0000-4000-8000-000000000006', 'teacher-admin@example.test'),
    ('d0000000-0000-4000-8000-000000000007', 'teacher-student@example.test');

insert into public.daycares (id, name, timezone_name)
values (
    'c0000000-0000-4000-8000-000000000001',
    'Teacher Records Test Daycare',
    'UTC'
);

insert into public.profiles (
    id,
    username,
    role,
    status,
    created_at,
    daycare_id
)
values
    (
        'd0000000-0000-4000-8000-000000000001',
        'teacher.records.active.superadmin',
        'SuperAdmin',
        'active',
        '2026-11-01 00:00:00+00',
        null
    ),
    (
        'd0000000-0000-4000-8000-000000000002',
        'teacher.records.inactive.superadmin',
        'SuperAdmin',
        'inactive',
        '2026-11-01 00:00:00+00',
        null
    ),
    (
        'd0000000-0000-4000-8000-000000000003',
        'teacher.fixture.active',
        'Teacher',
        'active',
        '2026-10-01 00:00:00+00',
        'c0000000-0000-4000-8000-000000000001'
    ),
    (
        'd0000000-0000-4000-8000-000000000004',
        'teacher.fixture.inactive',
        'Teacher',
        'inactive',
        '2026-10-01 00:00:00+00',
        'c0000000-0000-4000-8000-000000000001'
    ),
    (
        'd0000000-0000-4000-8000-000000000005',
        'teacher.fixture.archived',
        'Teacher',
        'archived',
        '2026-09-01 00:00:00+00',
        'c0000000-0000-4000-8000-000000000001'
    ),
    (
        'd0000000-0000-4000-8000-000000000006',
        'teacher.fixture.admin',
        'Admin',
        'active',
        '2026-10-01 00:00:00+00',
        'c0000000-0000-4000-8000-000000000001'
    ),
    (
        'd0000000-0000-4000-8000-000000000007',
        'teacher.fixture.student',
        'Student',
        'active',
        '2026-10-01 00:00:00+00',
        'c0000000-0000-4000-8000-000000000001'
    );

insert into auth.users (id, email)
select
    (
        'e0000000-0000-4000-8000-'
        || lpad(teacher_number::text, 12, '0')
    )::uuid,
    format(
        'pagination-teacher-%s@example.test',
        lpad(teacher_number::text, 3, '0')
    )
from generate_series(1, 102) as teacher_number;

insert into public.profiles (
    id,
    username,
    role,
    status,
    created_at,
    daycare_id
)
select
    (
        'e0000000-0000-4000-8000-'
        || lpad(teacher_number::text, 12, '0')
    )::uuid,
    format('pagination.teacher.%s', lpad(teacher_number::text, 3, '0')),
    'Teacher',
    'active',
    '2026-11-10 00:00:00+00',
    'c0000000-0000-4000-8000-000000000001'
from generate_series(1, 102) as teacher_number;

select ok(
    to_regprocedure(
        'public.superadmin_teacher_records(text,text,numeric,numeric)'
    ) is not null,
    'the public Teacher Records list RPC exists'
);
select ok(
    to_regprocedure('public.superadmin_teacher_record(uuid)') is not null,
    'the public Teacher Record detail RPC exists'
);
select ok(
    to_regprocedure(
        'superadmin_private.superadmin_teacher_records(text,text,numeric,numeric)'
    ) is not null,
    'the dedicated private Teacher Records list function exists'
);
select ok(
    to_regprocedure('superadmin_private.superadmin_teacher_record(uuid)') is not null,
    'the dedicated private Teacher Record detail function exists'
);
select ok(
    not (
        select prosecdef
        from pg_proc
        where oid = to_regprocedure(
            'public.superadmin_teacher_records(text,text,numeric,numeric)'
        )
    ),
    'the public Teacher Records list RPC runs as invoker'
);
select ok(
    not (
        select prosecdef
        from pg_proc
        where oid = to_regprocedure('public.superadmin_teacher_record(uuid)')
    ),
    'the public Teacher Record detail RPC runs as invoker'
);
select ok(
    (
        select prosecdef
        from pg_proc
        where oid = to_regprocedure(
            'superadmin_private.superadmin_teacher_records(text,text,numeric,numeric)'
        )
    ),
    'the dedicated private Teacher Records list function is a definer function'
);
select ok(
    (
        select prosecdef
        from pg_proc
        where oid = to_regprocedure('superadmin_private.superadmin_teacher_record(uuid)')
    ),
    'the dedicated private Teacher Record detail function is a definer function'
);
select ok(
    (
        select proconfig @> array['search_path=""']
        from pg_proc
        where oid = to_regprocedure(
            'superadmin_private.superadmin_teacher_records(text,text,numeric,numeric)'
        )
    ),
    'the dedicated private Teacher Records list function has an empty search_path'
);
select ok(
    (
        select proconfig @> array['search_path=""']
        from pg_proc
        where oid = to_regprocedure('superadmin_private.superadmin_teacher_record(uuid)')
    ),
    'the dedicated private Teacher Record detail function has an empty search_path'
);

select ok(
    not has_function_privilege(
        'anon',
        'public.superadmin_teacher_records(text,text,numeric,numeric)',
        'execute'
    ),
    'anon cannot execute the public Teacher Records list RPC'
);
select ok(
    not has_function_privilege(
        'anon',
        'public.superadmin_teacher_record(uuid)',
        'execute'
    ),
    'anon cannot execute the public Teacher Record detail RPC'
);
select ok(
    not has_function_privilege(
        'service_role',
        'public.superadmin_teacher_records(text,text,numeric,numeric)',
        'execute'
    ),
    'service_role cannot execute the public Teacher Records list RPC'
);
select ok(
    not has_function_privilege(
        'service_role',
        'public.superadmin_teacher_record(uuid)',
        'execute'
    ),
    'service_role cannot execute the public Teacher Record detail RPC'
);
select ok(
    has_function_privilege(
        'authenticated',
        'public.superadmin_teacher_records(text,text,numeric,numeric)',
        'execute'
    ),
    'authenticated can execute the public Teacher Records list RPC'
);
select ok(
    has_function_privilege(
        'authenticated',
        'public.superadmin_teacher_record(uuid)',
        'execute'
    ),
    'authenticated can execute the public Teacher Record detail RPC'
);
select ok(
    not has_schema_privilege('anon', 'private', 'usage'),
    'anon cannot access the private schema'
);
select ok(
    not has_schema_privilege('authenticated', 'private', 'usage'),
    'authenticated cannot use the shared private schema'
);
select ok(
    has_schema_privilege('service_role', 'private', 'usage'),
    'the existing service_role access to the shared private schema is preserved'
);
select ok(
    has_schema_privilege('authenticated', 'superadmin_private', 'usage'),
    'authenticated has usage on the dedicated Teacher Records schema'
);
select ok(
    not has_schema_privilege('anon', 'superadmin_private', 'usage'),
    'anon cannot use the dedicated Teacher Records schema'
);
select ok(
    not has_schema_privilege('service_role', 'superadmin_private', 'usage'),
    'service_role cannot use the dedicated Teacher Records schema'
);
select ok(
    not has_schema_privilege('authenticated', 'superadmin_private', 'create'),
    'authenticated cannot create objects in the dedicated Teacher Records schema'
);
select ok(
    not has_schema_privilege('service_role', 'superadmin_private', 'create'),
    'service_role cannot create objects in the dedicated Teacher Records schema'
);
select ok(
    has_function_privilege(
        'authenticated',
        'superadmin_private.superadmin_teacher_records(text,text,numeric,numeric)',
        'execute'
    ),
    'authenticated can execute the dedicated private list function through its wrapper'
);
select ok(
    has_function_privilege(
        'authenticated',
        'superadmin_private.superadmin_teacher_record(uuid)',
        'execute'
    ),
    'authenticated can execute the dedicated private detail function through its wrapper'
);
select ok(
    not has_function_privilege(
        'anon',
        'superadmin_private.superadmin_teacher_records(text,text,numeric,numeric)',
        'execute'
    ),
    'anon cannot execute the dedicated private Teacher Records list function'
);
select ok(
    not has_function_privilege(
        'anon',
        'superadmin_private.superadmin_teacher_record(uuid)',
        'execute'
    ),
    'anon cannot execute the dedicated private Teacher Record detail function'
);
select ok(
    not has_function_privilege(
        'service_role',
        'superadmin_private.superadmin_teacher_records(text,text,numeric,numeric)',
        'execute'
    ),
    'service_role cannot execute the dedicated private Teacher Records list function'
);
select ok(
    not has_function_privilege(
        'service_role',
        'superadmin_private.superadmin_teacher_record(uuid)',
        'execute'
    ),
    'service_role cannot execute the dedicated private Teacher Record detail function'
);
select ok(
    to_regprocedure(
        'private.superadmin_teacher_records(text,text,integer,bigint)'
    ) is null
    and to_regprocedure('private.superadmin_teacher_record(uuid)') is null,
    'the Teacher query functions are removed from the shared private schema'
);
select ok(
    to_regprocedure(
        'public.superadmin_teacher_records(text,text,integer,bigint)'
    ) is null
    and to_regprocedure(
        'superadmin_private.superadmin_teacher_records(text,text,integer,bigint)'
    ) is null,
    'the legacy integer/bigint list function signatures are removed'
);
select ok(
    has_column_privilege(
        'authenticated',
        'public.profiles',
        'created_at',
        'select'
    ),
    'the existing profile created_at column grant remains unchanged'
);
select ok(
    not has_table_privilege(
        'authenticated',
        'public.profiles',
        'insert,update,delete,truncate,references,trigger'
    ),
    'authenticated remains unable to write profiles'
);

set local role anon;
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records('active', null, 101, 0)
    $$,
    '42501',
    null,
    'anon cannot call the Teacher Records list RPC'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_record(
            'd0000000-0000-4000-8000-000000000003'
        )
    $$,
    '42501',
    null,
    'anon cannot call the Teacher Record detail RPC'
);
select throws_ok(
    $$
        select *
        from superadmin_private.superadmin_teacher_records(
            'active',
            null,
            101,
            0
        )
    $$,
    '42501',
    null,
    'anon cannot call the dedicated private Teacher Records list function'
);
select throws_ok(
    $$
        select *
        from superadmin_private.superadmin_teacher_record(
            'd0000000-0000-4000-8000-000000000003'
        )
    $$,
    '42501',
    null,
    'anon cannot call the dedicated private Teacher Record detail function'
);

set local role authenticated;
set local request.jwt.claim.sub = 'd0000000-0000-4000-8000-000000000001';
select is_empty(
    $$
        select id
        from public.profiles
        where role = 'Teacher'
    $$,
    'an active Super Admin cannot directly read Teacher profiles'
);
select throws_ok(
    $$
        select private.teacher_can_read_student_roster(
            'd0000000-0000-4000-8000-000000000003',
            'c0000000-0000-4000-8000-000000000001'
        )
    $$,
    '42501',
    null,
    'authenticated still cannot call the existing private roster helper directly'
);
select results_eq(
    $$
        select id, username, role, status
        from public.superadmin_teacher_records(
            'active',
            'teacher.fixture.',
            101,
            0
        )
    $$,
    $$
        values
            (
                'd0000000-0000-4000-8000-000000000003'::uuid,
                'teacher.fixture.active'::text,
                'Teacher'::text,
                'active'::text
            ),
            (
                'd0000000-0000-4000-8000-000000000004'::uuid,
                'teacher.fixture.inactive'::text,
                'Teacher'::text,
                'inactive'::text
            )
    $$,
    'the active view returns only active and inactive Teacher records'
);
select ok(
    (
        select count(*) = 2
            and bool_and(
                to_jsonb(records) - array[
                    'id',
                    'username',
                    'role',
                    'status',
                    'created_at'
                ]::text[] = '{}'::jsonb
            )
        from public.superadmin_teacher_records(
            'active',
            'teacher.fixture.',
            101,
            0
        ) as records
    ),
    'the list RPC returns only the five approved profile fields'
);
select results_eq(
    $$
        select id, username, role, status
        from public.superadmin_teacher_records(
            'archived',
            'teacher.fixture.',
            101,
            0
        )
    $$,
    $$
        values (
            'd0000000-0000-4000-8000-000000000005'::uuid,
            'teacher.fixture.archived'::text,
            'Teacher'::text,
            'archived'::text
        )
    $$,
    'the archived view returns only archived Teacher records'
);
select results_eq(
    $$
        select username
        from public.superadmin_teacher_records(
            'active',
            'TEACHER.FIXTURE.ACTIVE',
            101,
            0
        )
    $$,
    array['teacher.fixture.active'],
    'Teacher username search is case-insensitive'
);
select results_eq(
    $$
        select username
        from public.superadmin_teacher_records(
            'active',
            'd0000000-0000-4000-8000-000000000004',
            101,
            0
        )
    $$,
    array['teacher.fixture.inactive'],
    'Teacher search matches the UUID text representation'
);
select results_eq(
    $$
        select id, username
        from public.superadmin_teacher_records(
            'active',
            'teacher.fixture.',
            1,
            1
        )
    $$,
    $$
        values (
            'd0000000-0000-4000-8000-000000000004'::uuid,
            'teacher.fixture.inactive'::text
        )
    $$,
    'list pagination uses created_at descending and id ascending ordering'
);
select is(
    (
        select count(*)
        from public.superadmin_teacher_records(
            'active',
            'pagination.teacher.',
            101,
            0
        )
    ),
    101::bigint,
    'the list RPC returns one sentinel row beyond a 100-row page'
);
select results_eq(
    $$
        select username
        from public.superadmin_teacher_records(
            'active',
            'pagination.teacher.',
            101,
            100
        )
        order by username
    $$,
    array[
        'pagination.teacher.101',
        'pagination.teacher.102'
    ],
    'pagination returns the expected records after the sentinel page'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records('invalid', null, 101, 0)
    $$,
    '22023',
    null,
    'the list RPC rejects an unknown status view'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records(
            'active',
            repeat('x', 101),
            101,
            0
        )
    $$,
    '22023',
    null,
    'the list RPC rejects a search longer than 100 characters'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records('active', null, 0, 0)
    $$,
    '22023',
    null,
    'the list RPC rejects a zero page size'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records('active', null, 102, 0)
    $$,
    '22023',
    null,
    'the list RPC rejects a page size larger than 101'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records('active', null, 101, -1)
    $$,
    '22023',
    null,
    'the list RPC rejects a negative offset'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records('active', null, 101, null)
    $$,
    '22023',
    null,
    'the list RPC rejects a null offset'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records(
            'active',
            null,
            101,
            9007199254740992::bigint
        )
    $$,
    '22023',
    null,
    'the list RPC rejects offsets outside the safe integer range'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records(
            'active',
            null,
            2147483648,
            0
        )
    $$,
    '22023',
    null,
    'the list RPC validates page sizes beyond the integer range internally'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records(
            'active',
            null,
            101,
            9223372036854775808
        )
    $$,
    '22023',
    null,
    'the list RPC validates offsets beyond the bigint range internally'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records('active', null, 1.5, 0)
    $$,
    '22023',
    null,
    'the list RPC rejects a fractional page size'
);
select throws_ok(
    $$
        select *
        from public.superadmin_teacher_records('active', null, 101, 1.5)
    $$,
    '22023',
    null,
    'the list RPC rejects a fractional offset'
);
select results_eq(
    $$
        select id, username, role, status
        from public.superadmin_teacher_record(
            'd0000000-0000-4000-8000-000000000003'
        )
    $$,
    $$
        values (
            'd0000000-0000-4000-8000-000000000003'::uuid,
            'teacher.fixture.active'::text,
            'Teacher'::text,
            'active'::text
        )
    $$,
    'the detail RPC returns the requested Teacher account'
);
select ok(
    (
        select to_jsonb(record) - array[
            'id',
            'username',
            'role',
            'status',
            'created_at'
        ]::text[] = '{}'::jsonb
        from public.superadmin_teacher_record(
            'd0000000-0000-4000-8000-000000000003'
        ) as record
    ),
    'the detail RPC returns only the five approved profile fields'
);
select results_eq(
    $$
        select username, status
        from public.superadmin_teacher_record(
            'd0000000-0000-4000-8000-000000000005'
        )
    $$,
    $$values ('teacher.fixture.archived'::text, 'archived'::text)$$,
    'the detail RPC can resolve an archived Teacher account'
);
select is_empty(
    $$
        select id
        from public.superadmin_teacher_record(
            'f0000000-0000-4000-8000-000000000001'
        )
    $$,
    'the detail RPC returns no row for an unknown UUID'
);
select is_empty(
    $$
        select id
        from public.superadmin_teacher_record(
            'd0000000-0000-4000-8000-000000000006'
        )
    $$,
    'the detail RPC does not return a non-Teacher profile'
);

set local request.jwt.claim.sub = 'd0000000-0000-4000-8000-000000000002';
select is_empty(
    $$
        select id
        from public.superadmin_teacher_records('active', null, 101, 0)
    $$,
    'an inactive Super Admin cannot read Teacher records'
);
select is_empty(
    $$
        select id
        from public.superadmin_teacher_record(
            'd0000000-0000-4000-8000-000000000003'
        )
    $$,
    'an inactive Super Admin cannot read Teacher details'
);

set local request.jwt.claim.sub = 'd0000000-0000-4000-8000-000000000003';
select is_empty(
    $$
        select id
        from public.superadmin_teacher_records('active', null, 101, 0)
    $$,
    'a Teacher cannot read Teacher records through the Super Admin RPC'
);
select is_empty(
    $$
        select id
        from public.superadmin_teacher_record(
            'd0000000-0000-4000-8000-000000000004'
        )
    $$,
    'a Teacher cannot read another Teacher through the detail RPC'
);
select is_empty(
    $$
        select id
        from public.superadmin_teacher_records('invalid', null, 101, 0)
    $$,
    'an unauthorized caller receives no list-validation error'
);
select is_empty(
    $$
        select id
        from public.superadmin_teacher_records(
            'active',
            null,
            2147483648,
            0
        )
    $$,
    'an unauthorized caller gets no page-size conversion error'
);
select is_empty(
    $$
        select id
        from public.superadmin_teacher_records(
            'active',
            null,
            101,
            9223372036854775808
        )
    $$,
    'an unauthorized caller gets no offset conversion error'
);

set local request.jwt.claim.sub = '';
select is_empty(
    $$
        select id
        from public.superadmin_teacher_records('active', null, 101, 0)
    $$,
    'an authenticated request without a user subject receives no Teacher rows'
);

select * from finish();
rollback;
