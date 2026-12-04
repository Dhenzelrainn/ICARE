begin;

-- Start from an empty audit history, whatever local use left behind.
-- The closing rollback restores every row.
delete from public.superadmin_notifications where true;
delete from public.settings_audit_events where true;
delete from public.settings_audit_mutations where true;
select plan(43);

select ok(
    coalesce(has_function_privilege(
        'service_role',
        to_regprocedure(
            'public.apply_settings_audit_retention(uuid,numeric,bigint,uuid,text,jsonb)'
        ),
        'EXECUTE'
    ), false),
    'Flask service role can execute the atomic retention RPC'
);
select ok(
    not coalesce(has_function_privilege(
        'anon',
        to_regprocedure(
            'public.apply_settings_audit_retention(uuid,numeric,bigint,uuid,text,jsonb)'
        ),
        'EXECUTE'
    ), false)
    and not coalesce(has_function_privilege(
        'authenticated',
        to_regprocedure(
            'public.apply_settings_audit_retention(uuid,numeric,bigint,uuid,text,jsonb)'
        ),
        'EXECUTE'
    ), false),
    'browser roles cannot execute the atomic retention RPC'
);
select ok(
    not coalesce(has_function_privilege(
        'service_role',
        to_regprocedure(
            'private.apply_settings_audit_retention_without_notifications(uuid,numeric,bigint,uuid,text,jsonb)'
        ),
        'EXECUTE'
    ), false),
    'service role cannot bypass the notification-aware retention wrapper'
);
select ok(
    not coalesce(has_function_privilege(
        'service_role',
        to_regprocedure('private.fanout_superadmin_retention_notification()'),
        'EXECUTE'
    ), false),
    'service role cannot call the internal fan-out trigger function'
);

insert into auth.users (id, email)
values
    ('d4000000-0000-4000-8000-000000000001', 'notifications-fanout-active@example.test'),
    ('d4000000-0000-4000-8000-000000000002', 'notifications-fanout-second@example.test'),
    ('d4000000-0000-4000-8000-000000000003', 'notifications-fanout-disabled@example.test'),
    ('d4000000-0000-4000-8000-000000000004', 'notifications-fanout-inactive@example.test'),
    ('d4000000-0000-4000-8000-000000000005', 'notifications-fanout-admin@example.test');

insert into public.daycares (id, name, timezone_name)
values ('d4000000-0000-4000-8000-000000000010', 'Notifications fan-out test daycare', 'UTC');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('d4000000-0000-4000-8000-000000000001', 'notifications.fanout.active', 'SuperAdmin', 'active', null),
    ('d4000000-0000-4000-8000-000000000002', 'notifications.fanout.second', 'SuperAdmin', 'active', null),
    ('d4000000-0000-4000-8000-000000000003', 'notifications.fanout.disabled', 'SuperAdmin', 'active', null),
    ('d4000000-0000-4000-8000-000000000004', 'notifications.fanout.inactive', 'SuperAdmin', 'inactive', null),
    ('d4000000-0000-4000-8000-000000000005', 'notifications.fanout.admin', 'Admin', 'active',
        'd4000000-0000-4000-8000-000000000010');

select public.set_superadmin_notification_preference(
    'd4000000-0000-4000-8000-000000000003',
    'settings_audit_retention_changed',
    false
);

update public.superadmin_notification_preferences
set enabled = false
where event_key = 'settings_audit_retention_changed'
  and profile_id not in (
      'd4000000-0000-4000-8000-000000000001',
      'd4000000-0000-4000-8000-000000000002',
      'd4000000-0000-4000-8000-000000000003',
      'd4000000-0000-4000-8000-000000000004'
  );

create temporary table _notification_first_preview as
select public.preview_settings_audit_retention(
    'd4000000-0000-4000-8000-000000000001',
    180
) as claims;

create temporary table _notification_first_result as
select public.apply_settings_audit_retention(
    'd4000000-0000-4000-8000-000000000001',
    180,
    0,
    'd4100000-0000-4000-8000-000000000001',
    repeat('a', 64),
    (select claims from _notification_first_preview)
) as response;

select is(
    (select response ->> 'status' from _notification_first_result),
    'ok',
    'a valid retention change commits'
);
select is(
    (select response ->> 'changed' from _notification_first_result),
    'true',
    'the first retention mutation changes policy state'
);
select is(
    (select count(*)::integer from public.superadmin_notifications),
    2,
    'one alert is created for each active enabled Super Admin'
);
select is(
    (
        select count(*)::integer
        from public.superadmin_notifications as notification
        where notification.recipient_profile_id in (
            'd4000000-0000-4000-8000-000000000003',
            'd4000000-0000-4000-8000-000000000004',
            'd4000000-0000-4000-8000-000000000005'
        )
    ),
    0,
    'disabled, inactive, and non-Super-Admin profiles receive no alert'
);
select ok(
    (
        select notification.summary like '%reduction to 180 days%'
            and notification.summary like '%' || pg_catalog.to_char(
                (event.after_value ->> 'pending_effective_at')::timestamptz
                    at time zone 'UTC',
                'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
            ) || '%'
            and notification.effective_at
                = (event.after_value ->> 'pending_effective_at')::timestamptz
        from public.superadmin_notifications as notification
        join public.settings_audit_events as event
            on event.id = notification.source_event_id
        where notification.recipient_profile_id
            = 'd4000000-0000-4000-8000-000000000001'
          and event.mutation_id = 'd4100000-0000-4000-8000-000000000001'
    ),
    'a scheduled-shortening alert matches the committed target and effective time'
);

select public.set_superadmin_notification_preference(
    'd4000000-0000-4000-8000-000000000003',
    'settings_audit_retention_changed',
    true
);
update public.profiles
set status = 'active'
where id = 'd4000000-0000-4000-8000-000000000004';

select is(
    (
        select count(*)::integer
        from public.superadmin_notifications
        where source_event_id = (
            select (response ->> 'event_id')::uuid
            from _notification_first_result
        )
          and recipient_profile_id in (
              'd4000000-0000-4000-8000-000000000003',
              'd4000000-0000-4000-8000-000000000004'
          )
    ),
    0,
    'enabling or reactivating after an event does not backfill missed alerts'
);

select public.set_superadmin_notification_preference(
    'd4000000-0000-4000-8000-000000000003',
    'settings_audit_retention_changed',
    false
);
update public.profiles
set status = 'inactive'
where id = 'd4000000-0000-4000-8000-000000000004';

select is(
    public.apply_settings_audit_retention(
        'd4000000-0000-4000-8000-000000000001',
        180,
        0,
        'd4100000-0000-4000-8000-000000000001',
        repeat('a', 64),
        (select claims from _notification_first_preview)
    ),
    (select response from _notification_first_result),
    'a matching mutation replay returns its original response'
);
select is(
    (select count(*)::integer from public.superadmin_notifications),
    2,
    'replaying a committed mutation does not add alerts'
);

select is(
    public.apply_settings_audit_retention(
        'd4000000-0000-4000-8000-000000000001',
        180,
        1,
        'd4100000-0000-4000-8000-000000000002',
        repeat('b', 64),
        null
    ) ->> 'changed',
    'false',
    'repeating the pending target is a no-op'
);
select is(
    (select count(*)::integer from public.settings_audit_events),
    1,
    'a no-op does not add an audit event'
);
select is(
    (select count(*)::integer from public.superadmin_notifications),
    2,
    'a no-op does not add alerts'
);

select is(
    public.apply_settings_audit_retention(
        'd4000000-0000-4000-8000-000000000001',
        190,
        0,
        'd4100000-0000-4000-8000-000000000003',
        repeat('c', 64),
        null
    ) ->> 'code',
    'stale_revision',
    'a stale mutation conflicts'
);
select is(
    (select count(*)::integer from public.superadmin_notifications),
    2,
    'a conflict does not add alerts'
);

create temporary table _notification_replacement_preview as
select public.preview_settings_audit_retention(
    'd4000000-0000-4000-8000-000000000001',
    200
) as claims;

create temporary table _notification_replacement_result as
select public.apply_settings_audit_retention(
    'd4000000-0000-4000-8000-000000000001',
    200,
    1,
    'd4100000-0000-4000-8000-000000000004',
    repeat('d', 64),
    (select claims from _notification_replacement_preview)
) as response;

select is(
    (select response ->> 'changed' from _notification_replacement_result),
    'true',
    'replacing a scheduled shortening commits a new mutation'
);
select ok(
    (
        select notification.summary like '%reduction to 200 days%'
            and notification.summary like '%replacing the previous 180-day schedule%'
        from public.superadmin_notifications as notification
        join public.settings_audit_events as event
            on event.id = notification.source_event_id
        where notification.recipient_profile_id
            = 'd4000000-0000-4000-8000-000000000001'
          and event.mutation_id = 'd4100000-0000-4000-8000-000000000004'
    ),
    'a replacement alert identifies the new target and prior schedule'
);
select ok(
    (
        select notification.effective_at
            = (event.after_value ->> 'pending_effective_at')::timestamptz
        from public.superadmin_notifications as notification
        join public.settings_audit_events as event
            on event.id = notification.source_event_id
        where notification.recipient_profile_id
            = 'd4000000-0000-4000-8000-000000000001'
          and event.mutation_id = 'd4100000-0000-4000-8000-000000000004'
    ),
    'a replacement alert uses the committed effective time'
);

select is(
    public.apply_settings_audit_retention(
        'd4000000-0000-4000-8000-000000000001',
        365,
        2,
        'd4100000-0000-4000-8000-000000000005',
        repeat('e', 64),
        null
    ) ->> 'changed',
    'true',
    'canceling a pending shortening commits a new mutation'
);
select ok(
    (
        select notification.summary like '%pending reduction to 200 days was canceled%'
            and notification.summary like '%active retention period remains 365 days%'
            and notification.effective_at is null
        from public.superadmin_notifications as notification
        join public.settings_audit_events as event
            on event.id = notification.source_event_id
        where notification.recipient_profile_id
            = 'd4000000-0000-4000-8000-000000000001'
          and event.mutation_id = 'd4100000-0000-4000-8000-000000000005'
    ),
    'a cancellation-only alert states the active value and has no effective time'
);

create temporary table _notification_second_schedule_preview as
select public.preview_settings_audit_retention(
    'd4000000-0000-4000-8000-000000000001',
    180
) as claims;

select is(
    public.apply_settings_audit_retention(
        'd4000000-0000-4000-8000-000000000001',
        180,
        3,
        'd4100000-0000-4000-8000-000000000006',
        repeat('f', 64),
        (select claims from _notification_second_schedule_preview)
    ) ->> 'changed',
    'true',
    'a second shortening can be scheduled after cancellation'
);
select is(
    public.apply_settings_audit_retention(
        'd4000000-0000-4000-8000-000000000001',
        400,
        4,
        'd4100000-0000-4000-8000-000000000007',
        repeat('1', 64),
        null
    ) ->> 'changed',
    'true',
    'an immediate increase with a pending shortening commits'
);
select ok(
    (
        select notification.summary like '%increased to 400 days and is active immediately%'
            and notification.summary like '%pending reduction to 180 days was canceled%'
            and notification.effective_at is null
        from public.superadmin_notifications as notification
        join public.settings_audit_events as event
            on event.id = notification.source_event_id
        where notification.recipient_profile_id
            = 'd4000000-0000-4000-8000-000000000001'
          and event.mutation_id = 'd4100000-0000-4000-8000-000000000007'
    ),
    'an immediate increase alert also describes its canceled shortening'
);
select is(
    public.apply_settings_audit_retention(
        'd4000000-0000-4000-8000-000000000001',
        500,
        5,
        'd4100000-0000-4000-8000-000000000008',
        repeat('2', 64),
        null
    ) ->> 'changed',
    'true',
    'an immediate increase without a pending shortening commits'
);
select ok(
    (
        select notification.summary like '%increased to 500 days and is active immediately%'
            and notification.effective_at is null
        from public.superadmin_notifications as notification
        join public.settings_audit_events as event
            on event.id = notification.source_event_id
        where notification.recipient_profile_id
            = 'd4000000-0000-4000-8000-000000000001'
          and event.mutation_id = 'd4100000-0000-4000-8000-000000000008'
    ),
    'an immediate increase without a pending schedule is described as active'
);
select is(
    (select count(*)::integer from public.settings_audit_events),
    6,
    'only the six committed retention transitions create audit events'
);
select is(
    (select count(*)::integer from public.superadmin_notifications),
    12,
    'each committed transition creates exactly one row per eligible recipient'
);

insert into public.settings_audit_mutations (
    actor_id, mutation_id, request_digest, retention_days, expected_revision
)
values (
    'd4000000-0000-4000-8000-000000000001',
    'd4100000-0000-4000-8000-000000000011',
    repeat('5', 64),
    600,
    6
);

insert into public.settings_audit_events (
    id, actor_id, actor_name, actor_role, action_key, setting_key,
    before_value, after_value, mutation_id
)
values (
    'd4200000-0000-4000-8000-000000000011',
    'd4000000-0000-4000-8000-000000000001',
    'notifications.fanout.active',
    'SuperAdmin',
    'settings.changed',
    'settings_audit.retention_days',
    '{"active_days":365,"pending_days":null,"pending_effective_at":null}'::jsonb,
    '{"active_days":366,"pending_days":null,"pending_effective_at":null}'::jsonb,
    'd4100000-0000-4000-8000-000000000011'
);

select is(
    (
        select count(*)::integer
        from public.superadmin_notifications
        where source_event_id = 'd4200000-0000-4000-8000-000000000011'
    ),
    0,
    'an audit event inserted outside the retention RPC does not fan out'
);

delete from public.settings_audit_events
where id = 'd4200000-0000-4000-8000-000000000011';
delete from public.settings_audit_mutations
where actor_id = 'd4000000-0000-4000-8000-000000000001'
  and mutation_id = 'd4100000-0000-4000-8000-000000000011';

insert into public.settings_audit_mutations (
    actor_id, mutation_id, request_digest, retention_days, expected_revision
)
values (
    'd4000000-0000-4000-8000-000000000001',
    'd4100000-0000-4000-8000-000000000012',
    repeat('6', 64),
    600,
    6
);

select pg_catalog.set_config(
    'icare.settings_notification_fanout',
    'on',
    true
);

select throws_ok(
    $$insert into public.settings_audit_events (
        actor_id, actor_name, actor_role, action_key, setting_key,
        before_value, after_value, mutation_id
    ) values (
        'd4000000-0000-4000-8000-000000000001',
        'notifications.fanout.active',
        'SuperAdmin',
        'settings.changed',
        'settings_audit.retention_days',
        '{"active_days":365,"pending_days":null,"pending_effective_at":null}'::jsonb,
        '{"active_days":365,"pending_days":null,"pending_effective_at":null}'::jsonb,
        'd4100000-0000-4000-8000-000000000012'
    )$$,
    '55000',
    'retention event is not a recognized policy transition',
    'an unclassified committed transition aborts instead of guessing a summary'
);

select pg_catalog.set_config(
    'icare.settings_notification_fanout',
    'off',
    true
);

select is(
    (
        select count(*)::integer
        from public.settings_audit_events
        where mutation_id = 'd4100000-0000-4000-8000-000000000012'
    ),
    0,
    'an unclassified transition leaves no audit event'
);

create function pg_temp.reject_second_notification_recipient()
returns trigger
language plpgsql
as $function$
begin
    if new.recipient_profile_id = 'd4000000-0000-4000-8000-000000000002' then
        raise exception using
            errcode = 'P0001',
            message = 'forced notification insertion failure';
    end if;
    return new;
end;
$function$;

create trigger settings_notifications_test_reject_second
before insert on public.superadmin_notifications
for each row
execute function pg_temp.reject_second_notification_recipient();

select throws_ok(
    $$select public.apply_settings_audit_retention(
        'd4000000-0000-4000-8000-000000000001',
        600,
        6,
        'd4100000-0000-4000-8000-000000000009',
        repeat('3', 64),
        null
    )$$,
    'P0001',
    'forced notification insertion failure',
    'a notification insert failure aborts the retention mutation'
);

drop trigger settings_notifications_test_reject_second
on public.superadmin_notifications;

select is(
    (
        select setting.active_days::text || ':' || setting.revision::text
        from public.app_settings as setting
        where setting.setting_key = 'settings_audit.retention_days'
    ),
    '500:6',
    'the policy value and revision roll back after alert failure'
);
select is(
    (select count(*)::integer from public.settings_audit_events),
    6,
    'the audit event rolls back after alert failure'
);
select ok(
    not exists (
        select 1
        from public.settings_audit_mutations as mutation
        where mutation.actor_id = 'd4000000-0000-4000-8000-000000000001'
          and mutation.mutation_id = 'd4100000-0000-4000-8000-000000000009'
    ),
    'the mutation receipt rolls back after alert failure'
);
select is(
    (select count(*)::integer from public.superadmin_notifications),
    12,
    'alerts inserted before a later recipient failure also roll back'
);

delete from public.superadmin_notification_preferences
where profile_id = 'd4000000-0000-4000-8000-000000000002';

select throws_ok(
    $$select public.apply_settings_audit_retention(
        'd4000000-0000-4000-8000-000000000001',
        600,
        6,
        'd4100000-0000-4000-8000-000000000010',
        repeat('4', 64),
        null
    )$$,
    '55000',
    'Super Admin notification preference is unavailable',
    'fan-out fails closed for an active Super Admin with no preference row'
);
select is(
    (
        select setting.active_days::text || ':' || setting.revision::text
        from public.app_settings as setting
        where setting.setting_key = 'settings_audit.retention_days'
    ),
    '500:6',
    'a missing preference row rolls back the policy mutation'
);
select is(
    (select count(*)::integer from public.settings_audit_events),
    6,
    'a missing preference row leaves no audit event'
);
select is(
    (select count(*)::integer from public.superadmin_notifications),
    12,
    'a missing preference row leaves no partial alert fan-out'
);
select ok(
    not exists (
        select 1
        from public.settings_audit_mutations as mutation
        where mutation.actor_id = 'd4000000-0000-4000-8000-000000000001'
          and mutation.mutation_id = 'd4100000-0000-4000-8000-000000000010'
    ),
    'a failed missing-preference request leaves no mutation receipt'
);
select is(
    (
        select count(*)::integer
        from public.superadmin_notification_preferences as preference
        where preference.profile_id = 'd4000000-0000-4000-8000-000000000002'
    ),
    0,
    'retention fan-out does not silently repair a missing preference'
);

select * from finish();
rollback;
