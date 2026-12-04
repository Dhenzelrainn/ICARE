begin;

select plan(50);

insert into auth.users (id, email)
values
    ('11111111-1111-1111-1111-111111111111', 'admin@example.test'),
    ('22222222-2222-2222-2222-222222222222', 'teacher@example.test'),
    ('33333333-3333-3333-3333-333333333333', 'student@example.test'),
    ('44444444-4444-4444-4444-444444444444', 'superadmin-profiles@example.test'),
    ('55555555-5555-5555-5555-555555555555', 'bad-role@example.test'),
    ('66666666-6666-6666-6666-666666666666', 'bad-status@example.test'),
    ('77777777-7777-7777-7777-777777777777', 'blank-username@example.test'),
    ('88888888-8888-8888-8888-888888888888', 'duplicate-username@example.test'),
    ('99999999-9999-9999-9999-999999999999', 'admin.other@example.test');

insert into public.daycares (id, name, timezone_name)
values
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'ICARE Daycare A', 'UTC'),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'ICARE Daycare B', 'UTC');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('11111111-1111-1111-1111-111111111111', 'admin.one', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('22222222-2222-2222-2222-222222222222', 'teacher.two', 'Teacher', 'inactive', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('33333333-3333-3333-3333-333333333333', 'student.three', 'Student', 'archived', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('44444444-4444-4444-4444-444444444444', 'superadmin.four', 'SuperAdmin', 'active', null),
    ('99999999-9999-9999-9999-999999999999', 'admin.other', 'Admin', 'active', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb');

select ok(
    (
        select count(*) = 4
        from public.profiles
        where username in ('admin.one', 'teacher.two', 'student.three', 'admin.other')
          and role in ('Admin', 'Teacher', 'Student')
          and daycare_id is not null
    )
    and (
        select count(*) = 1
        from public.profiles
        where username = 'superadmin.four'
          and role = 'SuperAdmin'
          and daycare_id is null
    ),
    'tenant roles have one daycare while SuperAdmin remains global'
);

select ok(
    to_regclass('public.profiles') is not null,
    'profiles table exists'
);
select ok(
    not exists (
        select 1
        from information_schema.columns
        where table_schema = 'public'
          and table_name = 'profiles'
          and column_name = 'password'
    ),
    'profiles does not store passwords'
);
select ok(
    (
        select count(*) = 2
        from information_schema.columns
        where table_schema = 'public'
          and table_name = 'profiles'
          and column_name in ('role', 'status')
          and is_nullable = 'NO'
          and column_default is null
    ),
    'role and status are required and have no defaults'
);
select ok(
    to_regclass('public.daycares') is not null,
    'daycares table exists'
);
select ok(
    (
        select relrowsecurity
        from pg_class
        where oid = 'public.daycares'::regclass
    ),
    'row level security is enabled on daycares'
);
select ok(
    not has_table_privilege('authenticated', 'public.daycares', 'select')
    and has_column_privilege('authenticated', 'public.daycares', 'id', 'select')
    and has_column_privilege('authenticated', 'public.daycares', 'timezone_name', 'select')
    and not has_column_privilege('authenticated', 'public.daycares', 'name', 'select')
    and not has_column_privilege('authenticated', 'public.daycares', 'created_at', 'select')
    and not has_table_privilege(
        'authenticated',
        'public.daycares',
        'insert,update,delete,truncate,references,trigger'
    ),
    'authenticated has only daycare identity and timezone read grants'
);
select ok(
    not has_table_privilege(
        'anon',
        'public.daycares',
        'select,insert,update,delete,truncate,references,trigger'
    ),
    'anon has no daycare access grants'
);
select ok(
    not has_table_privilege(
        'anon',
        'public.profiles',
        'select,insert,update,delete,truncate,references,trigger'
    ),
    'anon has no profile access grants'
);
select ok(
    not exists (
        select 1
        from information_schema.columns
        where table_schema = 'public'
          and table_name = 'profiles'
          and has_column_privilege('anon', 'public.profiles', column_name, 'select')
    ),
    'anon has no column-level profile read grants'
);
select ok(
    not has_table_privilege(
        'authenticated',
        'public.profiles',
        'insert,update,delete,truncate,references,trigger'
    ),
    'authenticated has no profile write grants'
);
select ok(
    has_column_privilege('authenticated', 'public.profiles', 'id', 'select')
    and has_column_privilege('authenticated', 'public.profiles', 'username', 'select')
     and has_column_privilege('authenticated', 'public.profiles', 'role', 'select')
     and has_column_privilege('authenticated', 'public.profiles', 'status', 'select')
     and has_column_privilege('authenticated', 'public.profiles', 'daycare_id', 'select')
     and has_column_privilege('authenticated', 'public.profiles', 'created_at', 'select')
     and not exists (
         select 1
         from information_schema.columns as profile_columns
         where profile_columns.table_schema = 'public'
           and profile_columns.table_name = 'profiles'
           and profile_columns.column_name not in (
               'id',
               'username',
               'role',
               'status',
               'daycare_id',
               'created_at'
           )
           and has_column_privilege(
               'authenticated',
              'public.profiles',
              profile_columns.column_name,
              'select'
         )
     ),
     'authenticated can read only approved profile identity, status, tenant, and creation fields'
 );
select ok(
    not has_column_privilege('anon', 'public.profiles', 'daycare_id', 'select')
    and not has_column_privilege('service_role', 'public.profiles', 'daycare_id', 'select'),
    'anonymous and service roles cannot read profile tenant assignments'
);
select ok(
    has_column_privilege('service_role', 'public.profiles', 'id', 'select')
    and has_column_privilege('service_role', 'public.profiles', 'username', 'select')
    and not exists (
        select 1
        from information_schema.columns as profile_columns
        where profile_columns.table_schema = 'public'
          and profile_columns.table_name = 'profiles'
          and profile_columns.column_name not in ('id', 'username')
          and has_column_privilege(
              'service_role',
              'public.profiles',
              profile_columns.column_name,
              'select'
          )
    ),
    'service_role can read only the username-to-identity mapping columns'
);
select ok(
    not has_table_privilege(
        'service_role',
        'public.profiles',
        'insert,update,delete,truncate,references,trigger'
    ),
    'service_role has no profile write grants'
);
select ok(
    not exists (
        select 1
        from information_schema.columns as profile_columns
        cross join (
            values ('anon'::name), ('authenticated'::name), ('service_role'::name)
        ) as grantees(role_name)
        where profile_columns.table_schema = 'public'
          and profile_columns.table_name = 'profiles'
          and (
              has_column_privilege(
                  grantees.role_name,
                  'public.profiles',
                  profile_columns.column_name,
                  'insert'
              )
              or has_column_privilege(
                  grantees.role_name,
                  'public.profiles',
                  profile_columns.column_name,
                  'update'
              )
              or has_column_privilege(
                  grantees.role_name,
                  'public.profiles',
                  profile_columns.column_name,
                  'references'
              )
          )
    ),
    'no role has column-level insert, update, or references grants'
);
select results_eq(
    $$
        select distinct role
        from public.profiles
        order by role
    $$,
    array['Admin', 'Student', 'SuperAdmin', 'Teacher'],
    'all four application roles are accepted'
);
select results_eq(
    $$
        select distinct status
        from public.profiles
        order by status
    $$,
    array['active', 'archived', 'inactive'],
    'all three account states are accepted'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values ('55555555-5555-5555-5555-555555555555', 'bad.role', 'Owner', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
    $$,
    '23514',
    null,
    'unapproved application roles are rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values ('66666666-6666-6666-6666-666666666666', 'bad.status', 'Admin', 'disabled', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
    $$,
    '23514',
    null,
    'unapproved account states are rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values ('77777777-7777-7777-7777-777777777777', '   ', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
    $$,
    '23514',
    null,
    'blank usernames are rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values ('77777777-7777-7777-7777-777777777777', '', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
    $$,
    '23514',
    null,
    'empty usernames are rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values ('77777777-7777-7777-7777-777777777777', E'\t', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
    $$,
    '23514',
    null,
    'a tab-only username is rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values ('77777777-7777-7777-7777-777777777777', E'\n', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
    $$,
    '23514',
    null,
    'a newline-only username is rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values ('77777777-7777-7777-7777-777777777777', E'\tadmin', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
    $$,
    '23514',
    null,
    'leading tab whitespace is rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values ('77777777-7777-7777-7777-777777777777', E'admin\t', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa')
    $$,
    '23514',
    null,
    'trailing tab whitespace is rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values (
            '88888888-8888-8888-8888-888888888888',
            'admin.one',
            'Admin',
            'active',
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
        )
    $$,
    '23505',
    null,
    'duplicate usernames are rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values (
            '55555555-5555-5555-5555-555555555555',
            'null.role',
            null,
            'active',
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
        )
    $$,
    '23502',
    null,
    'a null role is rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values (
            '66666666-6666-6666-6666-666666666666',
            'null.status',
            'Admin',
            null,
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
        )
    $$,
    '23502',
    null,
    'a null status is rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, status, daycare_id)
        values (
            '55555555-5555-5555-5555-555555555555',
            'missing.role',
            'active',
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
        )
    $$,
    '23502',
    null,
    'an omitted role is rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, daycare_id)
        values (
            '66666666-6666-6666-6666-666666666666',
            'missing.status',
            'Admin',
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
        )
    $$,
    '23502',
    null,
    'an omitted status is rejected'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status)
        values (
            '55555555-5555-5555-5555-555555555555',
            'admin.without.daycare',
            'Admin',
            'active'
        )
    $$,
    '23514',
    null,
    'tenant roles require a daycare'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values (
            '55555555-5555-5555-5555-555555555555',
            'superadmin.with.daycare',
            'SuperAdmin',
            'active',
            'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
        )
    $$,
    '23514',
    null,
    'SuperAdmin cannot be bound to one daycare'
);

set local role anon;
select throws_ok(
    $$select id from public.profiles$$,
    '42501',
    null,
    'anon cannot read profiles'
);
select throws_ok(
    $$select created_at from public.profiles$$,
    '42501',
    null,
    'anon cannot read non-identity profile columns'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status)
        values ('55555555-5555-5555-5555-555555555555', 'anon.new', 'Admin', 'active')
    $$,
    '42501',
    null,
    'anon cannot create profiles'
);
select throws_ok(
    $$update public.profiles set role = 'SuperAdmin'$$,
    '42501',
    null,
    'anon cannot change profile roles'
);
select throws_ok(
    $$delete from public.profiles$$,
    '42501',
    null,
    'anon cannot delete profiles'
);

set local role authenticated;
set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';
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
    'an admin can read only their daycare identity and timezone'
);
select throws_ok(
    $$select name from public.daycares$$,
    '42501',
    null,
    'an admin cannot read unneeded daycare name metadata'
);
select is_empty(
    $$
        select id
        from public.daycares
        where id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'
    $$,
    'an admin cannot read another daycare'
);
set local request.jwt.claim.sub = '22222222-2222-2222-2222-222222222222';
select is_empty(
    $$select id from public.daycares$$,
    'an inactive teacher cannot read daycare data'
);
set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';
select results_eq(
    $$
        select username, role, status
        from public.profiles
        where id = '11111111-1111-1111-1111-111111111111'
    $$,
    $$values ('admin.one'::text, 'Admin'::text, 'active'::text)$$,
    'an authenticated user can read their own profile'
);
select is_empty(
    $$
        select id
        from public.profiles
        where id = '22222222-2222-2222-2222-222222222222'
    $$,
    'an authenticated user cannot read another profile'
);
select throws_ok(
    $$
        update public.profiles
        set role = 'SuperAdmin'
        where id = '11111111-1111-1111-1111-111111111111'
    $$,
    '42501',
    null,
    'an authenticated user cannot change their own role'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status)
        values ('55555555-5555-5555-5555-555555555555', 'user.new', 'Admin', 'active')
    $$,
    '42501',
    null,
    'an authenticated user cannot create profiles'
);
select throws_ok(
    $$
        delete from public.profiles
        where id = '11111111-1111-1111-1111-111111111111'
    $$,
    '42501',
    null,
    'an authenticated user cannot delete profiles'
);
select results_eq(
    $$
        select role
        from public.profiles
        where id = '11111111-1111-1111-1111-111111111111'
    $$,
    array['Admin'],
    'a denied role change leaves the role unchanged'
);

set local role service_role;
select results_eq(
    $$
    select username
        from public.profiles
        where username in (
            'admin.one',
            'admin.other',
            'student.three',
            'superadmin.four',
            'teacher.two'
        )
        order by username
    $$,
    array['admin.one', 'admin.other', 'student.three', 'superadmin.four', 'teacher.two'],
    'service_role can look up Auth identities by username'
);
select throws_ok(
    $$select role from public.profiles$$,
    '42501',
    null,
    'service_role cannot read profile roles through its lookup grant'
);

select * from finish();
rollback;
