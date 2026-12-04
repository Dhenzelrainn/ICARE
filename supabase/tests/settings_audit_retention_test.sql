begin;
select plan(20);

insert into auth.users (id, email)
values ('e0000000-0000-4000-8000-000000000001', 'retention-superadmin@example.test');

insert into public.profiles (id, username, role, status, daycare_id)
values (
    'e0000000-0000-4000-8000-000000000001',
    'retention.superadmin',
    'SuperAdmin',
    'active',
    null
);

insert into public.settings_audit_mutations (
    actor_id, mutation_id, request_digest, retention_days, expected_revision, response
)
values
    ('e0000000-0000-4000-8000-000000000001', 'e1000000-0000-4000-8000-000000000001',
        repeat('a', 64), 365, 0, '{}'::jsonb),
    ('e0000000-0000-4000-8000-000000000001', 'e1000000-0000-4000-8000-000000000002',
        repeat('b', 64), 365, 0, '{}'::jsonb),
    ('e0000000-0000-4000-8000-000000000001', 'e1000000-0000-4000-8000-000000000003',
        repeat('c', 64), 365, 0, '{}'::jsonb),
    ('e0000000-0000-4000-8000-000000000001', 'e1000000-0000-4000-8000-000000000004',
        repeat('d', 64), 365, 0, '{}'::jsonb);

insert into public.settings_audit_events (
    id, occurred_at, actor_id, actor_name, actor_role, action_key, setting_key,
    before_value, after_value, mutation_id
)
values
    ('e2000000-0000-4000-8000-000000000001', now() - interval '200 days',
        'e0000000-0000-4000-8000-000000000001', 'retention.superadmin', 'SuperAdmin',
        'settings.changed', 'settings_audit.retention_days', '{"active_days":365}',
        '{"pending_days":180}', 'e1000000-0000-4000-8000-000000000001'),
    ('e2000000-0000-4000-8000-000000000002', now() - interval '201 days',
        'e0000000-0000-4000-8000-000000000001', 'retention.superadmin', 'SuperAdmin',
        'settings.changed', 'settings_audit.retention_days', '{"active_days":365}',
        '{"pending_days":180}', 'e1000000-0000-4000-8000-000000000002'),
    ('e2000000-0000-4000-8000-000000000003', now() - interval '100 days',
        'e0000000-0000-4000-8000-000000000001', 'retention.superadmin', 'SuperAdmin',
        'settings.changed', 'settings_audit.retention_days', '{"active_days":365}',
        '{"pending_days":180}', 'e1000000-0000-4000-8000-000000000003'),
    ('e2000000-0000-4000-8000-000000000004', now() - interval '400 days',
        'e0000000-0000-4000-8000-000000000001', 'retention.superadmin', 'SuperAdmin',
        'settings.changed', 'settings_audit.retention_days', '{"active_days":365}',
        '{"pending_days":180}', 'e1000000-0000-4000-8000-000000000004');

insert into public.settings_audit_investigation_holds (event_id, investigation_id)
values
    ('e2000000-0000-4000-8000-000000000001', 'e3000000-0000-4000-8000-000000000001'),
    ('e2000000-0000-4000-8000-000000000001', 'e3000000-0000-4000-8000-000000000002'),
    ('e2000000-0000-4000-8000-000000000002', 'e3000000-0000-4000-8000-000000000003');

create temporary table _retention_preview as
select public.preview_settings_audit_retention(
    'e0000000-0000-4000-8000-000000000001'::uuid, 180
) as claims;

select is(
    (select claims ->> 'affected_count' from _retention_preview),
    '2',
    'the shortening preview counts only newly eligible events'
);

select is(
    (select claims ->> 'held_count' from _retention_preview),
    '2',
    'multiple active holds on one event count as one held event'
);

update public.settings_audit_investigation_holds
set released_at = clock_timestamp()
where event_id = 'e2000000-0000-4000-8000-000000000001';

select is(
    public.apply_settings_audit_retention(
        'e0000000-0000-4000-8000-000000000001'::uuid,
        180,
        0,
        'e4000000-0000-4000-8000-000000000001'::uuid,
        repeat('1', 64),
        (select claims from _retention_preview)
    ) ->> 'code',
    'stale_preview',
    'a changed held subset invalidates the preview receipt'
);

select ok(
    not exists (
        select 1
        from public.settings_audit_mutations
        where mutation_id = 'e4000000-0000-4000-8000-000000000001'::uuid
    ),
    'a stale hold preview does not claim its mutation ID'
);

create temporary table _same_count_preview as
select public.preview_settings_audit_retention(
    'e0000000-0000-4000-8000-000000000001'::uuid, 180
) as claims;

update public.settings_audit_events
set occurred_at = now() - interval '100 days'
where id = 'e2000000-0000-4000-8000-000000000001';

update public.settings_audit_events
set occurred_at = now() - interval '200 days'
where id = 'e2000000-0000-4000-8000-000000000003';

select is(
    (
        select claims ->> 'affected_count'
        from _same_count_preview
    ),
    '2',
    'the substituted event set keeps the preview count unchanged'
);

select is(
    public.apply_settings_audit_retention(
        'e0000000-0000-4000-8000-000000000001'::uuid,
        180,
        0,
        'e4000000-0000-4000-8000-000000000002'::uuid,
        repeat('2', 64),
        (select claims from _same_count_preview)
    ) ->> 'code',
    'stale_preview',
    'a changed affected set is rejected even when its count is unchanged'
);

select ok(
    not exists (
        select 1
        from public.settings_audit_mutations
        where mutation_id = 'e4000000-0000-4000-8000-000000000002'::uuid
    ),
    'a stale exact-set preview does not claim its mutation ID'
);

create temporary table _current_preview as
select public.preview_settings_audit_retention(
    'e0000000-0000-4000-8000-000000000001'::uuid, 180
) as claims;

select is(
    (select claims ->> 'held_count' from _current_preview),
    '1',
    'the current impact preview reports only the still-active hold'
);

select is(
    public.apply_settings_audit_retention(
        'e0000000-0000-4000-8000-000000000001'::uuid,
        180,
        0,
        'e4000000-0000-4000-8000-000000000003'::uuid,
        repeat('3', 64),
        (select claims from _current_preview)
    ) ->> 'changed',
    'true',
    'the exact current preview can be confirmed'
);

update public.app_settings
set pending_effective_at = now() - interval '1 second'
where setting_key = 'settings_audit.retention_days';

select is(
    public.get_settings_audit_retention(
        'e0000000-0000-4000-8000-000000000001'::uuid
    ) ->> 'active_days',
    '180',
    'a pending period becomes effective by timestamp before cleanup runs'
);

select ok(
    public.get_settings_audit_retention(
        'e0000000-0000-4000-8000-000000000001'::uuid
    ) -> 'pending_days' = 'null'::jsonb
    and public.get_settings_audit_retention(
        'e0000000-0000-4000-8000-000000000001'::uuid
    ) ->> 'revision' = '2',
    'logical activation clears pending state and advances the effective revision'
);

select throws_ok(
    $$delete from public.settings_audit_investigation_holds
      where event_id = 'e2000000-0000-4000-8000-000000000002'::uuid$$,
    '42501',
    'investigation holds are removed with their audit event',
    'active investigation holds cannot be deleted directly'
);

create temporary table _cleanup_run_baseline as
select count(*)::integer as run_count
from public.settings_audit_cleanup_runs;

create function pg_temp.reject_settings_audit_cleanup_run()
returns trigger
language plpgsql
as $$
begin
    raise exception using
        errcode = 'P0001',
        message = 'forced cleanup run insertion failure';
end;
$$;

create trigger settings_audit_test_reject_cleanup_run
before insert on public.settings_audit_cleanup_runs
for each row
execute function pg_temp.reject_settings_audit_cleanup_run();

select throws_ok(
    $$select public.cleanup_settings_audit_retention()$$,
    'P0001',
    'forced cleanup run insertion failure',
    'a cleanup evidence failure aborts cleanup'
);

drop trigger settings_audit_test_reject_cleanup_run
on public.settings_audit_cleanup_runs;

select ok(
    exists (
        select 1
        from public.settings_audit_events
        where id = 'e2000000-0000-4000-8000-000000000003'::uuid
    ),
    'event deletion rolls back when cleanup evidence cannot be recorded'
);

create temporary table _cleanup_result as
select public.cleanup_settings_audit_retention() as result;

select is(
    (select result ->> 'deleted_count' from _cleanup_result),
    '2',
    'cleanup deletes the two expired unheld events'
);

select is(
    (select result ->> 'held_candidate_count' from _cleanup_result),
    '1',
    'cleanup counts distinct expired events excluded by active holds'
);

select is(
    (
        select run.retention_days::text || ':' || run.policy_revision::text
            || ':' || run.deleted_count::text || ':' || run.held_candidate_count::text
        from public.settings_audit_cleanup_runs as run
        order by run.id desc
        limit 1
    ),
    '180:2:2:1',
    'cleanup evidence records the applied period, revision, and actual counts'
);

select ok(
    (
        select run.cutoff_at = run.run_at - interval '180 days'
        from public.settings_audit_cleanup_runs as run
        order by run.id desc
        limit 1
    ),
    'cleanup evidence records the exact rolling-day cutoff'
);

select ok(
    exists (
        select 1
        from public.settings_audit_events
        where id = 'e2000000-0000-4000-8000-000000000002'::uuid
    )
    and not exists (
        select 1
        from public.settings_audit_events
        where id = 'e2000000-0000-4000-8000-000000000003'::uuid
    ),
    'cleanup retains held events and removes expired unheld events'
);

select is(
    (
        select count(*)::integer
        from public.settings_audit_cleanup_runs
    ),
    (select run_count + 1 from _cleanup_run_baseline),
    'a failed cleanup adds no run record and a successful cleanup adds one'
);

select * from finish();
rollback;
