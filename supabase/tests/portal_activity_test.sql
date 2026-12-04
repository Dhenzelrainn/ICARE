begin;
select plan(10);

select ok(not has_table_privilege('anon', 'public.portal_activity', 'select'),
    'anonymous clients cannot read the activity log');
select ok(not has_table_privilege('authenticated', 'public.portal_activity', 'select'),
    'signed-in clients must go through the role-checked Flask API');
select ok(not has_function_privilege('authenticated',
    'public.close_portal_activity_session(uuid, uuid, boolean, text)', 'execute'),
    'authenticated clients cannot revoke sessions directly');
select ok(has_function_privilege('service_role',
    'public.close_portal_activity_session(uuid, uuid, boolean, text)', 'execute'),
    'the server can revoke through the audited RPC');
select ok(to_regprocedure(
    'public.close_portal_activity_session(uuid, uuid, boolean)'
) is null, 'the reasonless session-close RPC is removed');
select has_column('public', 'portal_activity', 'logout_reason',
    'logout reason is stored on closure events');
select throws_ok(
    $$
        insert into public.portal_activity (
            kind, actor_id, actor_name, actor_role, login_event_id, logout_reason
        ) values (
            'session.logout',
            '22222222-2222-2222-2222-222222222222',
            'fixture',
            'Teacher',
            '33333333-3333-3333-3333-333333333333',
            null
        )
    $$,
    '23514',
    null,
    'closure events require a recorded logout reason'
);

insert into public.portal_activity (id, kind, occurred_at, actor_id, actor_name, actor_role, ip_address, last_seen_at)
values
    ('aec113f5-657d-4caf-908e-ab846667cf37', 'session.login', now() - interval '31 days',
     '5ac19dfc-e38c-4d30-9ef7-28fea83c2ccb', 'retention-fixture', 'Teacher', '192.0.2.1', now() - interval '31 days'),
    ('39d6705c-3f81-45de-8e82-aa76d771b9dd', 'session.login', now() - interval '29 days',
     '5ac19dfc-e38c-4d30-9ef7-28fea83c2ccb', 'retention-fixture', 'Teacher', '192.0.2.2', now() - interval '29 days');

select lives_ok(
    (select command from cron.job where jobname = 'icare-portal-activity-retention' and active),
    'the scheduled retention command executes'
);
select ok(not exists(select 1 from public.portal_activity where id = 'aec113f5-657d-4caf-908e-ab846667cf37'),
    'expired login metadata is deleted');
select ok(exists(select 1 from public.portal_activity where id = '39d6705c-3f81-45de-8e82-aa76d771b9dd'),
    'metadata inside the retention window is preserved');

select * from finish();
rollback;
