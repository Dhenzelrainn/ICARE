begin;
select plan(13);

insert into auth.users (id, email)
values
    ('c0000000-0000-4000-8000-000000000001', 'audit-superadmin@example.test'),
    ('c0000000-0000-4000-8000-000000000002', 'audit-admin@example.test'),
    ('c0000000-0000-4000-8000-000000000003', 'audit-inactive@example.test');

insert into public.daycares (id, name, timezone_name)
values ('c0000000-0000-4000-8000-000000000010', 'Audit test daycare', 'UTC');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('c0000000-0000-4000-8000-000000000001', 'audit.superadmin', 'SuperAdmin', 'active', null),
    ('c0000000-0000-4000-8000-000000000002', 'audit.admin', 'Admin', 'active',
        'c0000000-0000-4000-8000-000000000010'),
    ('c0000000-0000-4000-8000-000000000003', 'audit.inactive', 'SuperAdmin', 'inactive', null);

select is(
    public.get_settings_audit_retention('c0000000-0000-4000-8000-000000000001'::uuid)
        ->> 'active_days',
    '365',
    'an active Super Admin reads the default retention period'
);

select ok(
    public.get_settings_audit_retention('c0000000-0000-4000-8000-000000000001'::uuid)
        -> 'pending_days' = 'null'::jsonb,
    'the default policy has no pending shortening'
);

select is(
    public.get_settings_audit_retention('c0000000-0000-4000-8000-000000000001'::uuid)
        ->> 'revision',
    '0',
    'the default policy starts at revision zero'
);

select throws_ok(
    $$select public.get_settings_audit_retention('c0000000-0000-4000-8000-000000000002'::uuid)$$,
    '42501',
    'active Super Admin required',
    'an Admin cannot read the policy'
);

select throws_ok(
    $$select public.get_settings_audit_retention('c0000000-0000-4000-8000-000000000003'::uuid)$$,
    '42501',
    'active Super Admin required',
    'an inactive Super Admin cannot read the policy'
);

select is(
    public.preview_settings_audit_retention(
        'c0000000-0000-4000-8000-000000000001'::uuid, 180
    ) ->> 'current_days',
    '365',
    'a shortening preview reports the current effective period'
);

select is(
    public.preview_settings_audit_retention(
        'c0000000-0000-4000-8000-000000000001'::uuid, 180
    ) ->> 'affected_count',
    '0',
    'an empty audit store has no affected events'
);

select ok((
    with preview as (
        select public.preview_settings_audit_retention(
            'c0000000-0000-4000-8000-000000000001'::uuid, 180
        ) as value
    )
    select (value ->> 'effective_at')::timestamptz
            > (value ->> 'previewed_at')::timestamptz
        and (value ->> 'effective_at')::timestamptz
            = (value ->> 'previewed_at')::timestamptz + interval '7 days'
    from preview
), 'a shortening preview schedules its effective time seven days later');

select throws_ok(
    $$select public.preview_settings_audit_retention(
        'c0000000-0000-4000-8000-000000000001'::uuid, 180.5
    )$$,
    '22023',
    'retention days must be a whole number from 180 through 1095',
    'fractional retention days are rejected'
);

select throws_ok(
    $$select public.preview_settings_audit_retention(
        'c0000000-0000-4000-8000-000000000001'::uuid, 179
    )$$,
    '22023',
    'retention days must be a whole number from 180 through 1095',
    'retention below the allowed range is rejected'
);

select ok(
    has_function_privilege(
        'service_role',
        'public.get_settings_audit_retention(uuid)',
        'EXECUTE'
    ),
    'Flask service role can execute the policy-read RPC'
);

select ok(
    not has_function_privilege(
        'anon',
        'public.get_settings_audit_retention(uuid)',
        'EXECUTE'
    )
    and not has_function_privilege(
        'authenticated',
        'public.get_settings_audit_retention(uuid)',
        'EXECUTE'
    ),
    'browser roles cannot execute the policy-read RPC'
);

select ok(
    not has_table_privilege('service_role', 'public.app_settings', 'SELECT')
    and not has_table_privilege('service_role', 'public.settings_audit_events', 'INSERT'),
    'the Flask service role has no direct Settings or audit table access'
);

select * from finish();
rollback;
