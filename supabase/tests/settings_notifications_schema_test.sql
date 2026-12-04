begin;
select plan(18);

select ok(
    to_regclass('public.superadmin_notification_preferences') is not null,
    'the notification preference table exists'
);
select ok(
    to_regclass('public.superadmin_notifications') is not null,
    'the recipient-scoped notification table exists'
);
select ok(
    (
        select relrowsecurity
        from pg_catalog.pg_class
        where oid = 'public.superadmin_notification_preferences'::regclass
    ),
    'row level security is enabled on preferences'
);
select ok(
    (
        select relrowsecurity
        from pg_catalog.pg_class
        where oid = 'public.superadmin_notifications'::regclass
    ),
    'row level security is enabled on notifications'
);
select ok(
    not has_table_privilege(
        'anon', 'public.superadmin_notification_preferences',
        'select,insert,update,delete'
    )
    and not has_table_privilege(
        'authenticated', 'public.superadmin_notification_preferences',
        'select,insert,update,delete'
    )
    and not has_table_privilege(
        'service_role', 'public.superadmin_notification_preferences',
        'select,insert,update,delete'
    ),
    'browser and service roles have no direct preference-table access'
);
select ok(
    not has_table_privilege(
        'anon', 'public.superadmin_notifications',
        'select,insert,update,delete'
    )
    and not has_table_privilege(
        'authenticated', 'public.superadmin_notifications',
        'select,insert,update,delete'
    )
    and not has_table_privilege(
        'service_role', 'public.superadmin_notifications',
        'select,insert,update,delete'
    ),
    'browser and service roles have no direct notification-table access'
);

insert into auth.users (id, email)
values
    ('d0000000-0000-4000-8000-000000000001', 'notifications-active@example.test'),
    ('d0000000-0000-4000-8000-000000000002', 'notifications-inactive@example.test'),
    ('d0000000-0000-4000-8000-000000000003', 'notifications-promote@example.test'),
    ('d0000000-0000-4000-8000-000000000004', 'notifications-delete@example.test');

insert into public.daycares (id, name, timezone_name)
values ('d0000000-0000-4000-8000-000000000010', 'Notifications test daycare', 'UTC');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('d0000000-0000-4000-8000-000000000001', 'notifications.active', 'SuperAdmin', 'active', null),
    ('d0000000-0000-4000-8000-000000000002', 'notifications.inactive', 'SuperAdmin', 'inactive', null),
    ('d0000000-0000-4000-8000-000000000003', 'notifications.promote', 'Admin', 'active',
        'd0000000-0000-4000-8000-000000000010'),
    ('d0000000-0000-4000-8000-000000000004', 'notifications.delete', 'Admin', 'active',
        'd0000000-0000-4000-8000-000000000010');

delete from public.superadmin_notification_preferences
where profile_id in (
    'd0000000-0000-4000-8000-000000000001',
    'd0000000-0000-4000-8000-000000000002'
);

select private.ensure_superadmin_notification_preference(
    'd0000000-0000-4000-8000-000000000001'::uuid
);
select private.ensure_superadmin_notification_preference(
    'd0000000-0000-4000-8000-000000000002'::uuid
);

select is(
    (
        select count(*)
        from public.superadmin_notification_preferences
        where profile_id in (
            'd0000000-0000-4000-8000-000000000001',
            'd0000000-0000-4000-8000-000000000002'
        )
    ),
    2::bigint,
    'backfill provisions active and inactive Super Admin profiles'
);
select ok(
    (
        select bool_and(enabled)
        from public.superadmin_notification_preferences
        where profile_id in (
            'd0000000-0000-4000-8000-000000000001',
            'd0000000-0000-4000-8000-000000000002'
        )
    ),
    'backfilled preferences default to enabled'
);
select ok(
    exists (
        select 1
        from public.superadmin_notification_preferences
        where profile_id = 'd0000000-0000-4000-8000-000000000002'
          and enabled
    ),
    'an inactive Super Admin receives a preference row'
);

insert into auth.users (id, email)
values ('d0000000-0000-4000-8000-000000000005', 'notifications-created@example.test');

insert into public.profiles (id, username, role, status, daycare_id)
values (
    'd0000000-0000-4000-8000-000000000005',
    'notifications.created',
    'SuperAdmin',
    'active',
    null
);

select ok(
    (
        select enabled
        from public.superadmin_notification_preferences
        where profile_id = 'd0000000-0000-4000-8000-000000000005'
    ),
    'a profile created as Super Admin gets an enabled preference'
);

update public.profiles
set role = 'SuperAdmin',
    daycare_id = null
where id = 'd0000000-0000-4000-8000-000000000003';

select ok(
    (
        select enabled
        from public.superadmin_notification_preferences
        where profile_id = 'd0000000-0000-4000-8000-000000000003'
    ),
    'a profile first assigned the Super Admin role gets an enabled preference'
);

select is_empty(
    $$
        select 1
        from public.superadmin_notification_preferences
        where profile_id = 'd0000000-0000-4000-8000-000000000004'
    $$,
    'a profile outside the Super Admin role has no preference'
);

update public.profiles
set role = 'SuperAdmin',
    daycare_id = null
where id = 'd0000000-0000-4000-8000-000000000004';

insert into public.settings_audit_mutations (
    actor_id, mutation_id, request_digest, retention_days, expected_revision, response
)
values
    (
        'd0000000-0000-4000-8000-000000000001',
        'd1000000-0000-4000-8000-000000000001',
        repeat('a', 64), 365, 0, '{}'::jsonb
    ),
    (
        'd0000000-0000-4000-8000-000000000001',
        'd1000000-0000-4000-8000-000000000002',
        repeat('b', 64), 365, 0, '{}'::jsonb
    );

insert into public.settings_audit_events (
    id, actor_id, actor_name, actor_role, action_key, setting_key,
    before_value, after_value, mutation_id
)
values
    (
        'd2000000-0000-4000-8000-000000000001',
        'd0000000-0000-4000-8000-000000000001',
        'notifications.active', 'SuperAdmin', 'settings.changed',
        'settings_audit.retention_days', '{}'::jsonb, '{}'::jsonb,
        'd1000000-0000-4000-8000-000000000001'
    ),
    (
        'd2000000-0000-4000-8000-000000000002',
        'd0000000-0000-4000-8000-000000000001',
        'notifications.active', 'SuperAdmin', 'settings.changed',
        'settings_audit.retention_days', '{}'::jsonb, '{}'::jsonb,
        'd1000000-0000-4000-8000-000000000002'
    );

insert into public.superadmin_notifications (
    recipient_profile_id, source_event_id, event_key, summary
)
values
    (
        'd0000000-0000-4000-8000-000000000004',
        'd2000000-0000-4000-8000-000000000001',
        'settings_audit_retention_changed',
        'Retention change scheduled.'
    ),
    (
        'd0000000-0000-4000-8000-000000000001',
        'd2000000-0000-4000-8000-000000000002',
        'settings_audit_retention_changed',
        'Retention change scheduled.'
    );

update public.superadmin_notification_preferences
set enabled = false
where profile_id = 'd0000000-0000-4000-8000-000000000001';

update public.profiles
set status = 'inactive'
where id = 'd0000000-0000-4000-8000-000000000001';

update public.profiles
set role = 'Admin',
    daycare_id = 'd0000000-0000-4000-8000-000000000010'
where id = 'd0000000-0000-4000-8000-000000000001';

update public.profiles
set role = 'SuperAdmin',
    status = 'active',
    daycare_id = null
where id = 'd0000000-0000-4000-8000-000000000001';

select ok(
    (
        select enabled is false
        from public.superadmin_notification_preferences
        where profile_id = 'd0000000-0000-4000-8000-000000000001'
    )
    and exists (
        select 1
        from public.superadmin_notifications
        where recipient_profile_id = 'd0000000-0000-4000-8000-000000000001'
          and source_event_id = 'd2000000-0000-4000-8000-000000000002'
    ),
    'saved preference and delivered alert survive status and role changes'
);

select throws_ok(
    $$
        insert into public.superadmin_notification_preferences (profile_id, event_key)
        values (
            'd0000000-0000-4000-8000-000000000001',
            'unsupported_event'
        )
    $$,
    '23514',
    null,
    'preferences reject unregistered event keys'
);

select throws_ok(
    $$
        insert into public.superadmin_notifications (
            recipient_profile_id, source_event_id, event_key, summary
        )
        values (
            'd0000000-0000-4000-8000-000000000004',
            'd2000000-0000-4000-8000-000000000001',
            'settings_audit_retention_changed',
            'Duplicate alert.'
        )
    $$,
    '23505',
    null,
    'source event and recipient pairs are unique'
);

delete from public.settings_audit_events
where id = 'd2000000-0000-4000-8000-000000000002';

select is_empty(
    $$
        select 1
        from public.superadmin_notifications
        where source_event_id = 'd2000000-0000-4000-8000-000000000002'
    $$,
    'deleting a source audit event cascades to its alert'
);

delete from public.profiles
where id = 'd0000000-0000-4000-8000-000000000004';

select ok(
    not exists (
        select 1
        from public.superadmin_notification_preferences
        where profile_id = 'd0000000-0000-4000-8000-000000000004'
    )
    and not exists (
        select 1
        from public.superadmin_notifications
        where recipient_profile_id = 'd0000000-0000-4000-8000-000000000004'
    ),
    'deleting a profile cascades to its preference and alerts'
);

select ok(
    not has_function_privilege(
        'anon',
        'private.ensure_superadmin_notification_preference(uuid)',
        'EXECUTE'
    )
    and not has_function_privilege(
        'authenticated',
        'private.ensure_superadmin_notification_preference(uuid)',
        'EXECUTE'
    )
    and not has_function_privilege(
        'service_role',
        'private.ensure_superadmin_notification_preference(uuid)',
        'EXECUTE'
    ),
    'the internal preference provisioner is not directly executable by API roles'
);

select * from finish();
rollback;
