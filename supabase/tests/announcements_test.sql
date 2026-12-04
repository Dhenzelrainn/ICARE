begin;

select plan(30);

select ok(not has_table_privilege(
    'anon', 'public.announcements', 'select'
), 'anonymous clients cannot read announcements directly');
select ok(not has_table_privilege(
    'authenticated', 'public.announcement_notifications', 'select'
), 'profiles must read notifications through Flask');
select ok(has_table_privilege(
    'service_role', 'public.announcement_attachments', 'insert'
), 'the server can write attachment metadata');
select ok(not has_function_privilege(
    'authenticated', 'public.process_announcement_lifecycle()', 'execute'
), 'authenticated clients cannot run lifecycle transitions');
select ok(has_function_privilege(
    'service_role', 'public.process_announcement_lifecycle()', 'execute'
), 'the server can process lifecycle transitions');
select ok(not has_function_privilege(
    'authenticated', 'public.get_announcement_unread_count(uuid)', 'execute'
), 'authenticated clients cannot query notification counts directly');
select ok(has_function_privilege(
    'service_role', 'public.get_announcement_unread_count(uuid)', 'execute'
), 'the server can query the current profile notification count');
select ok(not has_function_privilege(
    'authenticated', 'public.mark_announcement_read(uuid, uuid)', 'execute'
), 'authenticated clients cannot mark notifications read directly');
select ok(has_function_privilege(
    'service_role', 'public.mark_announcement_read(uuid, uuid)', 'execute'
), 'the server can mark notifications read after authorization');
select is(
    (select public from storage.buckets where id = 'announcement-attachments'),
    false,
    'announcement attachments are stored in a private bucket'
);
select is(
    (select file_size_limit from storage.buckets where id = 'announcement-attachments'),
    52428800::bigint,
    'the private bucket permits the documented combined payload limit'
);

insert into auth.users (id, email)
values
    ('11111111-1111-1111-1111-111111111111', 'announcement-superadmin@example.test'),
    ('22222222-2222-2222-2222-222222222222', 'announcement-admin@example.test'),
    ('33333333-3333-3333-3333-333333333333', 'announcement-teacher@example.test'),
    ('44444444-4444-4444-4444-444444444444', 'announcement-student@example.test'),
    ('55555555-5555-5555-5555-555555555555', 'announcement-inactive@example.test');

insert into public.daycares (id, name, timezone_name)
values (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    'Announcements Test Daycare',
    'Asia/Manila'
);

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('11111111-1111-1111-1111-111111111111', 'announcement.superadmin', 'SuperAdmin', 'active', null),
    ('22222222-2222-2222-2222-222222222222', 'announcement.admin', 'Admin', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('33333333-3333-3333-3333-333333333333', 'announcement.teacher', 'Teacher', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('44444444-4444-4444-4444-444444444444', 'announcement.student', 'Student', 'active', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    ('55555555-5555-5555-5555-555555555555', 'announcement.inactive', 'Student', 'inactive', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa');

insert into public.announcements (id, title, body, status, author_id)
values (
    'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
    'Draft notice',
    'This remains unpublished.',
    'draft',
    '11111111-1111-1111-1111-111111111111'
);
select is(
    (select count(*)::integer from public.announcement_notifications),
    0,
    'draft announcements do not create notifications'
);

update public.announcements
set status = 'published', published_at = clock_timestamp()
where id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa';
select is(
    (select count(*)::integer from public.announcement_notifications
     where announcement_id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    (select count(*)::integer from public.profiles
     where status = 'active'
         and role in ('SuperAdmin', 'Admin', 'Teacher', 'Student')),
    'publishing creates one notification for each active role'
);
select is(
    (select count(*)::integer from public.announcement_notifications
     where announcement_id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'
         and profile_id = '55555555-5555-5555-5555-555555555555'),
    0,
    'inactive profiles do not receive notifications'
);
select is(
    public.get_announcement_unread_count('22222222-2222-2222-2222-222222222222'),
    1,
    'unread count includes a visible notification for its profile'
);
select is(
    public.mark_announcement_read(
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '22222222-2222-2222-2222-222222222222'
    ),
    true,
    'a profile can mark its visible announcement read'
);
select is(
    public.get_announcement_unread_count('22222222-2222-2222-2222-222222222222'),
    0,
    'marking read removes that profile notification from its unread count'
);
select is(
    public.mark_announcement_read(
        'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        '22222222-2222-2222-2222-222222222222'
    ),
    true,
    'marking an already-read notification is idempotent'
);
select is(
    public.get_announcement_unread_count('33333333-3333-3333-3333-333333333333'),
    1,
    'reading a notification does not change another profile count'
);
update public.announcements
set title = 'Updated notice'
where id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa';
select is(
    (select count(*)::integer from public.announcement_notifications
     where announcement_id = 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'),
    (select count(*)::integer from public.profiles
     where status = 'active'
         and role in ('SuperAdmin', 'Admin', 'Teacher', 'Student')),
    'editing published content does not create duplicate notifications'
);

insert into public.announcements (
    id, title, body, status, author_id, scheduled_at
)
values (
    'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
    'Scheduled notice',
    'This was scheduled.',
    'scheduled',
    '11111111-1111-1111-1111-111111111111',
    clock_timestamp() - interval '1 minute'
);
select is(
    (select count(*)::integer from public.announcement_notifications
     where announcement_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'),
    0,
    'scheduled announcements do not notify before their transition runs'
);
select is(
    public.process_announcement_lifecycle(),
    1,
    'the lifecycle worker publishes a due announcement'
);
select is(
    (select status from public.announcements
     where id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'),
    'published',
    'the due scheduled announcement becomes published'
);
select is(
    (select published_at from public.announcements
     where id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'),
    (select scheduled_at from public.announcements
     where id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'),
    'scheduled publication retains the scheduled UTC instant'
);
select is(
    (select count(*)::integer from public.announcement_notifications
     where announcement_id = 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'),
    (select count(*)::integer from public.profiles
     where status = 'active'
         and role in ('SuperAdmin', 'Admin', 'Teacher', 'Student')),
    'scheduled publication creates one notification per active profile'
);
select is(
    public.get_announcement_unread_count('22222222-2222-2222-2222-222222222222'),
    1,
    'unread count includes a scheduled notice after publication'
);
select is(
    public.process_announcement_lifecycle(),
    0,
    'reprocessing lifecycle transitions is idempotent'
);

insert into public.announcements (
    id, title, body, status, author_id, published_at, expires_at
)
values (
    'cccccccc-cccc-cccc-cccc-cccccccccccc',
    'Expired notice',
    'This should expire.',
    'published',
    '11111111-1111-1111-1111-111111111111',
    clock_timestamp() - interval '2 hours',
    clock_timestamp() - interval '1 hour'
);
select is(
    public.process_announcement_lifecycle(),
    1,
    'the lifecycle worker expires a published announcement'
);
select is(
    (select status from public.announcements
     where id = 'cccccccc-cccc-cccc-cccc-cccccccccccc'),
    'expired',
    'expired announcements remain in history with expired status'
);
select is(
    public.get_announcement_unread_count('22222222-2222-2222-2222-222222222222'),
    1,
    'expired announcements are excluded from the audience unread count'
);

select * from finish();
rollback;
