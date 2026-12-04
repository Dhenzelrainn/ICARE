begin;
select plan(34);

select ok(
    to_regprocedure('public.list_superadmin_notifications(uuid,text)') is not null,
    'the recipient-scoped notification list RPC exists'
);
select ok(
    to_regprocedure('public.mark_superadmin_notification_read(uuid,uuid)') is not null,
    'the recipient-scoped mark-read RPC exists'
);
select ok(
    coalesce(has_function_privilege(
        'service_role',
        to_regprocedure('public.list_superadmin_notifications(uuid,text)'),
        'EXECUTE'
    ), false),
    'Flask service role can execute the notification list RPC'
);
select ok(
    coalesce(has_function_privilege(
        'service_role',
        to_regprocedure('public.mark_superadmin_notification_read(uuid,uuid)'),
        'EXECUTE'
    ), false),
    'Flask service role can execute the mark-read RPC'
);
select ok(
    not coalesce(has_function_privilege(
        'anon',
        to_regprocedure('public.list_superadmin_notifications(uuid,text)'),
        'EXECUTE'
    ), false)
    and not coalesce(has_function_privilege(
        'authenticated',
        to_regprocedure('public.list_superadmin_notifications(uuid,text)'),
        'EXECUTE'
    ), false),
    'browser roles cannot execute the notification list RPC'
);
select ok(
    not coalesce(has_function_privilege(
        'anon',
        to_regprocedure('public.mark_superadmin_notification_read(uuid,uuid)'),
        'EXECUTE'
    ), false)
    and not coalesce(has_function_privilege(
        'authenticated',
        to_regprocedure('public.mark_superadmin_notification_read(uuid,uuid)'),
        'EXECUTE'
    ), false),
    'browser roles cannot execute the mark-read RPC'
);

insert into auth.users (id, email)
values
    ('d5000000-0000-4000-8000-000000000001', 'notifications-reads-first@example.test'),
    ('d5000000-0000-4000-8000-000000000002', 'notifications-reads-second@example.test'),
    ('d5000000-0000-4000-8000-000000000003', 'notifications-reads-inactive@example.test'),
    ('d5000000-0000-4000-8000-000000000004', 'notifications-reads-admin@example.test'),
    ('d5000000-0000-4000-8000-000000000005', 'notifications-reads-empty@example.test');

insert into public.daycares (id, name, timezone_name)
values ('d5000000-0000-4000-8000-000000000010', 'Notifications reads test daycare', 'UTC');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('d5000000-0000-4000-8000-000000000001', 'notifications.reads.first', 'SuperAdmin', 'active', null),
    ('d5000000-0000-4000-8000-000000000002', 'notifications.reads.second', 'SuperAdmin', 'active', null),
    ('d5000000-0000-4000-8000-000000000003', 'notifications.reads.inactive', 'SuperAdmin', 'inactive', null),
    ('d5000000-0000-4000-8000-000000000004', 'notifications.reads.admin', 'Admin', 'active',
        'd5000000-0000-4000-8000-000000000010'),
    ('d5000000-0000-4000-8000-000000000005', 'notifications.reads.empty', 'SuperAdmin', 'active', null);

create function pg_temp.list_notification_page(
    p_actor_id uuid,
    p_cursor text
)
returns jsonb
language plpgsql
as $function$
declare
    v_result jsonb;
begin
    execute
        'select public.list_superadmin_notifications($1, $2)'
        into v_result
        using p_actor_id, p_cursor;
    return v_result;
exception
    when undefined_function then
        return null;
end;
$function$;

create function pg_temp.mark_notification_read(
    p_actor_id uuid,
    p_notification_id uuid
)
returns jsonb
language plpgsql
as $function$
declare
    v_result jsonb;
begin
    execute
        'select public.mark_superadmin_notification_read($1, $2)'
        into v_result
        using p_actor_id, p_notification_id;
    return v_result;
exception
    when undefined_function then
        return null;
end;
$function$;

do $seed$
declare
    v_index integer;
    v_mutation_id uuid;
    v_event_id uuid;
    v_first_event_id uuid;
begin
    for v_index in 1..25 loop
        v_mutation_id := pg_catalog.gen_random_uuid();
        v_event_id := pg_catalog.gen_random_uuid();

        insert into public.settings_audit_mutations (
            actor_id,
            mutation_id,
            request_digest,
            retention_days,
            expected_revision,
            response
        ) values (
            'd5000000-0000-4000-8000-000000000001',
            v_mutation_id,
            pg_catalog.repeat('a', 64),
            365,
            0,
            '{}'::jsonb
        );

        insert into public.settings_audit_events (
            id,
            actor_id,
            actor_name,
            actor_role,
            action_key,
            setting_key,
            before_value,
            after_value,
            mutation_id
        ) values (
            v_event_id,
            'd5000000-0000-4000-8000-000000000001',
            'notifications.reads.first',
            'SuperAdmin',
            'settings.changed',
            'settings_audit.retention_days',
            '{}'::jsonb,
            '{}'::jsonb,
            v_mutation_id
        );

        insert into public.superadmin_notifications (
            recipient_profile_id,
            source_event_id,
            event_key,
            summary,
            created_at,
            read_at
        ) values (
            'd5000000-0000-4000-8000-000000000001',
            v_event_id,
            'settings_audit_retention_changed',
            'Retention update ' || v_index::text,
            '2026-12-03 12:00:00+00'::timestamptz,
            case
                when v_index <= 3 then '2026-12-03 12:01:00+00'::timestamptz
                else null
            end
        );

        if v_index = 1 then
            v_first_event_id := v_event_id;
        end if;
    end loop;

    insert into public.superadmin_notifications (
        recipient_profile_id,
        source_event_id,
        event_key,
        summary,
        created_at
    ) values (
        'd5000000-0000-4000-8000-000000000002',
        v_first_event_id,
        'settings_audit_retention_changed',
        'Separate recipient alert',
        '2026-12-03 12:00:00+00'::timestamptz
    );
end;
$seed$;

create temporary table _notification_page_one as
select pg_temp.list_notification_page(
    'd5000000-0000-4000-8000-000000000001',
    null
) as result;

select is(
    jsonb_array_length(result -> 'items'),
    20,
    'the first page is capped at 20 recipient-owned alerts'
)
from _notification_page_one;
select is(
    (result ->> 'unread_count')::integer,
    22,
    'the unread count includes unread alerts beyond the current page'
)
from _notification_page_one;
select ok(
    result ->> 'next_cursor' ~ '^v1\.[A-Za-z0-9_-]+$',
    'the next-page cursor is opaque and versioned'
)
from _notification_page_one;
select is(
    (
        select count(*)::integer
        from pg_catalog.jsonb_object_keys(
            (select result -> 'items' -> 0 from _notification_page_one)
        )
    ),
    6,
    'list items contain only the approved six fields'
);
select ok(
    (
        with page as (
            select
                item.ordinality,
                (item.value ->> 'created_at')::timestamptz as created_at,
                (item.value ->> 'id')::uuid as notification_id
            from _notification_page_one as response
            cross join lateral pg_catalog.jsonb_array_elements(
                response.result -> 'items'
            ) with ordinality as item(value, ordinality)
        )
        select pg_catalog.bool_and(
            (older.created_at, older.notification_id)
                > (newer.created_at, newer.notification_id)
        )
        from page as older
        join page as newer
            on newer.ordinality = older.ordinality + 1
    ),
    'alerts are ordered by descending creation time and ID'
);

create temporary table _notification_page_two as
select pg_temp.list_notification_page(
    'd5000000-0000-4000-8000-000000000001',
    (select result ->> 'next_cursor' from _notification_page_one)
) as result;

select is(
    jsonb_array_length(result -> 'items'),
    5,
    'the cursor continues strictly after the first 20 tied timestamps'
)
from _notification_page_two;
select ok(
    result -> 'next_cursor' = 'null'::jsonb,
    'the final page has no next cursor'
)
from _notification_page_two;
select is(
    (result ->> 'unread_count')::integer,
    22,
    'later pages return the same total unread count'
)
from _notification_page_two;
select ok(
    (
        select (
            (first_page.result -> 'items' -> 19 ->> 'created_at')::timestamptz,
            (first_page.result -> 'items' -> 19 ->> 'id')::uuid
        ) > (
            (second_page.result -> 'items' -> 0 ->> 'created_at')::timestamptz,
            (second_page.result -> 'items' -> 0 ->> 'id')::uuid
        )
        from _notification_page_one as first_page
        cross join _notification_page_two as second_page
    ),
    'the cursor boundary is strict on the full timestamp-and-ID tuple'
);
select is(
    (
        with all_pages as (
            select item.value ->> 'id' as notification_id
            from _notification_page_one as response
            cross join lateral pg_catalog.jsonb_array_elements(
                response.result -> 'items'
            ) as item(value)
            union all
            select item.value ->> 'id' as notification_id
            from _notification_page_two as response
            cross join lateral pg_catalog.jsonb_array_elements(
                response.result -> 'items'
            ) as item(value)
        )
        select pg_catalog.count(distinct notification_id)::integer
        from all_pages
    ),
    25,
    'the two pages contain all 25 alerts without duplicates'
);

create temporary table _notification_second_recipient_page as
select pg_temp.list_notification_page(
    'd5000000-0000-4000-8000-000000000002',
    null
) as result;

select is(
    jsonb_array_length(result -> 'items'),
    1,
    'a second Super Admin sees only their own alert'
)
from _notification_second_recipient_page;
select is(
    (result ->> 'unread_count')::integer,
    1,
    'the unread count is scoped to the current recipient'
)
from _notification_second_recipient_page;

select throws_ok(
    $$select pg_temp.list_notification_page(
        'd5000000-0000-4000-8000-000000000001',
        'invalid'
    )$$,
    '22023',
    'invalid notification cursor',
    'a cursor without the supported version is rejected'
);
select throws_ok(
    $$select pg_temp.list_notification_page(
        'd5000000-0000-4000-8000-000000000001',
        'v1.YQ'
    )$$,
    '22023',
    'invalid notification cursor',
    'a cursor with malformed encoded content is rejected'
);
select throws_ok(
    $$select pg_temp.list_notification_page(
        'd5000000-0000-4000-8000-000000000003',
        null
    )$$,
    '42501',
    'active Super Admin required',
    'an inactive Super Admin cannot list alerts'
);
select throws_ok(
    $$select pg_temp.list_notification_page(
        'd5000000-0000-4000-8000-000000000004',
        null
    )$$,
    '42501',
    'active Super Admin required',
    'an Admin cannot list alerts'
);

create temporary table _notification_mark_target as
select notification.id
from public.superadmin_notifications as notification
where notification.recipient_profile_id = 'd5000000-0000-4000-8000-000000000001'
  and notification.read_at is null
order by notification.created_at desc, notification.id desc
limit 1;

create temporary table _notification_mark_first as
select pg_temp.mark_notification_read(
    'd5000000-0000-4000-8000-000000000001',
    id
) as result
from _notification_mark_target;

select is(
    (result ->> 'id')::uuid,
    (select id from _notification_mark_target),
    'mark-read identifies the recipient-owned notification'
)
from _notification_mark_first;
select ok(
    (select result ->> 'read_at' is not null from _notification_mark_first),
    'mark-read sets a server-generated read timestamp'
);

create temporary table _notification_mark_repeat as
select pg_temp.mark_notification_read(
    'd5000000-0000-4000-8000-000000000001',
    id
) as result
from _notification_mark_target;

select is(
    (select result ->> 'read_at' from _notification_mark_repeat),
    (select result ->> 'read_at' from _notification_mark_first),
    'repeating mark-read preserves the original read timestamp'
);
select is(
    (
        select (result ->> 'unread_count')::integer
        from pg_temp.list_notification_page(
            'd5000000-0000-4000-8000-000000000001',
            null
        ) as result
    ),
    21,
    'mark-read decrements the recipient unread count exactly once'
);

select throws_ok(
    $$select pg_temp.mark_notification_read(
        'd5000000-0000-4000-8000-000000000002',
        (select id from _notification_mark_target)
    )$$,
    'P0002',
    'Notification not found',
    'another profile cannot mark this notification read'
);
select throws_ok(
    $$select pg_temp.mark_notification_read(
        'd5000000-0000-4000-8000-000000000001',
        'd5000000-0000-4000-8000-000000009999'
    )$$,
    'P0002',
    'Notification not found',
    'an unknown notification returns the same not-found result'
);
select ok(
    (
        select notification.read_at = (
            select (result ->> 'read_at')::timestamptz
            from _notification_mark_first
        )
        from public.superadmin_notifications as notification
        join _notification_mark_target as target
            on target.id = notification.id
    ),
    'a cross-profile mark-read attempt leaves the original read timestamp unchanged'
);
select throws_ok(
    $$select pg_temp.mark_notification_read(
        'd5000000-0000-4000-8000-000000000003',
        (select id from _notification_mark_target)
    )$$,
    '42501',
    'active Super Admin required',
    'an inactive Super Admin cannot mark an alert read'
);
select throws_ok(
    $$select pg_temp.mark_notification_read(
        'd5000000-0000-4000-8000-000000000004',
        (select id from _notification_mark_target)
    )$$,
    '42501',
    'active Super Admin required',
    'an Admin cannot mark an alert read'
);

select pg_temp.mark_notification_read(
    'd5000000-0000-4000-8000-000000000002',
    (
        select notification.id
        from public.superadmin_notifications as notification
        where notification.recipient_profile_id
            = 'd5000000-0000-4000-8000-000000000002'
    )
);

create temporary table _notification_second_recipient_empty_page as
select pg_temp.list_notification_page(
    'd5000000-0000-4000-8000-000000000005',
    null
) as result;

select is(
    jsonb_array_length(result -> 'items'),
    0,
    'a recipient with no unread alerts gets an empty page'
)
from _notification_second_recipient_empty_page;
select is(
    (result ->> 'unread_count')::integer,
    0,
    'an empty recipient feed has zero unread alerts'
)
from _notification_second_recipient_empty_page;
select ok(
    result -> 'next_cursor' = 'null'::jsonb,
    'an empty page has no next cursor'
)
from _notification_second_recipient_empty_page;

select * from finish();
rollback;
