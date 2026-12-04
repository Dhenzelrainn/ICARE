begin;

select plan(17);

select ok(
    to_regprocedure(
        'public.list_superadmin_message_events(uuid,timestamp with time zone,uuid,integer)'
    ) is not null,
    'the bounded message-event catch-up function exists'
);
select ok(coalesce(has_function_privilege(
    'service_role',
    to_regprocedure(
        'public.list_superadmin_message_events(uuid,timestamp with time zone,uuid,integer)'
    ),
    'execute'
), false), 'the Flask service can recover message events');
select ok(not coalesce(has_function_privilege(
    'authenticated',
    to_regprocedure(
        'public.list_superadmin_message_events(uuid,timestamp with time zone,uuid,integer)'
    ),
    'execute'
), true), 'signed-in clients cannot recover message events directly');
select ok(not coalesce(has_function_privilege(
    'anon',
    to_regprocedure(
        'public.list_superadmin_message_events(uuid,timestamp with time zone,uuid,integer)'
    ),
    'execute'
), true), 'anonymous clients cannot recover message events');
select ok(not coalesce((
    select prosecdef
    from pg_proc
    where oid = to_regprocedure(
        'public.list_superadmin_message_events(uuid,timestamp with time zone,uuid,integer)'
    )
), true), 'event catch-up does not bypass caller privileges');
select ok(coalesce((
    select 'search_path=""' = any(proconfig)
    from pg_proc
    where oid = to_regprocedure(
        'public.list_superadmin_message_events(uuid,timestamp with time zone,uuid,integer)'
    )
), false), 'event catch-up pins an empty search path');
select is(
    pg_get_function_result(to_regprocedure(
        'public.list_superadmin_message_events(uuid,timestamp with time zone,uuid,integer)'
    )),
    'TABLE(message_id uuid, conversation_id uuid, sent_at timestamp with time zone)',
    'event catch-up returns only message identifiers and cursor time'
);
select ok(coalesce(position(
    'icare:direct-message-event-order:'
    in pg_get_functiondef(to_regprocedure(
        'public.send_direct_message(uuid,uuid,uuid,text)'
    ))
) > 0, false), 'message sends serialize event cursor ordering per participant');
select ok(coalesce(has_function_privilege(
    'service_role',
    to_regprocedure('public.send_direct_message(uuid,uuid,uuid,text)'),
    'execute'
), false), 'the Flask service retains transactional send access');
select ok(not coalesce(has_function_privilege(
    'anon',
    to_regprocedure('public.send_direct_message(uuid,uuid,uuid,text)'),
    'execute'
), true) and not coalesce(has_function_privilege(
    'authenticated',
    to_regprocedure('public.send_direct_message(uuid,uuid,uuid,text)'),
    'execute'
), true), 'event-order serialization does not broaden send access');

insert into auth.users (id, email)
values
    ('10000000-0000-4000-8000-000000000001', 'events-superadmin@example.test'),
    ('20000000-0000-4000-8000-000000000002', 'events-admin@example.test'),
    ('30000000-0000-4000-8000-000000000003', 'events-other-superadmin@example.test'),
    ('40000000-0000-4000-8000-000000000004', 'events-student@example.test'),
    ('50000000-0000-4000-8000-000000000005', 'events-inactive@example.test');

insert into public.daycares (id, name, timezone_name)
values (
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    'Message Events Test Daycare',
    'Asia/Manila'
);

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('10000000-0000-4000-8000-000000000001',
     'events.superadmin', 'SuperAdmin', 'active', null),
    ('20000000-0000-4000-8000-000000000002',
     'events.admin', 'Admin', 'active',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('30000000-0000-4000-8000-000000000003',
     'events.other.superadmin', 'SuperAdmin', 'active', null),
    ('40000000-0000-4000-8000-000000000004',
     'events.student', 'Student', 'active',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('50000000-0000-4000-8000-000000000005',
     'events.inactive', 'SuperAdmin', 'inactive', null);

insert into public.direct_conversations (
    id, participant_a_id, participant_b_id
)
values
    (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
        '10000000-0000-4000-8000-000000000001',
        '20000000-0000-4000-8000-000000000002'
    ),
    (
        'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
        '30000000-0000-4000-8000-000000000003',
        '40000000-0000-4000-8000-000000000004'
    );

select set_config(
    'opencode.superadmin_message_events_test_now',
    clock_timestamp()::text,
    true
);
insert into public.direct_messages (
    id, conversation_id, sender_id, client_message_id, message_type, body, sent_at
)
values
    (
        '10000000-0000-4000-8000-000000000011',
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
        '10000000-0000-4000-8000-000000000001',
        '10000000-0000-4000-8000-000000000021',
        'text', 'cursor', current_setting(
            'opencode.superadmin_message_events_test_now'
        )::timestamptz - interval '1 minute'
    ),
    (
        '20000000-0000-4000-8000-000000000012',
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
        '20000000-0000-4000-8000-000000000002',
        '20000000-0000-4000-8000-000000000022',
        'text', 'same-time next', current_setting(
            'opencode.superadmin_message_events_test_now'
        )::timestamptz - interval '1 minute'
    ),
    (
        '30000000-0000-4000-8000-000000000013',
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
        '10000000-0000-4000-8000-000000000001',
        '30000000-0000-4000-8000-000000000023',
        'text', 'later message', current_setting(
            'opencode.superadmin_message_events_test_now'
        )::timestamptz - interval '30 seconds'
    ),
    (
        '40000000-0000-4000-8000-000000000014',
        'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
        '30000000-0000-4000-8000-000000000003',
        '40000000-0000-4000-8000-000000000024',
        'text', 'unrelated conversation', current_setting(
            'opencode.superadmin_message_events_test_now'
        )::timestamptz
    ),
    (
        '50000000-0000-4000-8000-000000000015',
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
        '20000000-0000-4000-8000-000000000002',
        '50000000-0000-4000-8000-000000000025',
        'text', 'expired', current_setting(
            'opencode.superadmin_message_events_test_now'
        )::timestamptz - interval '365 days 1 second'
    );

select is(
    (
        select message_id
        from public.list_superadmin_message_events(
            '10000000-0000-4000-8000-000000000001',
            null,
            null,
            1
        )
    ),
    '30000000-0000-4000-8000-000000000013'::uuid,
    'a new stream can establish its replay baseline without replaying history'
);
select is(
    (
        select array_agg(message_id order by sent_at, message_id)
        from public.list_superadmin_message_events(
            '10000000-0000-4000-8000-000000000001',
            current_setting(
                'opencode.superadmin_message_events_test_now'
            )::timestamptz - interval '1 minute',
            '10000000-0000-4000-8000-000000000011',
            1
        )
    ),
    array[
        '20000000-0000-4000-8000-000000000012'::uuid,
        '30000000-0000-4000-8000-000000000013'::uuid
    ],
    'catch-up uses a stable timestamp/ID cursor and participant membership'
);
select is(
    (
        select count(*)::integer
        from public.list_superadmin_message_events(
            '10000000-0000-4000-8000-000000000001',
            current_setting(
                'opencode.superadmin_message_events_test_now'
            )::timestamptz - interval '1 minute',
            '10000000-0000-4000-8000-000000000011',
            1
        )
    ),
    2,
    'catch-up returns one extra bounded row so Flask can detect another page'
);
select is(
    (
        select count(*)::integer
        from public.list_superadmin_message_events(
            '50000000-0000-4000-8000-000000000005',
            current_setting(
                'opencode.superadmin_message_events_test_now'
            )::timestamptz - interval '1 minute',
            '10000000-0000-4000-8000-000000000011',
            10
        )
    ),
    0,
    'inactive Super Admin identities cannot recover message events'
);
select is(
    (
        select array_agg(message_id order by sent_at, message_id)
        from public.list_superadmin_message_events(
            '30000000-0000-4000-8000-000000000003',
            current_setting(
                'opencode.superadmin_message_events_test_now'
            )::timestamptz - interval '1 minute',
            '10000000-0000-4000-8000-000000000011',
            10
        )
    ),
    array['40000000-0000-4000-8000-000000000014'::uuid],
    'catch-up returns only the requesting profile’s member conversation events'
);
select throws_ok(
    $$
        select *
        from public.list_superadmin_message_events(
            '10000000-0000-4000-8000-000000000001',
            current_timestamp,
            '10000000-0000-4000-8000-000000000011',
            101
        )
    $$,
    '22023',
    null,
    'catch-up rejects unbounded page sizes'
);
select throws_ok(
    $$
        select *
        from public.list_superadmin_message_events(
            '10000000-0000-4000-8000-000000000001',
            current_timestamp,
            null,
            10
        )
    $$,
    '22023',
    null,
    'catch-up rejects a cursor with only one component'
);

select * from finish();
rollback;
