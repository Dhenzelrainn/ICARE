begin;

select plan(78);

select ok(
    to_regclass('public.direct_conversations') is not null,
    'the direct-message conversation table exists'
);
select ok(
    to_regclass('public.direct_conversation_members') is not null,
    'the direct-message membership table exists'
);
select ok(
    to_regclass('public.direct_messages') is not null,
    'the direct-message table exists'
);

select ok(coalesce((
    select relrowsecurity
    from pg_class
    where oid = to_regclass('public.direct_conversations')
), false), 'conversation row-level security is enabled');
select ok(coalesce((
    select relrowsecurity
    from pg_class
    where oid = to_regclass('public.direct_conversation_members')
), false), 'membership row-level security is enabled');
select ok(coalesce((
    select relrowsecurity
    from pg_class
    where oid = to_regclass('public.direct_messages')
), false), 'message row-level security is enabled');

select ok(not coalesce(has_table_privilege(
    'anon', to_regclass('public.direct_conversations'),
    'select,insert,update,delete'
), true), 'anonymous clients cannot access conversations directly');
select ok(not coalesce(has_table_privilege(
    'anon', to_regclass('public.direct_conversation_members'),
    'select,insert,update,delete'
), true), 'anonymous clients cannot access memberships directly');
select ok(not coalesce(has_table_privilege(
    'anon', to_regclass('public.direct_messages'),
    'select,insert,update,delete'
), true), 'anonymous clients cannot access messages directly');
select ok(not coalesce(has_table_privilege(
    'authenticated', to_regclass('public.direct_conversations'),
    'select,insert,update,delete'
), true), 'signed-in clients cannot access conversations directly');
select ok(not coalesce(has_table_privilege(
    'authenticated', to_regclass('public.direct_conversation_members'),
    'select,insert,update,delete'
), true), 'signed-in clients cannot access memberships directly');
select ok(not coalesce(has_table_privilege(
    'authenticated', to_regclass('public.direct_messages'),
    'select,insert,update,delete'
), true), 'signed-in clients cannot access messages directly');
select ok(
    coalesce(has_table_privilege(
        'service_role', to_regclass('public.direct_conversations'),
        'select,insert'
    ), false),
    'the Flask service can read and create conversations'
);
select ok(
    coalesce(has_table_privilege(
        'service_role', to_regclass('public.direct_conversation_members'),
        'select,insert,update'
    ), false),
    'the Flask service can read and update membership state'
);
select ok(
    coalesce(has_table_privilege(
        'service_role', to_regclass('public.direct_messages'),
        'select,insert'
    ), false),
    'the Flask service can read and create messages'
);
select ok(not coalesce(has_table_privilege(
    'service_role', to_regclass('public.direct_messages'), 'delete'
), true), 'the Flask API cannot delete messages directly');
select ok(not coalesce(has_table_privilege(
    'service_role', to_regclass('public.direct_messages'), 'update'
), true), 'the V1 API cannot update message status directly');

select ok(exists(
    select 1 from pg_constraint
    where conrelid = to_regclass('public.direct_conversations')
        and conname = 'direct_conversations_participant_order_check'
), 'conversation participants have a canonical order');
select ok(exists(
    select 1 from pg_constraint
    where conrelid = to_regclass('public.direct_conversations')
        and conname = 'direct_conversations_participant_pair_unique'
), 'each unordered participant pair has one conversation');
select ok(exists(
    select 1 from pg_constraint
    where conrelid = to_regclass('public.direct_conversation_members')
        and conname = 'direct_conversation_members_pkey'
), 'a profile can appear once in a conversation');
select ok(exists(
    select 1 from pg_constraint
    where conrelid = to_regclass('public.direct_messages')
        and conname = 'direct_messages_sender_membership_fkey'
), 'a message sender must belong to the conversation');
select ok(exists(
    select 1 from pg_constraint
    where conrelid = to_regclass('public.direct_messages')
        and conname = 'direct_messages_sender_client_message_unique'
), 'a sender client-message ID is unique');
select ok(exists(
    select 1 from pg_constraint
    where conrelid = to_regclass('public.direct_messages')
        and conname = 'direct_messages_text_check'
), 'text messages are nonblank and bounded');
select ok(exists(
    select 1 from pg_constraint
    where conrelid = to_regclass('public.direct_messages')
        and conname = 'direct_messages_status_order_check'
), 'future delivery and seen timestamps are ordered');
select ok(exists(
    select 1
    from pg_attribute
    where attrelid = to_regclass('public.direct_messages')
        and attname = 'delivered_at'
        and not attisdropped
), 'messages reserve a nullable delivered timestamp');
select ok(exists(
    select 1
    from pg_attribute
    where attrelid = to_regclass('public.direct_messages')
        and attname = 'seen_at'
        and not attisdropped
), 'messages reserve a nullable seen timestamp');
select ok(
    to_regclass('public.direct_messages_conversation_sent_idx') is not null,
    'message history has a conversation/time index'
);
select ok(
    to_regclass('public.direct_conversation_members_profile_idx') is not null,
    'conversation lookup has a profile index'
);
select ok(exists(
    select 1 from pg_trigger
    where tgrelid = to_regclass('public.direct_conversations')
        and tgname = 'direct_conversations_create_members'
        and not tgisinternal
), 'creating a conversation creates its two participant memberships');
select ok(exists(
    select 1 from pg_trigger
    where tgrelid = to_regclass('public.direct_conversation_members')
        and tgname = 'direct_conversation_members_validate'
        and not tgisinternal
), 'membership cannot add a third participant');
select ok(
    to_regprocedure(
        'public.send_direct_message(uuid,uuid,uuid,text)'
    ) is not null,
    'the transactional send function exists'
);
select ok(coalesce(has_function_privilege(
    'service_role',
    to_regprocedure('public.send_direct_message(uuid,uuid,uuid,text)'),
    'execute'
), false), 'the Flask service can send transactionally');
select ok(not coalesce(has_function_privilege(
    'anon',
    to_regprocedure('public.send_direct_message(uuid,uuid,uuid,text)'),
    'execute'
), false), 'anonymous clients cannot execute the send function');
select ok(not coalesce(has_function_privilege(
    'authenticated',
    to_regprocedure('public.send_direct_message(uuid,uuid,uuid,text)'),
    'execute'
), false), 'signed-in clients cannot execute the send function');
select ok(not coalesce((
    select prosecdef
    from pg_proc
    where oid = to_regprocedure(
        'public.send_direct_message(uuid,uuid,uuid,text)'
    )
), true), 'the send function does not bypass caller privileges');
select ok(coalesce((
    select 'search_path=""' = any(proconfig)
    from pg_proc
    where oid = to_regprocedure(
        'public.send_direct_message(uuid,uuid,uuid,text)'
    )
), false), 'the send function pins an empty search path');
select ok(
    to_regprocedure(
        'public.delete_expired_direct_messages(timestamp with time zone)'
    ) is not null,
    'the message retention function exists'
);
select ok(not coalesce(has_function_privilege(
    'anon',
    to_regprocedure(
        'public.delete_expired_direct_messages(timestamp with time zone)'
    ),
    'execute'
), false), 'anonymous clients cannot run message retention');
select ok(not coalesce(has_function_privilege(
    'authenticated',
    to_regprocedure(
        'public.delete_expired_direct_messages(timestamp with time zone)'
    ),
    'execute'
), false), 'signed-in clients cannot run message retention');
select ok(not coalesce(has_function_privilege(
    'service_role',
    to_regprocedure(
        'public.delete_expired_direct_messages(timestamp with time zone)'
    ),
    'execute'
), false), 'the API role cannot run message retention directly');
select ok(not coalesce((
    select prosecdef
    from pg_proc
    where oid = to_regprocedure(
        'public.delete_expired_direct_messages(timestamp with time zone)'
    )
), true), 'the retention function does not bypass caller privileges');
select ok(coalesce((
    select 'search_path=""' = any(proconfig)
    from pg_proc
    where oid = to_regprocedure(
        'public.delete_expired_direct_messages(timestamp with time zone)'
    )
), false), 'the retention function pins an empty search path');
select ok(
    to_regclass('public.direct_messages_sent_at_idx') is not null,
    'retention can find old messages by sent time'
);
select ok(exists(
    select 1
    from cron.job
    where jobname = 'icare-superadmin-message-retention'
        and active
), 'the message retention job is scheduled');

insert into auth.users (id, email)
values
    ('11111111-1111-4111-8111-111111111111', 'dm-superadmin@example.test'),
    ('22222222-2222-4222-8222-222222222222', 'dm-inactive@example.test'),
    ('33333333-3333-4333-8333-333333333333', 'dm-nonmember@example.test'),
    ('44444444-4444-4444-8444-444444444444', 'dm-atomic@example.test');

insert into public.daycares (id, name, timezone_name)
values (
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    'Direct Messages Test Daycare',
    'Asia/Manila'
);

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('11111111-1111-4111-8111-111111111111',
     'dm.superadmin', 'SuperAdmin', 'active', null),
    ('22222222-2222-4222-8222-222222222222',
     'dm.inactive', 'Admin', 'inactive',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('33333333-3333-4333-8333-333333333333',
     'dm.nonmember', 'Student', 'archived',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('44444444-4444-4444-8444-444444444444',
     'dm.atomic', 'Admin', 'inactive',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa');

insert into public.direct_conversations (
    id, participant_a_id, participant_b_id
)
values (
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
    '11111111-1111-4111-8111-111111111111',
    '22222222-2222-4222-8222-222222222222'
);

select is(
    (select count(*)::integer
     from public.direct_conversation_members
     where conversation_id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'),
    2,
    'a direct conversation has exactly two memberships'
);
select ok(exists(
    select 1 from public.direct_conversation_members
    where conversation_id = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
        and profile_id = '22222222-2222-4222-8222-222222222222'
        and archived_at is null
), 'inactive profiles can be conversation participants');
select throws_ok(
    $$
        insert into public.direct_conversations (
            id, participant_a_id, participant_b_id
        ) values (
            'cccccccc-cccc-4ccc-8ccc-cccccccccccc',
            '22222222-2222-4222-8222-222222222222',
            '11111111-1111-4111-8111-111111111111'
        )
    $$,
    '23514',
    null,
    'reversed participant order is rejected'
);
select throws_ok(
    $$
        insert into public.direct_conversations (
            id, participant_a_id, participant_b_id
        ) values (
            'dddddddd-dddd-4ddd-8ddd-dddddddddddd',
            '11111111-1111-4111-8111-111111111111',
            '11111111-1111-4111-8111-111111111111'
        )
    $$,
    '23514',
    null,
    'self-conversations are rejected'
);
select throws_ok(
    $$
        insert into public.direct_conversations (
            id, participant_a_id, participant_b_id
        ) values (
            'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee',
            '11111111-1111-4111-8111-111111111111',
            '22222222-2222-4222-8222-222222222222'
        )
    $$,
    '23505',
    null,
    'duplicate participant pairs are rejected'
);
select throws_ok(
    $$
        insert into public.direct_conversation_members (
            conversation_id, profile_id
        ) values (
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            '33333333-3333-4333-8333-333333333333'
        )
    $$,
    '23514',
    null,
    'a third profile cannot join a direct conversation'
);

insert into public.direct_messages (
    id, conversation_id, sender_id, client_message_id, message_type, body
)
values (
    'ffffffff-ffff-4fff-8fff-ffffffffffff',
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
    '11111111-1111-4111-8111-111111111111',
    '99999999-9999-4999-8999-999999999999',
    'text',
    'Hello'
);
select ok((
    select sent_at is not null
        and delivered_at is null
        and seen_at is null
    from public.direct_messages
    where id = 'ffffffff-ffff-4fff-8fff-ffffffffffff'
), 'a committed text message starts as sent only');
select throws_ok(
    $$
        insert into public.direct_messages (
            conversation_id, sender_id, client_message_id, message_type, body
        ) values (
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            '11111111-1111-4111-8111-111111111111',
            '88888888-8888-4888-8888-888888888888',
            'text',
            '   '
        )
    $$,
    '23514',
    null,
    'blank message bodies are rejected'
);
select throws_ok(
    $$
        insert into public.direct_messages (
            conversation_id, sender_id, client_message_id, message_type, body
        ) values (
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            '11111111-1111-4111-8111-111111111111',
            '77777777-7777-4777-8777-777777777777',
            'text',
            repeat('x', 2001)
        )
    $$,
    '23514',
    null,
    'messages over 2000 characters are rejected'
);
select throws_ok(
    $$
        insert into public.direct_messages (
            conversation_id, sender_id, client_message_id, message_type, body
        ) values (
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            '11111111-1111-4111-8111-111111111111',
            '66666666-6666-4666-8666-666666666666',
            'attachment',
            'Attachment messages are not enabled in the core schema'
        )
    $$,
    '23514',
    null,
    'only the core text message kind is accepted'
);
select throws_ok(
    $$
        insert into public.direct_messages (
            conversation_id, sender_id, client_message_id, message_type, body
        ) values (
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            '33333333-3333-4333-8333-333333333333',
            '55555555-5555-4555-8555-555555555555',
            'text',
            'Not a participant'
        )
    $$,
    '23503',
    null,
    'a nonparticipant cannot be a message sender'
);
select throws_ok(
    $$
        insert into public.direct_messages (
            conversation_id, sender_id, client_message_id, message_type, body
        ) values (
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            '11111111-1111-4111-8111-111111111111',
            '99999999-9999-4999-8999-999999999999',
            'text',
            'Duplicate intent'
        )
    $$,
    '23505',
    null,
    'a sender cannot reuse a client message ID'
);
select throws_ok(
    $$
        insert into public.direct_messages (
            conversation_id, sender_id, client_message_id, message_type, body,
            seen_at
        ) values (
            'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
            '11111111-1111-4111-8111-111111111111',
            '44444444-4444-4444-8444-444444444444',
            'text',
            'Invalid status ordering',
            clock_timestamp()
        )
    $$,
    '23514',
    null,
    'seen cannot be set before delivered'
);

create temporary table dm_first_send_result on commit drop as
select *
from public.send_direct_message(
    '11111111-1111-4111-8111-111111111111',
    '33333333-3333-4333-8333-333333333333',
    '12121212-1212-4212-8212-121212121212',
    'First archived-recipient message'
);
select is(
    (select count(*)::integer from dm_first_send_result),
    1,
    'the first send returns one message row'
);
select ok(exists(
    select 1
    from dm_first_send_result as sent
    join public.direct_conversations as conversation
        on conversation.id = sent.conversation_id
    where conversation.participant_a_id =
            '11111111-1111-4111-8111-111111111111'
        and conversation.participant_b_id =
            '33333333-3333-4333-8333-333333333333'
        and sent.sender_id = '11111111-1111-4111-8111-111111111111'
        and sent.body = 'First archived-recipient message'
        and sent.sent_at is not null
        and sent.delivered_at is null
        and sent.seen_at is null
), 'first send creates a canonical thread for an archived profile');
select is(
    (
        select id
        from public.send_direct_message(
            '11111111-1111-4111-8111-111111111111',
            '33333333-3333-4333-8333-333333333333',
            '12121212-1212-4212-8212-121212121212',
            'First archived-recipient message'
        )
    ),
    (select id from dm_first_send_result),
    'same-key same-payload retry returns the original message'
);
select is(
    (
        select count(*)::integer
        from public.direct_messages
        where sender_id = '11111111-1111-4111-8111-111111111111'
            and client_message_id =
                '12121212-1212-4212-8212-121212121212'
    ),
    1,
    'an idempotent retry does not add a second message'
);
select throws_ok(
    $$
        select *
        from public.send_direct_message(
            '11111111-1111-4111-8111-111111111111',
            '33333333-3333-4333-8333-333333333333',
            '12121212-1212-4212-8212-121212121212',
            'Changed message payload'
        )
    $$,
    '23505',
    null,
    'same-key different-body retry conflicts'
);
select throws_ok(
    $$
        select *
        from public.send_direct_message(
            '11111111-1111-4111-8111-111111111111',
            '22222222-2222-4222-8222-222222222222',
            '12121212-1212-4212-8212-121212121212',
            'First archived-recipient message'
        )
    $$,
    '23505',
    null,
    'same-key different-recipient retry conflicts'
);
create temporary table dm_second_send_result on commit drop as
select *
from public.send_direct_message(
    '11111111-1111-4111-8111-111111111111',
    '33333333-3333-4333-8333-333333333333',
    '13131313-1313-4313-8313-131313131313',
    'Second message in the same thread'
);
select is(
    (select conversation_id from dm_second_send_result),
    (select conversation_id from dm_first_send_result),
    'a second first-send request reuses the unique participant pair'
);
select is(
    (
        select count(*)::integer
        from public.direct_conversations
        where participant_a_id = '11111111-1111-4111-8111-111111111111'
            and participant_b_id = '33333333-3333-4333-8333-333333333333'
    ),
    1,
    'the participant pair is reused for later sends'
);
select throws_ok(
    $$
        select *
        from public.send_direct_message(
            '11111111-1111-4111-8111-111111111111',
            '44444444-4444-4444-8444-444444444444',
            '14141414-1414-4414-8414-141414141414',
            '   '
        )
    $$,
    '23514',
    null,
    'a failed first message rolls back its new conversation'
);
select ok(not exists(
    select 1
    from public.direct_conversations
    where participant_a_id = '11111111-1111-4111-8111-111111111111'
        and participant_b_id = '44444444-4444-4444-8444-444444444444'
), 'failed first send leaves no orphan conversation');

select set_config(
    'opencode.superadmin_messages_test_now',
    clock_timestamp()::text,
    true
);
insert into public.direct_messages (
    conversation_id, sender_id, client_message_id, message_type, body, sent_at
)
values
    (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
        '11111111-1111-4111-8111-111111111111',
        '15151515-1515-4515-8515-151515151515',
        'text',
        'Expired just before the boundary',
        current_setting('opencode.superadmin_messages_test_now')::timestamptz
            - interval '365 days 1 second'
    ),
    (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
        '11111111-1111-4111-8111-111111111111',
        '16161616-1616-4616-8616-161616161616',
        'text',
        'Expired exactly at the boundary',
        current_setting('opencode.superadmin_messages_test_now')::timestamptz
            - interval '365 days'
    ),
    (
        'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
        '11111111-1111-4111-8111-111111111111',
        '17171717-1717-4717-8717-171717171717',
        'text',
        'Still inside the retention window',
        current_setting('opencode.superadmin_messages_test_now')::timestamptz
            - interval '365 days'
            + interval '1 second'
    );
insert into public.direct_conversations (
    id, participant_a_id, participant_b_id, created_at
)
values (
    '18181818-1818-4818-8818-181818181818',
    '11111111-1111-4111-8111-111111111111',
    '44444444-4444-4444-8444-444444444444',
    current_setting('opencode.superadmin_messages_test_now')::timestamptz
        - interval '366 days'
);
insert into public.direct_messages (
    conversation_id, sender_id, client_message_id, message_type, body, sent_at
)
values (
    '18181818-1818-4818-8818-181818181818',
    '11111111-1111-4111-8111-111111111111',
    '19191919-1919-4919-8919-191919191919',
    'text',
    'The only message in this expired conversation',
    current_setting('opencode.superadmin_messages_test_now')::timestamptz
        - interval '366 days'
);
insert into public.direct_conversations (
    id, participant_a_id, participant_b_id, created_at
)
values (
    '21212121-2121-4121-8121-212121212121',
    '22222222-2222-4222-8222-222222222222',
    '33333333-3333-4333-8333-333333333333',
    current_setting('opencode.superadmin_messages_test_now')::timestamptz
        - interval '364 days'
);
select is(
    public.delete_expired_direct_messages(
        current_setting('opencode.superadmin_messages_test_now')::timestamptz
    ),
    3::bigint,
    'retention deletes messages before and at 365 days'
);
select ok(not exists(
    select 1 from public.direct_messages
    where client_message_id = '15151515-1515-4515-8515-151515151515'
), 'messages older than 365 days are deleted');
select ok(not exists(
    select 1 from public.direct_messages
    where client_message_id = '16161616-1616-4616-8616-161616161616'
), 'messages at exactly 365 days are deleted');
select ok(exists(
    select 1 from public.direct_messages
    where client_message_id = '17171717-1717-4717-8717-171717171717'
), 'messages newer than 365 days are retained');
select ok(not exists(
    select 1
    from public.direct_conversations
    where id = '18181818-1818-4818-8818-181818181818'
), 'empty conversations are deleted after their messages expire');
select ok(not exists(
    select 1
    from public.direct_conversation_members
    where conversation_id = '18181818-1818-4818-8818-181818181818'
), 'deleting an expired conversation removes only its memberships');
select ok(exists(
    select 1
    from public.direct_conversations
    where id = '21212121-2121-4121-8121-212121212121'
), 'a fresh empty conversation remains within its retention period');
select ok(exists(
    select 1
    from public.profiles
    where id = '44444444-4444-4444-8444-444444444444'
), 'retention preserves participant profile records');
insert into public.help_feedback_reports (
    id, reporter_id, category, title, description
)
values (
    '20202020-2020-4020-8020-202020202020',
    '44444444-4444-4444-8444-444444444444',
    'bug',
    'Unrelated retention fixture',
    'Message cleanup must not remove this report.'
);
select lives_ok(
    (
        select command
        from cron.job
        where jobname = 'icare-superadmin-message-retention'
            and active
    ),
    'the scheduled message retention command executes locally'
);
select ok(exists(
    select 1
    from public.direct_messages
    where id = 'ffffffff-ffff-4fff-8fff-ffffffffffff'
), 'the scheduled job retains unexpired messages');
select ok(exists(
    select 1
    from public.help_feedback_reports
    where id = '20202020-2020-4020-8020-202020202020'
), 'message retention leaves unrelated reports intact');

select * from finish();
rollback;
