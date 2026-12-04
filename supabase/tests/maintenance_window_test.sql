begin;
select plan(32);

insert into auth.users (id, email)
values
    ('f0000000-0000-4000-8000-000000000001', 'maintenance-superadmin@example.test'),
    ('f0000000-0000-4000-8000-000000000002', 'maintenance-admin@example.test');

insert into public.daycares (id, name, timezone_name)
values ('f2000000-0000-4000-8000-000000000001', 'Maintenance Test', 'Asia/Manila');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('f0000000-0000-4000-8000-000000000001', 'maintenance.superadmin',
     'SuperAdmin', 'active', null),
    ('f0000000-0000-4000-8000-000000000002', 'maintenance.admin',
     'Admin', 'active', 'f2000000-0000-4000-8000-000000000001');

-- Make the starting point independent of earlier local use; rolled back below.
update public.maintenance_window
set starts_at = null, ends_at = null, revision = 0 where id;

select ok(
    (select relrowsecurity from pg_class
     where oid = 'public.maintenance_window'::regclass),
    'RLS is enabled'
);

select ok(
    not has_table_privilege(role_name, 'public.maintenance_window',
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
    'public.read_maintenance_window_for_enforcement()',
    'public.get_maintenance_window(uuid)',
    'public.apply_maintenance_window(uuid,text,timestamptz,timestamptz,bigint,uuid,text)'
]) as signature;

select throws_ok(
    $$select public.get_maintenance_window('f0000000-0000-4000-8000-000000000002')$$,
    '42501', null, 'a non Super Admin cannot read'
);

-- Calls as the Super Admin; the mutation number doubles as the digest.
create function pg_temp.apply(
    action text, starts timestamptz, ends timestamptz, revision bigint,
    mutation integer, actor uuid default 'f0000000-0000-4000-8000-000000000001'
) returns jsonb language sql as $$
    select public.apply_maintenance_window(
        actor, action, starts, ends, revision,
        ('f1000000-0000-4000-8000-' || lpad(mutation::text, 12, '0'))::uuid,
        lpad(mutation::text, 64, '0'))
$$;

create function pg_temp.events() returns integer language sql as $$
    select count(*)::integer from public.settings_audit_events
    where setting_key = 'operations.maintenance_window'
      and actor_id = 'f0000000-0000-4000-8000-000000000001'
$$;

select throws_ok(
    $$select pg_temp.apply('start_now', null, now() + interval '1 hour', 0, 1,
        'f0000000-0000-4000-8000-000000000002')$$,
    '42501', null, 'a non Super Admin cannot write'
);

select throws_ok(
    format('select pg_temp.apply(%L, %L::timestamptz, %L::timestamptz, 0, 2)',
           action, starts, ends),
    '22023', null, label
)
from (values
    ('schedule', now() - interval '1 minute', now() + interval '1 hour', 'a past start is rejected'),
    ('schedule', now() + interval '2 hours', now() + interval '1 hour', 'an end before the start is rejected'),
    ('schedule', now() + interval '1 hour', now() + interval '1 hour', 'an empty window is rejected'),
    ('schedule', now() + interval '1 hour', now() + interval '73 hours 1 second', 'more than 72 hours is rejected'),
    ('schedule', null::timestamptz, now() + interval '1 hour', 'a schedule needs a start'),
    ('start_now', now(), now() + interval '1 hour', 'start now takes no client start'),
    ('start_now', null::timestamptz, now() - interval '1 second', 'start now needs a future end'),
    ('pause', null::timestamptz, now() + interval '1 hour', 'an unknown action is rejected')
) as cases(action, starts, ends, label);

create temporary table _first as
select pg_temp.apply('schedule', date_trunc('second', now()) + interval '1 hour',
    date_trunc('second', now()) + interval '73 hours', 0, 10) as response;

select is((select response ->> 'changed' from _first), 'true', 'a 72 hour window commits');
select is((select response ->> 'revision' from _first), '1', 'revision advances');
select is(pg_temp.events(), 1, 'one audit event is written');

select is(
    pg_temp.apply('schedule', date_trunc('second', now()) + interval '1 hour',
        date_trunc('second', now()) + interval '73 hours', 0, 10),
    (select response from _first),
    'a matching retry replays the original response'
);
select is(
    pg_temp.apply('cancel', null, null, 1, 10) ->> 'code',
    'mutation_id_reused', 'a reused mutation ID with another revision conflicts'
);
select is(
    pg_temp.apply('cancel', null, null, 0, 11) ->> 'code',
    'stale_revision', 'a stale revision conflicts'
);
select is(
    pg_temp.apply('schedule', date_trunc('second', now()) + interval '1 hour',
        date_trunc('second', now()) + interval '73 hours', 1, 12) ->> 'changed',
    'false', 'an unchanged window is a no-op'
);
select is(pg_temp.events(), 1, 'conflicts and no-ops add no event');

select is(
    pg_temp.apply('start_now', null, now() + interval '2 hours', 1, 13) ->> 'changed',
    'true', 'a pending window can be started now'
);
select is(
    pg_temp.apply('schedule', now() + interval '1 hour', now() + interval '2 hours', 2, 14) ->> 'code',
    'window_active', 'an active window cannot be edited'
);
select is(
    pg_temp.apply('cancel', null, null, 2, 15) ->> 'starts_at',
    null, 'an active window can be ended early'
);
select is(
    pg_temp.apply('cancel', null, null, 3, 16) ->> 'changed',
    'false', 'cancelling nothing is a no-op'
);
select is(pg_temp.events(), 3, 'only committed changes are audited');

create function pg_temp.fail_audit() returns trigger language plpgsql as $$
begin raise exception 'audit refused'; end $$;
create trigger fail_maintenance_audit before insert on public.settings_audit_events
for each row execute function pg_temp.fail_audit();

select throws_ok(
    $$select pg_temp.apply('start_now', null, now() + interval '1 hour', 3, 17)$$,
    'P0001', 'audit refused', 'an audit failure aborts the change'
);
select is(
    public.read_maintenance_window_for_enforcement(),
    '{"starts_at":null,"ends_at":null,"revision":3}'::jsonb,
    'the window is unchanged after an audit failure'
);

select * from finish();
rollback;
