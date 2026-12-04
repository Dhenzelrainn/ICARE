begin;

-- Start from an empty audit history, whatever local use left behind.
-- The closing rollback restores every row.
delete from public.superadmin_notifications where true;
delete from public.settings_audit_events where true;
delete from public.settings_audit_mutations where true;
-- Real sign-ins would otherwise push the fixtures past the first page.
delete from public.portal_activity where true;
select plan(13);

insert into auth.users (id, email)
values ('a1000000-0000-4000-8000-000000000001', 'activity-superadmin@example.test');

insert into public.profiles (id, username, role, status, daycare_id)
values (
    'a1000000-0000-4000-8000-000000000001',
    'activity.superadmin',
    'SuperAdmin',
    'active',
    null
);

insert into public.settings_audit_mutations (
    actor_id, mutation_id, request_digest, retention_days, expected_revision, response
)
values
    ('a1000000-0000-4000-8000-000000000001', 'a2000000-0000-4000-8000-000000000001',
        repeat('a', 64), 365, 0, '{}'::jsonb),
    ('a1000000-0000-4000-8000-000000000001', 'a2000000-0000-4000-8000-000000000002',
        repeat('b', 64), 365, 0, '{}'::jsonb),
    ('a1000000-0000-4000-8000-000000000001', 'a2000000-0000-4000-8000-000000000003',
        repeat('c', 64), 365, 0, '{}'::jsonb),
    ('a1000000-0000-4000-8000-000000000001', 'a2000000-0000-4000-8000-000000000004',
        repeat('d', 64), 365, 0, '{}'::jsonb);

insert into public.settings_audit_events (
    id, occurred_at, actor_id, actor_name, actor_role, action_key, setting_key,
    before_value, after_value, mutation_id
)
values
    ('a3000000-0000-4000-8000-000000000001', now() - interval '1 day',
        'a1000000-0000-4000-8000-000000000001', 'activity.superadmin', 'SuperAdmin',
        'settings.changed', 'settings_audit.retention_days',
        '{"active_days":365}', '{"active_days":400}', 'a2000000-0000-4000-8000-000000000001'),
    ('a3000000-0000-4000-8000-000000000002', now() - interval '1 day',
        'a1000000-0000-4000-8000-000000000001', 'activity.superadmin', 'SuperAdmin',
        'settings.changed', 'settings_audit.retention_days',
        '{"active_days":365}', '{"pending_days":180}', 'a2000000-0000-4000-8000-000000000002'),
    ('a3000000-0000-4000-8000-000000000003', now() - interval '1 day',
        'a1000000-0000-4000-8000-000000000001', 'activity.superadmin', 'SuperAdmin',
        'settings.changed', 'settings_audit.retention_days',
        '{"active_days":365}', '{"active_days":500}', 'a2000000-0000-4000-8000-000000000003'),
    ('a3000000-0000-4000-8000-000000000004', now() - interval '400 days',
        'a1000000-0000-4000-8000-000000000001', 'activity.superadmin', 'SuperAdmin',
        'settings.changed', 'settings_audit.retention_days',
        '{"active_days":365}', '{"active_days":500}', 'a2000000-0000-4000-8000-000000000004');

select is(
    (
        select count(*)::integer
        from public.list_settings_audit_events(
            'a1000000-0000-4000-8000-000000000001'::uuid,
            null,
            null,
            null,
            101
        )
    ),
    3,
    'Settings Activity Log reads only events inside the effective retention window'
);

select is(
    (
        select id
        from public.list_settings_audit_events(
            'a1000000-0000-4000-8000-000000000001'::uuid,
            null,
            null,
            null,
            1
        )
        limit 1
    ),
    'a3000000-0000-4000-8000-000000000003'::uuid,
    'Settings events are ordered by timestamp then descending event UUID'
);

select is(
    (
        select array_agg(id order by occurred_at desc, id desc)
        from public.list_settings_audit_events(
            'a1000000-0000-4000-8000-000000000001'::uuid,
            now() - interval '1 day',
            'settings',
            'a3000000-0000-4000-8000-000000000002'::uuid,
            101
        )
    ),
    array['a3000000-0000-4000-8000-000000000001'::uuid],
    'keyset pagination resumes strictly after the complete Settings cursor tuple'
);

select is(
    (
        select count(*)::integer
        from public.list_settings_audit_events(
            'a1000000-0000-4000-8000-000000000001'::uuid,
            now() - interval '1 day',
            'session',
            'a3000000-0000-4000-8000-000000000001'::uuid,
            101
        )
    ),
    0,
    'Settings events sort before session events at a tied timestamp'
);

select ok(
    not exists (
        select 1
        from public.list_settings_audit_events(
            'a1000000-0000-4000-8000-000000000001'::uuid,
            null,
            null,
            null,
            101
        ) as event
        where event.id = 'a3000000-0000-4000-8000-000000000004'::uuid
    ),
    'Settings events older than retention are not listed'
);

select is(
    public.get_settings_audit_event(
        'a1000000-0000-4000-8000-000000000001'::uuid,
        'a3000000-0000-4000-8000-000000000002'::uuid
    ) ->> 'source',
    'settings',
    'Settings details have an explicit source discriminator'
);

select is(
    public.get_settings_audit_event(
        'a1000000-0000-4000-8000-000000000001'::uuid,
        'a3000000-0000-4000-8000-000000000002'::uuid
    ) -> 'before_value' ->> 'active_days',
    '365',
    'Settings details expose the registered typed before value'
);

select ok(
    not (
        public.get_settings_audit_event(
            'a1000000-0000-4000-8000-000000000001'::uuid,
            'a3000000-0000-4000-8000-000000000002'::uuid
        ) ? 'ip_address'
    )
    and public.get_settings_audit_event(
        'a1000000-0000-4000-8000-000000000001'::uuid,
        'a3000000-0000-4000-8000-000000000004'::uuid
    ) is null,
    'Settings details omit session metadata and reject expired events'
);

select throws_ok(
    $$select public.get_settings_audit_event(
        'a1000000-0000-4000-8000-000000000004'::uuid,
        'a3000000-0000-4000-8000-000000000002'::uuid
    )$$,
    '42501',
    'active Super Admin required',
    'Settings details require an active Super Admin'
);

insert into public.portal_activity (
    id, kind, occurred_at, actor_id, actor_name, actor_role, last_seen_at
)
values
    ('a4000000-0000-4000-8000-000000000001', 'session.login',
        now() - interval '1 day', 'a1000000-0000-4000-8000-000000000009',
        'teacher.one', 'Teacher', now()),
    ('a4000000-0000-4000-8000-000000000002', 'session.login',
        now() - interval '40 days', 'a1000000-0000-4000-8000-000000000009',
        'teacher.one', 'Teacher', now());

select is(
    (
        select count(*)::integer
        from public.list_portal_activity_events(
            'a1000000-0000-4000-8000-000000000001'::uuid,
            null,
            null,
            null,
            101
        ) as event
        where event.id in (
            'a4000000-0000-4000-8000-000000000001'::uuid,
            'a4000000-0000-4000-8000-000000000002'::uuid
        )
    ),
    1,
    'session events retain their separate 30-day visibility'
);

select ok(
    exists (
        select 1
        from public.list_portal_activity_events(
            'a1000000-0000-4000-8000-000000000001'::uuid,
            now() - interval '1 day',
            'settings',
            'a3000000-0000-4000-8000-000000000002'::uuid,
            101
        ) as event
        where event.id = 'a4000000-0000-4000-8000-000000000001'::uuid
    ),
    'session rows at a tied timestamp follow Settings rows in the merged order'
);

select ok(
    has_function_privilege(
        'service_role',
        'public.list_settings_audit_events(uuid,timestamptz,text,uuid,integer)',
        'EXECUTE'
    )
    and not has_function_privilege(
        'anon',
        'public.list_settings_audit_events(uuid,timestamptz,text,uuid,integer)',
        'EXECUTE'
    )
    and not has_table_privilege(
        'service_role',
        'public.settings_audit_events',
        'SELECT'
    ),
    'only the Flask service role can execute mediated audit reads'
);

select ok(
    to_regprocedure(
        'public.list_portal_activity_events(uuid,timestamptz,text,uuid,integer)'
    ) is not null
    and to_regprocedure(
        'public.get_settings_audit_event(uuid,uuid)'
    ) is not null,
    'session list and source-specific Settings detail RPCs exist'
);

select * from finish();
rollback;
