begin;

-- Start from an empty audit history, whatever local use left behind.
-- The closing rollback restores every row.
delete from public.superadmin_notifications where true;
delete from public.settings_audit_events where true;
delete from public.settings_audit_mutations where true;
select plan(24);

select ok(
    to_regprocedure(
        'public.get_superadmin_notification_preference(uuid,text)'
    ) is not null,
    'the preference read RPC exists'
);
select ok(
    to_regprocedure(
        'public.set_superadmin_notification_preference(uuid,text,boolean)'
    ) is not null,
    'the preference update RPC exists'
);
select ok(
    coalesce(has_function_privilege(
        'service_role',
        to_regprocedure(
            'public.get_superadmin_notification_preference(uuid,text)'
        ),
        'EXECUTE'
    ), false),
    'Flask service role can execute the preference read RPC'
);
select ok(
    coalesce(has_function_privilege(
        'service_role',
        to_regprocedure(
            'public.set_superadmin_notification_preference(uuid,text,boolean)'
        ),
        'EXECUTE'
    ), false),
    'Flask service role can execute the preference update RPC'
);
select ok(
    not coalesce(has_function_privilege(
        'anon',
        to_regprocedure(
            'public.get_superadmin_notification_preference(uuid,text)'
        ),
        'EXECUTE'
    ), false)
    and not coalesce(has_function_privilege(
        'authenticated',
        to_regprocedure(
            'public.get_superadmin_notification_preference(uuid,text)'
        ),
        'EXECUTE'
    ), false),
    'browser roles cannot execute the preference read RPC'
);
select ok(
    not coalesce(has_function_privilege(
        'anon',
        to_regprocedure(
            'public.set_superadmin_notification_preference(uuid,text,boolean)'
        ),
        'EXECUTE'
    ), false)
    and not coalesce(has_function_privilege(
        'authenticated',
        to_regprocedure(
            'public.set_superadmin_notification_preference(uuid,text,boolean)'
        ),
        'EXECUTE'
    ), false),
    'browser roles cannot execute the preference update RPC'
);

insert into auth.users (id, email)
values
    ('d3000000-0000-4000-8000-000000000001', 'notifications-rpc-active@example.test'),
    ('d3000000-0000-4000-8000-000000000002', 'notifications-rpc-second@example.test'),
    ('d3000000-0000-4000-8000-000000000003', 'notifications-rpc-inactive@example.test'),
    ('d3000000-0000-4000-8000-000000000004', 'notifications-rpc-admin@example.test');

insert into public.daycares (id, name, timezone_name)
values ('d3000000-0000-4000-8000-000000000010', 'Notifications RPC test daycare', 'UTC');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('d3000000-0000-4000-8000-000000000001', 'notifications.rpc.active', 'SuperAdmin', 'active', null),
    ('d3000000-0000-4000-8000-000000000002', 'notifications.rpc.second', 'SuperAdmin', 'active', null),
    ('d3000000-0000-4000-8000-000000000003', 'notifications.rpc.inactive', 'SuperAdmin', 'inactive', null),
    ('d3000000-0000-4000-8000-000000000004', 'notifications.rpc.admin', 'Admin', 'active',
        'd3000000-0000-4000-8000-000000000010');

create function pg_temp.get_notification_preference(
    p_actor_id uuid,
    p_event_key text
)
returns jsonb
language plpgsql
as $function$
declare
    v_result jsonb;
begin
    execute
        'select public.get_superadmin_notification_preference($1, $2)'
        into v_result
        using p_actor_id, p_event_key;
    return v_result;
exception
    when undefined_function then
        return null;
end;
$function$;

create function pg_temp.set_notification_preference(
    p_actor_id uuid,
    p_event_key text,
    p_enabled boolean
)
returns jsonb
language plpgsql
as $function$
declare
    v_result jsonb;
begin
    execute
        'select public.set_superadmin_notification_preference($1, $2, $3)'
        into v_result
        using p_actor_id, p_event_key, p_enabled;
    return v_result;
exception
    when undefined_function then
        return null;
end;
$function$;

select is(
    pg_temp.get_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'settings_audit_retention_changed'
    ) ->> 'enabled',
    'true',
    'an active Super Admin reads the enabled default'
);

select is(
    pg_temp.set_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'settings_audit_retention_changed',
        false
    ) ->> 'changed',
    'true',
    'changing the preference returns a changed result'
);
select is(
    pg_temp.set_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'settings_audit_retention_changed',
        false
    ) ->> 'changed',
    'false',
    'setting the current boolean again is an idempotent no-op'
);
select is(
    pg_temp.get_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'settings_audit_retention_changed'
    ) ->> 'enabled',
    'false',
    'the update persists only the authenticated actor preference'
);
select is(
    pg_temp.get_notification_preference(
        'd3000000-0000-4000-8000-000000000002',
        'settings_audit_retention_changed'
    ) ->> 'enabled',
    'true',
    'updating one profile leaves another profile preference unchanged'
);
select is(
    (select count(*)::integer from public.settings_audit_events),
    0,
    'personal preference changes do not create audit events'
);

update public.profiles
set role = 'Admin',
    daycare_id = 'd3000000-0000-4000-8000-000000000010'
where id = 'd3000000-0000-4000-8000-000000000001';

select throws_ok(
    $$select pg_temp.set_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'settings_audit_retention_changed',
        true
    )$$,
    '42501',
    'active Super Admin required',
    'a profile changed out of the Super Admin role cannot update preferences'
);

update public.profiles
set role = 'SuperAdmin',
    daycare_id = null
where id = 'd3000000-0000-4000-8000-000000000001';

select is(
    pg_temp.get_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'settings_audit_retention_changed'
    ) ->> 'enabled',
    'false',
    'restoring the Super Admin role preserves the saved preference'
);

select throws_ok(
    $$select pg_temp.get_notification_preference(
        'd3000000-0000-4000-8000-000000000004',
        'settings_audit_retention_changed'
    )$$,
    '42501',
    'active Super Admin required',
    'a non-Super-Admin cannot read preferences'
);
select throws_ok(
    $$select pg_temp.set_notification_preference(
        'd3000000-0000-4000-8000-000000000004',
        'settings_audit_retention_changed',
        false
    )$$,
    '42501',
    'active Super Admin required',
    'a non-Super-Admin cannot update preferences'
);
select throws_ok(
    $$select pg_temp.get_notification_preference(
        'd3000000-0000-4000-8000-000000000003',
        'settings_audit_retention_changed'
    )$$,
    '42501',
    'active Super Admin required',
    'an inactive Super Admin cannot read preferences'
);
select throws_ok(
    $$select pg_temp.set_notification_preference(
        'd3000000-0000-4000-8000-000000000003',
        'settings_audit_retention_changed',
        false
    )$$,
    '42501',
    'active Super Admin required',
    'an inactive Super Admin cannot update preferences'
);
select throws_ok(
    $$select pg_temp.get_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'unsupported_event'
    )$$,
    '22023',
    'unsupported notification event key',
    'the read RPC rejects an unknown event key'
);
select throws_ok(
    $$select pg_temp.set_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'unsupported_event',
        false
    )$$,
    '22023',
    'unsupported notification event key',
    'the update RPC rejects an unknown event key'
);
select throws_ok(
    $$select pg_temp.set_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'settings_audit_retention_changed',
        null
    )$$,
    '22023',
    'enabled must be true or false',
    'the update RPC rejects a null boolean'
);

delete from public.superadmin_notification_preferences
where profile_id = 'd3000000-0000-4000-8000-000000000001';

select throws_ok(
    $$select pg_temp.get_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'settings_audit_retention_changed'
    )$$,
    '55000',
    'Super Admin notification preference is unavailable',
    'a missing active-profile preference is an integrity error on read'
);
select throws_ok(
    $$select pg_temp.set_notification_preference(
        'd3000000-0000-4000-8000-000000000001',
        'settings_audit_retention_changed',
        true
    )$$,
    '55000',
    'Super Admin notification preference is unavailable',
    'a missing active-profile preference is an integrity error on update'
);
select is(
    (
        select count(*)::integer
        from public.superadmin_notification_preferences
        where profile_id = 'd3000000-0000-4000-8000-000000000001'
    ),
    0,
    'preference RPCs do not silently repair a missing row'
);

select * from finish();
rollback;
