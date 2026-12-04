begin;

-- Start from an empty audit history, whatever local use left behind.
-- The closing rollback restores every row.
delete from public.superadmin_notifications where true;
delete from public.settings_audit_events where true;
delete from public.settings_audit_mutations where true;
select plan(20);

insert into auth.users (id, email)
values ('d0000000-0000-4000-8000-000000000001', 'mutation-superadmin@example.test');

insert into public.profiles (id, username, role, status, daycare_id)
values (
    'd0000000-0000-4000-8000-000000000001',
    'mutation.superadmin',
    'SuperAdmin',
    'active',
    null
);

create temporary table _settings_audit_preview as
select public.preview_settings_audit_retention(
    'd0000000-0000-4000-8000-000000000001'::uuid,
    180
) as claims;

create temporary table _settings_audit_first_change as
select public.apply_settings_audit_retention(
    'd0000000-0000-4000-8000-000000000001'::uuid,
    180,
    0,
    'd1000000-0000-4000-8000-000000000001'::uuid,
    repeat('a', 64),
    claims
) as response
from _settings_audit_preview;

select is(
    (select response ->> 'status' from _settings_audit_first_change),
    'ok',
    'a valid shortening commits'
);

select is(
    (select response ->> 'changed' from _settings_audit_first_change),
    'true',
    'the first shortening changes policy state'
);

select is(
    (select response ->> 'pending_days' from _settings_audit_first_change),
    '180',
    'the shorter period is pending during its grace period'
);

select is(
    (select response ->> 'revision' from _settings_audit_first_change),
    '1',
    'scheduling the shortening advances policy revision'
);

select is(
    (select count(*)::integer from public.settings_audit_events),
    1,
    'a committed policy change creates exactly one audit event'
);

select is(
    (
        select event.actor_name
        from public.settings_audit_events as event
        where event.mutation_id = 'd1000000-0000-4000-8000-000000000001'::uuid
    ),
    'mutation.superadmin',
    'the audit actor snapshot comes from the active profile'
);

select is(
    (
        select event.before_value ->> 'active_days'
        from public.settings_audit_events as event
        where event.mutation_id = 'd1000000-0000-4000-8000-000000000001'::uuid
    ),
    '365',
    'the event records the typed prior policy value'
);

select is(
    (
        select event.after_value ->> 'pending_days'
        from public.settings_audit_events as event
        where event.mutation_id = 'd1000000-0000-4000-8000-000000000001'::uuid
    ),
    '180',
    'the event records the typed pending policy value'
);

select is(
    (
        select (policy ->> 'active_days') || ':'
            || (policy ->> 'pending_days') || ':'
            || (policy ->> 'revision')
        from (
            select public.get_settings_audit_retention(
                'd0000000-0000-4000-8000-000000000001'::uuid
            ) as policy
        ) as persisted
    ),
    '365:180:1',
    'a later policy read observes the committed setting across RPC calls'
);

create function pg_temp.reject_settings_audit_event()
returns trigger
language plpgsql
as $$
begin
    raise exception using
        errcode = 'P0001',
        message = 'forced audit event insertion failure';
end;
$$;

create trigger settings_audit_test_reject_event
before insert on public.settings_audit_events
for each row
execute function pg_temp.reject_settings_audit_event();

select throws_ok(
    $$select public.apply_settings_audit_retention(
        'd0000000-0000-4000-8000-000000000001'::uuid,
        400,
        1,
        'd1000000-0000-4000-8000-000000000004'::uuid,
        repeat('e', 64),
        null
    )$$,
    'P0001',
    'forced audit event insertion failure',
    'an audit-event write failure aborts the setting mutation'
);

drop trigger settings_audit_test_reject_event
on public.settings_audit_events;

select is(
    (
        select setting.active_days::text || ':'
            || coalesce(setting.pending_days::text, 'null') || ':'
            || setting.revision::text
        from public.app_settings as setting
        where setting.setting_key = 'settings_audit.retention_days'
    ),
    '365:180:1',
    'the setting value and revision roll back when its audit event fails'
);

select ok(
    not exists (
        select 1
        from public.settings_audit_mutations as mutation
        where mutation.actor_id = 'd0000000-0000-4000-8000-000000000001'::uuid
          and mutation.mutation_id = 'd1000000-0000-4000-8000-000000000004'::uuid
    ),
    'a failed setting mutation does not leave a committed mutation receipt'
);

select is(
    (select count(*)::integer from public.settings_audit_events),
    1,
    'a failed setting mutation does not leave an audit event'
);

select is(
    public.apply_settings_audit_retention(
        'd0000000-0000-4000-8000-000000000001'::uuid,
        180,
        0,
        'd1000000-0000-4000-8000-000000000001'::uuid,
        repeat('a', 64),
        (select claims from _settings_audit_preview)
    ),
    (select response from _settings_audit_first_change),
    'a matching retry replays its original response before stale revision validation'
);

select is(
    (select count(*)::integer from public.settings_audit_events),
    1,
    'replaying a committed mutation does not duplicate its audit event'
);

select is(
    public.apply_settings_audit_retention(
        'd0000000-0000-4000-8000-000000000001'::uuid,
        180,
        0,
        'd1000000-0000-4000-8000-000000000001'::uuid,
        repeat('b', 64),
        (select claims from _settings_audit_preview)
    ) ->> 'code',
    'mutation_id_reused',
    'reusing a mutation ID with a different request conflicts'
);

select is(
    public.apply_settings_audit_retention(
        'd0000000-0000-4000-8000-000000000001'::uuid,
        180,
        1,
        'd1000000-0000-4000-8000-000000000002'::uuid,
        repeat('c', 64),
        null
    ) ->> 'changed',
    'false',
    'repeating the pending target is a no-op without a new preview'
);

select ok(
    (
        select mutation.response ->> 'changed' = 'false'
        from public.settings_audit_mutations as mutation
        where mutation.actor_id = 'd0000000-0000-4000-8000-000000000001'::uuid
          and mutation.mutation_id = 'd1000000-0000-4000-8000-000000000002'::uuid
    ),
    'a no-op persists its replay receipt'
);

select is(
    public.apply_settings_audit_retention(
        'd0000000-0000-4000-8000-000000000001'::uuid,
        190,
        0,
        'd1000000-0000-4000-8000-000000000003'::uuid,
        repeat('d', 64),
        null
    ) ->> 'code',
    'stale_revision',
    'a stale revision is rejected without changing policy'
);

select ok(
    not exists (
        select 1
        from public.settings_audit_mutations as mutation
        where mutation.actor_id = 'd0000000-0000-4000-8000-000000000001'::uuid
          and mutation.mutation_id = 'd1000000-0000-4000-8000-000000000003'::uuid
    ),
    'a failed stale request does not claim its mutation ID'
);

select * from finish();
rollback;
