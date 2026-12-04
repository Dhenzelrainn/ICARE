begin;

select plan(16);

insert into auth.users (id, email)
values
    ('11111111-1111-1111-1111-111111111111', 'admin.one@example.test'),
    ('22222222-2222-2222-2222-222222222222', 'admin.two@example.test'),
    ('33333333-3333-3333-3333-333333333333', 'teacher.one@example.test');

insert into public.daycares (id, name, timezone_name)
values
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'ICARE Daycare A', 'UTC'),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'ICARE Daycare B', 'UTC');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('11111111-1111-1111-1111-111111111111', 'admin.one', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('22222222-2222-2222-2222-222222222222', 'admin.two', 'Admin', 'active', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'),
    ('33333333-3333-3333-3333-333333333333', 'teacher.one', 'Teacher', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa');

insert into public.school_years (
    id,
    daycare_id,
    name,
    starts_on,
    ends_on
)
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

insert into public.sections (
    id,
    daycare_id,
    school_year_id,
    name
)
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

insert into public.batches (
    id,
    daycare_id,
    section_id,
    name
)
values
    (
        '50505050-5050-5050-5050-505050505050',
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '30303030-3030-3030-3030-303030303030',
        'Batch A'
    ),
    (
        '60606060-6060-6060-6060-606060606060',
        'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
        '40404040-4040-4040-4040-404040404040',
        'Batch B'
    );

select ok(
    (
        select count(*) = 3
        from pg_class
        where oid in (
            'public.school_years'::regclass,
            'public.sections'::regclass,
            'public.batches'::regclass
        )
          and relrowsecurity
    ),
    'row level security is enabled on all school structure tables'
);
select ok(
    not has_table_privilege(
        'anon',
        'public.school_years',
        'select,insert,update,delete,truncate,references,trigger'
    ),
    'anonymous users have no school structure grants'
);
select ok(
    has_table_privilege('authenticated', 'public.school_years', 'select')
    and has_column_privilege('authenticated', 'public.school_years', 'name', 'insert')
    and has_column_privilege('authenticated', 'public.school_years', 'starts_on', 'update')
    and not has_column_privilege('authenticated', 'public.school_years', 'daycare_id', 'update')
    and not has_table_privilege('authenticated', 'public.school_years', 'delete')
    and has_table_privilege('authenticated', 'public.sections', 'select')
    and has_column_privilege('authenticated', 'public.sections', 'name', 'insert')
    and not has_column_privilege('authenticated', 'public.sections', 'school_year_id', 'update')
    and not has_column_privilege('authenticated', 'public.sections', 'daycare_id', 'update')
    and not has_table_privilege('authenticated', 'public.sections', 'delete')
    and has_table_privilege('authenticated', 'public.batches', 'select')
    and has_column_privilege('authenticated', 'public.batches', 'name', 'insert')
    and not has_column_privilege('authenticated', 'public.batches', 'section_id', 'update')
    and not has_column_privilege('authenticated', 'public.batches', 'daycare_id', 'update')
    and not has_table_privilege('authenticated', 'public.batches', 'delete'),
    'authenticated has scoped read, insert, and update grants without hard-delete privileges'
);

set local role authenticated;
set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

select results_eq(
    $$
        select name
        from public.school_years
        order by name
    $$,
    array['2026-2027'],
    'an admin can read only their daycare school years'
);
select results_eq(
    $$
        select name
        from public.sections
    $$,
    array['Section A'],
    'an admin can read only their daycare sections'
);
select results_eq(
    $$
        select name
        from public.batches
    $$,
    array['Batch A'],
    'an admin can read only their daycare batches'
);

set local request.jwt.claim.sub = '22222222-2222-2222-2222-222222222222';
select is_empty(
    $$
        select id
        from public.school_years
        where daycare_id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
    $$,
    'an admin cannot read another daycare school year'
);

set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';
select throws_ok(
    $$
        insert into public.school_years (
            daycare_id,
            name,
            starts_on,
            ends_on
        )
        values (
            'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
            'foreign-year',
            '2027-09-01',
            '2028-06-30'
        )
    $$,
    '42501',
    null,
    'an admin cannot create a school year for another daycare'
);
select throws_ok(
    $$
        insert into public.school_years (
            daycare_id,
            name,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            'reversed-dates',
            '2027-06-30',
            '2026-09-01'
        )
    $$,
    '23514',
    null,
    'a school year cannot end before it starts'
);
select throws_ok(
    $$
        insert into public.school_years (
            daycare_id,
            name,
            starts_on,
            ends_on
        )
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '2026-2027',
            '2027-09-01',
            '2028-06-30'
        )
    $$,
    '23505',
    null,
    'school year names are unique within a daycare'
);
select throws_ok(
    $$
        insert into public.sections (daycare_id, school_year_id, name)
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '20202020-2020-2020-2020-202020202020',
            'Foreign Year Section'
        )
    $$,
    '23503',
    null,
    'a section cannot reference a school year from another daycare'
);
select throws_ok(
    $$
        insert into public.batches (daycare_id, section_id, name)
        values (
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
            '40404040-4040-4040-4040-404040404040',
            'Foreign Section Batch'
        )
    $$,
    '23503',
    null,
    'a batch cannot reference a section from another daycare'
);

insert into public.school_years (daycare_id, name, starts_on, ends_on)
values (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    '2027-2028',
    '2027-09-01',
    '2028-06-30'
);
select results_eq(
    $$
        select name
        from public.school_years
        where name = '2027-2028'
    $$,
    array['2027-2028'],
    'an admin can create a school year in their daycare'
);

update public.school_years
set name = '2027-2028 revised'
where name = '2027-2028';
select results_eq(
    $$
        select name
        from public.school_years
        where name = '2027-2028 revised'
    $$,
    array['2027-2028 revised'],
    'an admin can update a school year in their daycare'
);

select throws_ok(
    $$delete from public.school_years$$,
    '42501',
    null,
    'authenticated cannot hard-delete school structure'
);

set local request.jwt.claim.sub = '33333333-3333-3333-3333-333333333333';
select is_empty(
    $$
        select id
        from public.school_years
        union all
        select id
        from public.sections
        union all
        select id
        from public.batches
    $$,
    'an unassigned teacher cannot read school structure'
);

select * from finish();
rollback;
