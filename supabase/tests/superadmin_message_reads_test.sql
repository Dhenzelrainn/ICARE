begin;

select plan(39);

select ok(
    to_regprocedure(
        'public.list_superadmin_message_recipients(uuid,text,integer,integer)'
    ) is not null,
    'the recipient directory function exists'
);
select ok(
    to_regprocedure(
        'public.list_superadmin_message_conversations(uuid,text,text,integer,integer)'
    ) is not null,
    'the conversation list function exists'
);
select ok(coalesce(has_function_privilege(
    'service_role',
    to_regprocedure(
        'public.list_superadmin_message_recipients(uuid,text,integer,integer)'
    ),
    'execute'
), false), 'the server can query message recipients');
select ok(not coalesce(has_function_privilege(
    'authenticated',
    to_regprocedure(
        'public.list_superadmin_message_recipients(uuid,text,integer,integer)'
    ),
    'execute'
), false), 'signed-in clients cannot query message recipients directly');
select ok(not coalesce(has_function_privilege(
    'anon',
    to_regprocedure(
        'public.list_superadmin_message_recipients(uuid,text,integer,integer)'
    ),
    'execute'
), false), 'anonymous clients cannot query message recipients');
select ok(not coalesce((
    select prosecdef
    from pg_proc
    where oid = to_regprocedure(
        'public.list_superadmin_message_recipients(uuid,text,integer,integer)'
    )
), true), 'the recipient function does not bypass caller privileges');
select ok(coalesce((
    select 'search_path=""' = any(proconfig)
    from pg_proc
    where oid = to_regprocedure(
        'public.list_superadmin_message_recipients(uuid,text,integer,integer)'
    )
), false), 'the recipient function pins an empty search path');
select ok(coalesce(has_function_privilege(
    'service_role',
    to_regprocedure(
        'public.list_superadmin_message_conversations(uuid,text,text,integer,integer)'
    ),
    'execute'
), false), 'the server can list message conversations');
select ok(not coalesce(has_function_privilege(
    'authenticated',
    to_regprocedure(
        'public.list_superadmin_message_conversations(uuid,text,text,integer,integer)'
    ),
    'execute'
), false), 'signed-in clients cannot list conversations directly');
select ok(not coalesce(has_function_privilege(
    'anon',
    to_regprocedure(
        'public.list_superadmin_message_conversations(uuid,text,text,integer,integer)'
    ),
    'execute'
), false), 'anonymous clients cannot list conversations');
select ok(not coalesce((
    select prosecdef
    from pg_proc
    where oid = to_regprocedure(
        'public.list_superadmin_message_conversations(uuid,text,text,integer,integer)'
    )
), true), 'the conversation function does not bypass caller privileges');
select ok(coalesce((
    select 'search_path=""' = any(proconfig)
    from pg_proc
    where oid = to_regprocedure(
        'public.list_superadmin_message_conversations(uuid,text,text,integer,integer)'
    )
), false), 'the conversation function pins an empty search path');
select ok(
    not coalesce(has_column_privilege(
        'service_role', 'public.profiles', 'role', 'select'
    ), true)
    and not coalesce(has_column_privilege(
        'service_role', 'public.profiles', 'status', 'select'
    ), true)
    and not coalesce(has_column_privilege(
        'service_role', 'public.profiles', 'daycare_id', 'select'
    ), true),
    'message lookup functions do not broaden the server profile-table grant'
);
select ok(
    to_regprocedure(
        'public.is_active_superadmin_message_reader(uuid)'
    ) is not null
    and coalesce(has_function_privilege(
        'service_role',
        to_regprocedure(
            'public.is_active_superadmin_message_reader(uuid)'
        ),
        'execute'
    ), false)
    and not coalesce(has_function_privilege(
        'anon',
        to_regprocedure(
            'public.is_active_superadmin_message_reader(uuid)'
        ),
        'execute'
    ), false)
    and not coalesce(has_function_privilege(
        'authenticated',
        to_regprocedure(
            'public.is_active_superadmin_message_reader(uuid)'
        ),
        'execute'
    ), false)
    and not coalesce((
        select prosecdef
        from pg_proc
        where oid = to_regprocedure(
            'public.is_active_superadmin_message_reader(uuid)'
        )
    ), true)
    and coalesce((
        select 'search_path=""' = any(proconfig)
        from pg_proc
        where oid = to_regprocedure(
            'public.is_active_superadmin_message_reader(uuid)'
        )
    ), false),
    'the public active-reader wrapper is a locked-down invoker function'
);
select ok(
    coalesce(has_schema_privilege('service_role', 'private', 'usage'), false)
    and coalesce(has_function_privilege(
        'service_role',
        to_regprocedure(
            'private.is_active_superadmin_message_reader(uuid)'
        ),
        'execute'
    ), false)
    and not coalesce(has_function_privilege(
        'anon',
        to_regprocedure(
            'private.is_active_superadmin_message_reader(uuid)'
        ),
        'execute'
    ), false)
    and not coalesce(has_function_privilege(
        'authenticated',
        to_regprocedure(
            'private.is_active_superadmin_message_reader(uuid)'
        ),
        'execute'
    ), false)
    and coalesce((
        select prosecdef and 'search_path=""' = any(proconfig)
        from pg_proc
        where oid = to_regprocedure(
            'private.is_active_superadmin_message_reader(uuid)'
        )
    ), false),
    'the private active-reader function confines its definer privileges'
);
select ok(
    coalesce(has_schema_privilege('service_role', 'private', 'usage'), false)
    and coalesce(has_function_privilege(
        'service_role',
        to_regprocedure(
            'private.list_superadmin_message_recipients(uuid,text,integer,integer)'
        ),
        'execute'
    ), false)
    and not coalesce(has_function_privilege(
        'anon',
        to_regprocedure(
            'private.list_superadmin_message_recipients(uuid,text,integer,integer)'
        ),
        'execute'
    ), false)
    and not coalesce(has_function_privilege(
        'authenticated',
        to_regprocedure(
            'private.list_superadmin_message_recipients(uuid,text,integer,integer)'
        ),
        'execute'
    ), false)
    and coalesce((
        select prosecdef and 'search_path=""' = any(proconfig)
        from pg_proc
        where oid = to_regprocedure(
            'private.list_superadmin_message_recipients(uuid,text,integer,integer)'
        )
    ), false),
    'the private recipient function confines its definer privileges'
);
select ok(
    coalesce(has_schema_privilege('service_role', 'private', 'usage'), false)
    and coalesce(has_function_privilege(
        'service_role',
        to_regprocedure(
            'private.list_superadmin_message_conversations(uuid,text,text,integer,integer)'
        ),
        'execute'
    ), false)
    and not coalesce(has_function_privilege(
        'anon',
        to_regprocedure(
            'private.list_superadmin_message_conversations(uuid,text,text,integer,integer)'
        ),
        'execute'
    ), false)
    and not coalesce(has_function_privilege(
        'authenticated',
        to_regprocedure(
            'private.list_superadmin_message_conversations(uuid,text,text,integer,integer)'
        ),
        'execute'
    ), false)
    and coalesce((
        select prosecdef and 'search_path=""' = any(proconfig)
        from pg_proc
        where oid = to_regprocedure(
            'private.list_superadmin_message_conversations(uuid,text,text,integer,integer)'
        )
    ), false),
    'the private conversation function confines its definer privileges'
);
insert into auth.users (id, email)
values
    ('10101010-1010-4010-8010-101010101010', 'messages-superadmin@example.test'),
    ('20202020-2020-4020-8020-202020202020', 'messages-admin@example.test'),
    ('30303030-3030-4030-8030-303030303030', 'messages-teacher@example.test'),
    ('40404040-4040-4040-8040-404040404040', 'messages-student@example.test'),
    ('50505050-5050-4050-8050-505050505050', 'messages-other-superadmin@example.test');

insert into public.daycares (id, name, timezone_name)
values (
    '60606060-6060-4060-8060-606060606060',
    'Message Read Test Daycare',
    'Asia/Manila'
);

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('10101010-1010-4010-8010-101010101010',
     'messages.superadmin', 'SuperAdmin', 'active', null),
    ('20202020-2020-4020-8020-202020202020',
     'messages.admin.inactive', 'Admin', 'inactive',
     '60606060-6060-4060-8060-606060606060'),
    ('30303030-3030-4030-8030-303030303030',
     'messages.teacher.archived', 'Teacher', 'archived',
     '60606060-6060-4060-8060-606060606060'),
    ('40404040-4040-4040-8040-404040404040',
     'messages.student.active', 'Student', 'active',
     '60606060-6060-4060-8060-606060606060'),
    ('50505050-5050-4050-8050-505050505050',
     'messages.other.superadmin', 'SuperAdmin', 'archived', null);

select is(
    public.is_active_superadmin_message_reader(
        '10101010-1010-4010-8010-101010101010'
    ),
    true,
    'the active Super Admin passes the message-store identity check'
);
select is(
    public.is_active_superadmin_message_reader(
        '20202020-2020-4020-8020-202020202020'
    ),
    false,
    'an inactive non-Super Admin fails the message-store identity check'
);

select is(
    (select count(*)::integer
     from public.list_superadmin_message_recipients(
         '10101010-1010-4010-8010-101010101010', 'messages.', 0, 100
     )),
    4,
    'recipient lookup includes profiles across roles and statuses'
);
select is(
    (select pg_catalog.string_agg(distinct role, ',' order by role)
     from public.list_superadmin_message_recipients(
         '10101010-1010-4010-8010-101010101010', 'messages.', 0, 100
     )),
    'Admin,Student,SuperAdmin,Teacher',
    'recipient lookup does not filter by role'
);
select is(
    (select pg_catalog.string_agg(distinct status, ',' order by status)
     from public.list_superadmin_message_recipients(
         '10101010-1010-4010-8010-101010101010', 'messages.', 0, 100
     )),
    'active,archived,inactive',
    'recipient lookup does not filter by profile status'
);
select ok(not exists(
    select 1
    from public.list_superadmin_message_recipients(
        '10101010-1010-4010-8010-101010101010', 'messages.', 0, 100
    ) as recipient
    where recipient.id = '10101010-1010-4010-8010-101010101010'
), 'recipient lookup excludes the current Super Admin');
select ok(not exists(
    select 1
    from public.list_superadmin_message_recipients(
        '10101010-1010-4010-8010-101010101010', 'messages.', 0, 100
    ) as recipient
    where pg_catalog.to_jsonb(recipient) ? 'daycare_id'
), 'recipient results expose no daycare field');
select is(
    (select count(*)::integer
     from public.list_superadmin_message_recipients(
         '10101010-1010-4010-8010-101010101010', 'messages.TEACHER', 0, 100
     )),
    1,
    'recipient search is case-insensitive'
);
select is(
    (select count(*)::integer
     from public.list_superadmin_message_recipients(
         '20202020-2020-4020-8020-202020202020', '', 0, 100
     )),
    0,
    'inactive and non-Super Admin callers receive no recipient rows'
);
select is(
    (select count(*)::integer
     from public.list_superadmin_message_recipients(
         '10101010-1010-4010-8010-101010101010', 'messages.', 0, 1
     )),
    2,
    'recipient lookup returns one extra row to signal another page'
);
select is(
    (select username
     from public.list_superadmin_message_recipients(
         '10101010-1010-4010-8010-101010101010', 'messages.', 0, 1
     )
     order by pg_catalog.lower(username), id
     limit 1),
    'messages.admin.inactive',
    'recipient lookup orders usernames deterministically'
);

insert into public.direct_conversations (
    id, participant_a_id, participant_b_id, created_at
)
values
    (
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
        '10101010-1010-4010-8010-101010101010',
        '20202020-2020-4020-8020-202020202020',
        pg_catalog.now() - interval '60 days'
    ),
    (
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2',
        '10101010-1010-4010-8010-101010101010',
        '30303030-3030-4030-8030-303030303030',
        pg_catalog.now() - interval '400 days'
    ),
    (
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3',
        '10101010-1010-4010-8010-101010101010',
        '40404040-4040-4040-8040-404040404040',
        pg_catalog.now() - interval '50 days'
    ),
    (
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa4',
        '10101010-1010-4010-8010-101010101010',
        '50505050-5050-4050-8050-505050505050',
        pg_catalog.now() - interval '366 days'
    );

update public.direct_conversation_members
set archived_at = pg_catalog.now()
where conversation_id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3'
    and profile_id = '10101010-1010-4010-8010-101010101010';

insert into public.direct_messages (
    id, conversation_id, sender_id, client_message_id, body, sent_at
)
values
    (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1',
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
        '10101010-1010-4010-8010-101010101010',
        'cccccccc-cccc-4ccc-8ccc-ccccccccccc1',
        'latest inbox message',
        pg_catalog.now() - interval '1 hour'
    ),
    (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2',
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3',
        '10101010-1010-4010-8010-101010101010',
        'cccccccc-cccc-4ccc-8ccc-ccccccccccc2',
        'archived message',
        pg_catalog.now() - interval '30 minutes'
    ),
    (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb3',
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2',
        '10101010-1010-4010-8010-101010101010',
        'cccccccc-cccc-4ccc-8ccc-ccccccccccc3',
        'expired old message',
        pg_catalog.now() - interval '366 days'
    ),
    (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb4',
        'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2',
        '10101010-1010-4010-8010-101010101010',
        'cccccccc-cccc-4ccc-8ccc-ccccccccccc4',
        'retained recent message',
        pg_catalog.now() - interval '10 days'
    );

select is(
    (select count(*)::integer
     from public.list_superadmin_message_conversations(
         '10101010-1010-4010-8010-101010101010', 'inbox', '', 0, 100
     )),
    2,
    'Inbox listing excludes archived and expired empty conversations'
);
select is(
    (select count(*)::integer
     from public.list_superadmin_message_conversations(
         '10101010-1010-4010-8010-101010101010', 'archive', '', 0, 100
     )),
    1,
    'Archive listing returns only this participant’s archived conversation'
);
select is(
    (select pg_catalog.string_agg(
         recipient->>'username', ',' order by last_activity_at desc, conversation_id desc
     )
     from public.list_superadmin_message_conversations(
         '10101010-1010-4010-8010-101010101010', 'inbox', '', 0, 100
     )),
    'messages.admin.inactive,messages.teacher.archived',
    'Inbox is ordered by latest activity'
);
select ok(not exists(
    select 1
    from public.list_superadmin_message_conversations(
        '10101010-1010-4010-8010-101010101010', 'inbox', '', 0, 100
    )
    where conversation_id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa4'
), 'an empty conversation past retention stops appearing before cleanup');
select is(
    (select last_message->>'text'
     from public.list_superadmin_message_conversations(
         '10101010-1010-4010-8010-101010101010', 'inbox', 'admin', 0, 100
     )
     where conversation_id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1'),
    'latest inbox message',
    'conversation rows contain the latest persisted message preview'
);
select is(
    (select last_message->>'text'
     from public.list_superadmin_message_conversations(
         '10101010-1010-4010-8010-101010101010', 'inbox', 'teacher', 0, 100
     )
     where conversation_id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2'),
    'retained recent message',
    'conversation previews ignore messages past their retention cutoff'
);
select is(
    (select count(*)::integer
     from public.list_superadmin_message_conversations(
         '10101010-1010-4010-8010-101010101010', 'inbox', 'student', 0, 100
     )),
    0,
    'Inbox conversation search cannot return archived conversations'
);
select is(
    (select count(*)::integer
     from public.list_superadmin_message_recipients(
         '10101010-1010-4010-8010-101010101010', 'messages.student', 0, 100
     )),
    1,
    'recipient search still finds a profile with an archived conversation'
);
select is(
    (select count(*)::integer
     from public.list_superadmin_message_conversations(
         '20202020-2020-4020-8020-202020202020', 'inbox', '', 0, 100
     )),
    0,
    'inactive and non-Super Admin callers receive no conversations'
);
select throws_ok(
    $$
        select *
        from public.list_superadmin_message_conversations(
            '10101010-1010-4010-8010-101010101010', 'all', '', 0, 20
        )
    $$,
    '22023',
    null,
    'conversation listing rejects an invalid folder'
);
select throws_ok(
    $$
        select *
        from public.list_superadmin_message_recipients(
            '10101010-1010-4010-8010-101010101010', '', 0, 101
        )
    $$,
    '22023',
    null,
    'recipient listing rejects an over-limit page size'
);

select * from finish();
rollback;
