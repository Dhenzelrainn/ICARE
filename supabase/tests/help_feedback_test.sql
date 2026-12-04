begin;

select plan(32);

select ok(
    to_regclass('public.help_feedback_reports') is not null,
    'the Help & Feedback report table exists'
);
select ok(
    (select relrowsecurity
     from pg_class
     where oid = 'public.help_feedback_reports'::regclass),
    'row-level security is enabled'
);
select ok(not has_table_privilege(
    'anon', 'public.help_feedback_reports', 'select'
), 'anonymous clients cannot read reports directly');
select ok(not has_table_privilege(
    'anon', 'public.help_feedback_reports', 'insert'
), 'anonymous clients cannot submit reports directly');
select ok(not has_table_privilege(
    'authenticated', 'public.help_feedback_reports', 'select'
), 'signed-in clients must read reports through Flask');
select ok(not has_table_privilege(
    'authenticated', 'public.help_feedback_reports', 'insert,update,delete'
), 'signed-in clients cannot mutate reports directly');
select ok(has_table_privilege(
    'service_role', 'public.help_feedback_reports', 'select'
), 'the server can read reports');
select ok(has_table_privilege(
    'service_role', 'public.help_feedback_reports', 'insert'
), 'the server can create reports');
select ok(has_table_privilege(
    'service_role', 'public.help_feedback_reports', 'update'
), 'the server can update report status');
select ok(not has_table_privilege(
    'service_role', 'public.help_feedback_reports', 'delete'
), 'the API role cannot delete reports directly');
select ok(not has_function_privilege(
    'anon', 'public.delete_expired_help_feedback_reports()', 'execute'
), 'anonymous clients cannot run report retention');
select ok(not has_function_privilege(
    'authenticated', 'public.delete_expired_help_feedback_reports()', 'execute'
), 'signed-in clients cannot run report retention');
select ok(not has_function_privilege(
    'service_role', 'public.delete_expired_help_feedback_reports()', 'execute'
), 'the API role cannot run report retention directly');
select ok(exists(
    select 1
    from pg_constraint
    where conrelid = 'public.help_feedback_reports'::regclass
        and conname = 'help_feedback_reports_resolution_check'
), 'resolved reports require a resolution timestamp');
select ok(to_regclass(
    'public.help_feedback_reports_created_idx'
) is not null, 'the Super Admin list has a created-time index');
select ok(to_regclass(
    'public.help_feedback_reports_reporter_created_idx'
) is not null, 'submitter history has an owner-scoped index');
select ok(to_regclass(
    'public.help_feedback_reports_status_created_idx'
) is not null, 'the status-filtered inbox has an index');
select ok(exists(
    select 1
    from cron.job
    where jobname = 'icare-help-feedback-retention'
        and active
), 'the report retention job is scheduled');

insert into auth.users (id, email)
values
    ('11111111-aaaa-4aaa-8aaa-111111111111', 'help-feedback-admin@example.test'),
    ('22222222-aaaa-4aaa-8aaa-222222222222', 'help-feedback-student@example.test');

insert into public.daycares (id, name, timezone_name)
values (
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
    'Help Feedback Test Daycare',
    'Asia/Manila'
);

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('11111111-aaaa-4aaa-8aaa-111111111111',
     'help.feedback.admin', 'Admin', 'active',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'),
    ('22222222-aaaa-4aaa-8aaa-222222222222',
     'help.feedback.student', 'Student', 'active',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa');

select throws_ok(
    $$
        insert into public.help_feedback_reports (
            reporter_id, category, title, description
        ) values (
            '22222222-aaaa-4aaa-8aaa-222222222222',
            'other', 'A report', 'Description'
        )
    $$,
    '23514',
    null,
    'unsupported categories are rejected'
);
select throws_ok(
    $$
        insert into public.help_feedback_reports (
            reporter_id, category, title, description, status
        ) values (
            '22222222-aaaa-4aaa-8aaa-222222222222',
            'bug', 'A report', 'Description', 'closed'
        )
    $$,
    '23514',
    null,
    'unsupported statuses are rejected'
);
select throws_ok(
    $$
        insert into public.help_feedback_reports (
            reporter_id, category, title, description
        ) values (
            '22222222-aaaa-4aaa-8aaa-222222222222',
            'bug', '   ', 'Description'
        )
    $$,
    '23514',
    null,
    'blank titles are rejected'
);
select throws_ok(
    $$
        insert into public.help_feedback_reports (
            reporter_id, category, title, description
        ) values (
            '22222222-aaaa-4aaa-8aaa-222222222222',
            'bug', repeat('t', 161), 'Description'
        )
    $$,
    '23514',
    null,
    'titles over 160 characters are rejected'
);
select throws_ok(
    $$
        insert into public.help_feedback_reports (
            reporter_id, category, title, description
        ) values (
            '22222222-aaaa-4aaa-8aaa-222222222222',
            'bug', 'A report', '   '
        )
    $$,
    '23514',
    null,
    'blank descriptions are rejected'
);
select throws_ok(
    $$
        insert into public.help_feedback_reports (
            reporter_id, category, title, description
        ) values (
            '22222222-aaaa-4aaa-8aaa-222222222222',
            'bug', 'A report', repeat('d', 4001)
        )
    $$,
    '23514',
    null,
    'descriptions over 4000 characters are rejected'
);

insert into public.help_feedback_reports (
    id, reporter_id, category, title, description, status, resolved_at
)
values
    ('33333333-aaaa-4aaa-8aaa-333333333333',
     '22222222-aaaa-4aaa-8aaa-222222222222', 'bug',
     'Old resolved report', 'Past the retention window.', 'resolved',
     clock_timestamp() - interval '181 days'),
    ('44444444-aaaa-4aaa-8aaa-444444444444',
     '22222222-aaaa-4aaa-8aaa-222222222222', 'ui_ux',
     'Recent resolved report', 'Inside the retention window.', 'resolved',
     clock_timestamp() - interval '179 days'),
    ('55555555-aaaa-4aaa-8aaa-555555555555',
     '22222222-aaaa-4aaa-8aaa-222222222222', 'feature_request',
     'Open report', 'Unresolved reports are retained.', 'new', null);

select lives_ok(
    (select command from cron.job
     where jobname = 'icare-help-feedback-retention' and active),
    'the scheduled report retention command executes'
);
select ok(not exists(
    select 1 from public.help_feedback_reports
    where id = '33333333-aaaa-4aaa-8aaa-333333333333'
), 'resolved reports beyond 180 days are deleted');
select ok(exists(
    select 1 from public.help_feedback_reports
    where id = '44444444-aaaa-4aaa-8aaa-444444444444'
), 'resolved reports inside 180 days are retained');
select ok(exists(
    select 1 from public.help_feedback_reports
    where id = '55555555-aaaa-4aaa-8aaa-555555555555'
), 'unresolved reports are retained');

update public.help_feedback_reports
set status = 'in_review'
where id = '44444444-aaaa-4aaa-8aaa-444444444444';
select ok((
    select resolved_at is null
    from public.help_feedback_reports
    where id = '44444444-aaaa-4aaa-8aaa-444444444444'
), 'reopening a report clears its resolution timestamp');

update public.help_feedback_reports
set status = 'resolved'
where id = '44444444-aaaa-4aaa-8aaa-444444444444';
select ok((
    select resolved_at > clock_timestamp() - interval '1 minute'
    from public.help_feedback_reports
    where id = '44444444-aaaa-4aaa-8aaa-444444444444'
), 'resolving again starts a fresh retention window');
select ok((
    select updated_at > created_at
    from public.help_feedback_reports
    where id = '44444444-aaaa-4aaa-8aaa-444444444444'
), 'updates refresh the server-generated update timestamp');
select ok(not exists(
    select 1
    from public.help_feedback_reports
    where status = 'resolved' and resolved_at is null
), 'resolved reports always have a resolution timestamp');

select * from finish();
rollback;
