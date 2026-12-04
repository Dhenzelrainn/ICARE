begin;

select plan(29);

insert into auth.users (id, email)
values
    ('a0000000-0000-4000-8000-000000000001', 'active-admin@example.test'),
    ('a0000000-0000-4000-8000-000000000002', 'inactive-admin@example.test'),
    ('a0000000-0000-4000-8000-000000000003', 'archived-admin@example.test'),
    ('a0000000-0000-4000-8000-000000000004', 'teacher@example.test'),
    ('a0000000-0000-4000-8000-000000000005', 'student@example.test'),
    ('a0000000-0000-4000-8000-000000000006', 'active-superadmin@example.test'),
    ('a0000000-0000-4000-8000-000000000007', 'inactive-superadmin@example.test');

insert into public.daycares (id, name, timezone_name)
values (
    'b0000000-0000-4000-8000-000000000001',
    'RLS test daycare',
    'UTC'
);

insert into public.profiles (id, username, role, status, daycare_id)
values
    (
        'a0000000-0000-4000-8000-000000000001',
        'admin.active',
        'Admin',
        'active',
        'b0000000-0000-4000-8000-000000000001'
    ),
    (
        'a0000000-0000-4000-8000-000000000002',
        'admin.inactive',
        'Admin',
        'inactive',
        'b0000000-0000-4000-8000-000000000001'
    ),
    (
        'a0000000-0000-4000-8000-000000000003',
        'admin.archived',
        'Admin',
        'archived',
        'b0000000-0000-4000-8000-000000000001'
    ),
    (
        'a0000000-0000-4000-8000-000000000004',
        'teacher.one',
        'Teacher',
        'active',
        'b0000000-0000-4000-8000-000000000001'
    ),
    (
        'a0000000-0000-4000-8000-000000000005',
        'student.one',
        'Student',
        'active',
        'b0000000-0000-4000-8000-000000000001'
    ),
    (
        'a0000000-0000-4000-8000-000000000006',
        'superadmin.active',
        'SuperAdmin',
        'active',
        null
    ),
    (
        'a0000000-0000-4000-8000-000000000007',
        'superadmin.inactive',
        'SuperAdmin',
        'inactive',
        null
    );

insert into auth.users (id, email)
select
    (
        'c0000000-0000-4000-8000-'
        || lpad(account_number::text, 12, '0')
    )::uuid,
    format(
        'boundary-admin-%s@example.test',
        lpad(account_number::text, 3, '0')
    )
from generate_series(1, 105) as account_number;

insert into public.profiles (id, username, role, status, daycare_id)
select
    (
        'c0000000-0000-4000-8000-'
        || lpad(account_number::text, 12, '0')
    )::uuid,
    format('boundary-admin-%s', lpad(account_number::text, 3, '0')),
    'Admin',
    'active',
    'b0000000-0000-4000-8000-000000000001'
from generate_series(1, 105) as account_number;

select ok(
    has_column_privilege(
        'authenticated',
        'public.profiles',
        'created_at',
        'select'
    ),
    'authenticated can read the approved created_at field'
);
select ok(
    not has_column_privilege(
        'service_role',
        'public.profiles',
        'created_at',
        'select'
    ),
    'the role-page read does not grant created_at to service_role'
);
select ok(
    not has_table_privilege(
        'authenticated',
        'public.profiles',
        'insert,update,delete,truncate,references,trigger'
    ),
    'authenticated remains unable to write profile records'
);

select ok(
    to_regprocedure(
        'public.superadmin_admin_accounts(text,integer,integer)'
    ) is not null,
    'the scoped Admin Accounts RPC exists'
);
select ok(
    not has_function_privilege(
        'anon',
        'public.superadmin_admin_accounts(text,integer,integer)',
        'execute'
    ),
    'anon cannot execute the Admin Accounts RPC'
);
select ok(
    not has_function_privilege(
        'service_role',
        'public.superadmin_admin_accounts(text,integer,integer)',
        'execute'
    ),
    'service_role cannot execute the Admin Accounts RPC'
);

set local role anon;
select throws_ok(
    $$select created_at from public.profiles$$,
    '42501',
    null,
    'anon cannot read profile creation dates'
);
select throws_ok(
    $$
        select *
        from public.superadmin_admin_accounts('admin.', 101, 0)
    $$,
    '42501',
    null,
    'anon cannot read Admin Accounts'
);

set local role authenticated;
set local request.jwt.claim.sub = 'a0000000-0000-4000-8000-000000000006';
select is_empty(
    $$
        select id
        from public.daycares
    $$,
    'an active Super Admin cannot read daycare records'
);
select is_empty(
    $$
        select id
        from public.profiles
        where role = 'Admin'
    $$,
    'an active Super Admin cannot directly read Admin profiles'
);
select is_empty(
    $$
        select daycare_id
        from public.profiles
        where role = 'Admin'
    $$,
    'an active Super Admin cannot read Admin daycare assignments'
);
select results_eq(
    $$
        select id, username, role, status
        from public.superadmin_admin_accounts('admin.', 101, 0)
        order by username
    $$,
    $$
        values
            (
                'a0000000-0000-4000-8000-000000000001'::uuid,
                'admin.active'::text,
                'Admin'::text,
                'active'::text
            ),
            (
                'a0000000-0000-4000-8000-000000000002'::uuid,
                'admin.inactive'::text,
                'Admin'::text,
                'inactive'::text
            )
    $$,
    'an active Super Admin reads only non-archived Admin accounts through the RPC'
);
select ok(
    (
        select count(*) = 2
           and bool_and(
               to_jsonb(accounts) - array[
                   'id',
                   'username',
                   'role',
                   'status',
                   'created_at'
               ]::text[] = '{}'::jsonb
           )
        from public.superadmin_admin_accounts('admin.', 101, 0) as accounts
    ),
    'the Admin Accounts RPC exposes only the five approved fields'
);
select results_eq(
    $$
        select username
        from public.superadmin_admin_accounts('INACTIVE', 101, 0)
    $$,
    array['admin.inactive'],
    'the Admin Accounts RPC filters usernames case-insensitively'
);
select is(
    (
        select count(*)
        from public.superadmin_admin_accounts('boundary-admin-', 101, 0)
    ),
    101::bigint,
    'the Admin Accounts RPC returns the 101-row pagination sentinel'
);
select results_eq(
    $$
        select username
        from public.superadmin_admin_accounts('boundary-admin-', 101, 100)
        order by username
    $$,
    array[
        'boundary-admin-101',
        'boundary-admin-102',
        'boundary-admin-103',
        'boundary-admin-104',
        'boundary-admin-105'
    ],
    'the Admin Accounts RPC returns the page following the 101-row fetch'
);
select results_eq(
    $$
        select username
        from public.superadmin_admin_accounts(null, 1, 1)
    $$,
    array['admin.inactive'],
    'the Admin Accounts RPC supports deterministic pagination'
);
select throws_ok(
    $$
        select *
        from public.superadmin_admin_accounts(null, 102, 0)
    $$,
    '22023',
    null,
    'the Admin Accounts RPC rejects oversized pages'
);
select throws_ok(
    $$
        select *
        from public.superadmin_admin_accounts(null, 101, -1)
    $$,
    '22023',
    null,
    'the Admin Accounts RPC rejects negative offsets'
);
select throws_ok(
    $$
        select *
        from public.superadmin_admin_accounts(repeat('x', 101), 101, 0)
    $$,
    '22023',
    null,
    'the Admin Accounts RPC rejects oversized searches'
);
select is_empty(
    $$
        select id
        from public.profiles
        where role in ('Teacher', 'Student')
    $$,
    'an active Super Admin cannot directly read Teacher or Student profiles'
);
select is_empty(
    $$
        select id
        from public.profiles
        where role = 'SuperAdmin'
          and id <> 'a0000000-0000-4000-8000-000000000006'
    $$,
    'an active Super Admin cannot read another Super Admin profile'
);
select throws_ok(
    $$
        update public.profiles
        set status = 'inactive'
        where id = 'a0000000-0000-4000-8000-000000000001'
    $$,
    '42501',
    null,
    'an active Super Admin cannot update Admin accounts'
);
select throws_ok(
    $$
        insert into public.profiles (id, username, role, status, daycare_id)
        values (
            'a0000000-0000-4000-8000-000000000008',
            'admin.new',
            'Admin',
            'active',
            'b0000000-0000-4000-8000-000000000001'
        )
    $$,
    '42501',
    null,
    'an active Super Admin cannot create Admin accounts'
);
select throws_ok(
    $$
        delete from public.profiles
        where id = 'a0000000-0000-4000-8000-000000000001'
    $$,
    '42501',
    null,
    'an active Super Admin cannot delete Admin accounts'
);

set local request.jwt.claim.sub = 'a0000000-0000-4000-8000-000000000001';
select is_empty(
    $$
        select id
        from public.profiles
        where role = 'Admin'
          and id <> 'a0000000-0000-4000-8000-000000000001'
    $$,
    'an Admin cannot read another Admin account'
);
select is_empty(
    $$
        select id
        from public.superadmin_admin_accounts(null, 101, 0)
    $$,
    'an Admin cannot use the Admin Accounts RPC'
);
select results_eq(
    $$
        select username, role
        from public.profiles
        where id = 'a0000000-0000-4000-8000-000000000001'
    $$,
    $$values ('admin.active'::text, 'Admin'::text)$$,
    'an Admin can still read their own profile'
);

set local request.jwt.claim.sub = 'a0000000-0000-4000-8000-000000000007';
select is_empty(
    $$
        select id
        from public.superadmin_admin_accounts(null, 101, 0)
    $$,
    'an inactive Super Admin cannot read Admin accounts'
);

select * from finish();
rollback;
