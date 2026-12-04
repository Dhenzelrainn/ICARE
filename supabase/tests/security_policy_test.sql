begin;

-- Start from an empty audit history, whatever local use left behind.
-- The closing rollback restores every row.
delete from public.superadmin_notifications where true;
delete from public.settings_audit_events where true;
delete from public.settings_audit_mutations where true;
select plan(28);

insert into auth.users (id, email)
values
    ('e0000000-0000-4000-8000-000000000001', 'security-superadmin@example.test'),
    ('e0000000-0000-4000-8000-000000000002', 'security-admin@example.test');

insert into public.daycares (id, name, timezone_name)
values ('e2000000-0000-4000-8000-000000000001', 'Security Test', 'Asia/Manila');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('e0000000-0000-4000-8000-000000000001', 'security.superadmin',
     'SuperAdmin', 'active', null),
    ('e0000000-0000-4000-8000-000000000002', 'security.admin',
     'Admin', 'active', 'e2000000-0000-4000-8000-000000000001');

select is(
    (select column_default from information_schema.columns
     where table_schema = 'public' and table_name = 'security_policy'
       and column_name = 'idle_timeout_minutes'),
    '30', 'the idle timeout defaults to 30 minutes'
);

-- Make the starting point independent of earlier local use; rolled back below.
update public.security_policy
set max_session_hours = 24, idle_timeout_minutes = 30,
    max_failed_attempts = 5, lockout_minutes = 15, revision = 0;

select is(
    public.read_security_policy_for_enforcement(),
    '{"max_session_hours":24,"idle_timeout_minutes":30,"max_failed_attempts":5,"lockout_minutes":15,"revision":0}'::jsonb,
    'enforcement reads the policy'
);

select ok(
    not has_table_privilege(role_name, 'public.security_policy',
                            'SELECT, INSERT, UPDATE, DELETE'),
    role_name || ' has no direct table access'
)
from unnest(array['anon', 'authenticated', 'service_role']) as role_name;

select ok(
    has_function_privilege('service_role', signature, 'EXECUTE')
    and not has_function_privilege('anon', signature, 'EXECUTE')
    and not has_function_privilege('authenticated', signature, 'EXECUTE'),
    'only service_role executes ' || signature
)
from unnest(array[
    'public.read_security_policy_for_enforcement()',
    'public.get_security_policy(uuid)',
    'public.apply_security_policy(uuid,integer,integer,integer,integer,bigint,uuid,text)'
]) as signature;

select throws_ok(
    $$select public.get_security_policy('e0000000-0000-4000-8000-000000000002')$$,
    '42501', null, 'a non Super Admin cannot read'
);

select throws_ok(
    $$select public.apply_security_policy('e0000000-0000-4000-8000-000000000002',
        12, 30, 5, 15, 0, 'e1000000-0000-4000-8000-000000000009', repeat('9', 64))$$,
    '42501', null, 'a non Super Admin cannot write'
);

select throws_ok(
    format(
        $$select public.apply_security_policy('e0000000-0000-4000-8000-000000000001',
            %s, %s, %s, %s, 0, 'e1000000-0000-4000-8000-000000000008', repeat('8', 64))$$,
        h, i, a, l
    ),
    '22023', null, format('out of bounds %s/%s/%s/%s is rejected', h, i, a, l)
)
from (values
    (0, 30, 5, 15), (25, 30, 5, 15),
    (24, 4, 5, 15), (24, 61, 5, 15),
    (24, 30, 2, 15), (24, 30, 11, 15),
    (24, 30, 5, 4), (24, 30, 5, 31)
) as bounds(h, i, a, l);

create temporary table _first as
select public.apply_security_policy('e0000000-0000-4000-8000-000000000001',
    12, 20, 4, 10, 0, 'e1000000-0000-4000-8000-000000000001', repeat('a', 64)) as response;

select is((select response ->> 'changed' from _first), 'true', 'a change commits');
select is((select response ->> 'revision' from _first), '1', 'revision advances');
select is(
    (select count(*)::integer from public.settings_audit_events
     where setting_key = 'security.session_policy'),
    1, 'one audit event is written'
);
select is(
    (select after_value from public.settings_audit_events
     where setting_key = 'security.session_policy'),
    '{"max_session_hours":12,"idle_timeout_minutes":20,"max_failed_attempts":4,"lockout_minutes":10}'::jsonb,
    'the event records the new values'
);

select is(
    public.apply_security_policy('e0000000-0000-4000-8000-000000000001',
        12, 20, 4, 10, 0, 'e1000000-0000-4000-8000-000000000001', repeat('a', 64)),
    (select response from _first),
    'a matching retry replays the original response'
);

select is(
    public.apply_security_policy('e0000000-0000-4000-8000-000000000001',
        6, 20, 4, 10, 1, 'e1000000-0000-4000-8000-000000000001', repeat('b', 64)) ->> 'code',
    'mutation_id_reused', 'a reused mutation ID conflicts'
);

select is(
    public.apply_security_policy('e0000000-0000-4000-8000-000000000001',
        6, 20, 4, 10, 0, 'e1000000-0000-4000-8000-000000000002', repeat('c', 64)) ->> 'code',
    'stale_revision', 'a stale revision conflicts'
);

select is(
    public.apply_security_policy('e0000000-0000-4000-8000-000000000001',
        12, 20, 4, 10, 1, 'e1000000-0000-4000-8000-000000000003', repeat('d', 64)) ->> 'changed',
    'false', 'unchanged values are a no-op'
);

select is(
    (select count(*)::integer from public.settings_audit_events
     where setting_key = 'security.session_policy'),
    1, 'conflicts and no-ops add no event'
);

insert into public.portal_activity (id, kind, actor_id, actor_name, actor_role, last_seen_at)
values ('e3000000-0000-4000-8000-000000000001', 'session.login',
        'e0000000-0000-4000-8000-000000000002', 'security.admin', 'Admin', now());

select ok(
    public.close_portal_activity_session(
        'e3000000-0000-4000-8000-000000000001',
        'e0000000-0000-4000-8000-000000000002',
        false, 'inactivity_timeout'),
    'a short idle timeout can close a recently seen session'
);

select * from finish();
rollback;
