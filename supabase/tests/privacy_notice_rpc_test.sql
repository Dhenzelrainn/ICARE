begin;
select plan(36);

insert into auth.users (id, email)
values
    ('f3000000-0000-4000-8000-000000000001', 'privacy-superadmin@example.test'),
    ('f3000000-0000-4000-8000-000000000002', 'privacy-admin@example.test');

insert into public.daycares (id, name, timezone_name)
values ('f4000000-0000-4000-8000-000000000001', 'Privacy Test', 'Asia/Manila');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('f3000000-0000-4000-8000-000000000001', 'privacy.superadmin',
     'SuperAdmin', 'active', null),
    ('f3000000-0000-4000-8000-000000000002', 'privacy.admin',
     'Admin', 'active', 'f4000000-0000-4000-8000-000000000001');

-- Make the starting point independent of earlier local use; rolled back below.
update public.privacy_notice
set draft_body = null, current_version = null, revision = 0 where id;
alter table public.privacy_notice_versions disable trigger user;
delete from public.privacy_notice_versions where true;
alter table public.privacy_notice_versions enable trigger user;

select ok(
    has_function_privilege('service_role', signature, 'EXECUTE')
    and not has_function_privilege('anon', signature, 'EXECUTE')
    and not has_function_privilege('authenticated', signature, 'EXECUTE'),
    'only service_role executes ' || signature
)
from unnest(array[
    'public.read_public_privacy_notice()',
    'public.get_privacy_notice(uuid)',
    'public.save_privacy_notice_draft(uuid,text,bigint,uuid,text)',
    'public.publish_privacy_notice(uuid,bigint,uuid,text)',
    'public.list_privacy_notice_versions(uuid,integer,integer)',
    'public.get_privacy_notice_version(uuid,integer)'
]) as signature;

create function pg_temp.save(
    body text, revision bigint, mutation integer,
    actor uuid default 'f3000000-0000-4000-8000-000000000001'
) returns jsonb language sql as $$
    select public.save_privacy_notice_draft(
        actor, body, revision,
        ('f5000000-0000-4000-8000-' || lpad(mutation::text, 12, '0'))::uuid,
        lpad(mutation::text, 64, '0'))
$$;

create function pg_temp.publish(
    revision bigint, mutation integer,
    actor uuid default 'f3000000-0000-4000-8000-000000000001'
) returns jsonb language sql as $$
    select public.publish_privacy_notice(
        actor, revision,
        ('f5000000-0000-4000-8000-' || lpad(mutation::text, 12, '0'))::uuid,
        lpad(mutation::text, 64, '0'))
$$;

create function pg_temp.events() returns integer language sql as $$
    select count(*)::integer from public.settings_audit_events
    where setting_key = 'operations.privacy_notice'
      and actor_id = 'f3000000-0000-4000-8000-000000000001'
$$;

select is(public.read_public_privacy_notice(), null, 'nothing is public before publishing');

select throws_ok(call, '42501', null, 'a non Super Admin is refused: ' || call)
from unnest(array[
    $$select public.get_privacy_notice('f3000000-0000-4000-8000-000000000002')$$,
    $$select pg_temp.save('x', 0, 1, 'f3000000-0000-4000-8000-000000000002')$$,
    $$select pg_temp.publish(0, 2, 'f3000000-0000-4000-8000-000000000002')$$,
    $$select * from public.list_privacy_notice_versions('f3000000-0000-4000-8000-000000000002', null, 10)$$,
    $$select public.get_privacy_notice_version('f3000000-0000-4000-8000-000000000002', 1)$$
]) as call;

select is(pg_temp.publish(0, 3) ->> 'code', 'no_draft', 'there is nothing to publish yet');
select throws_ok($$select pg_temp.save('  ', 0, 4)$$, '22023', null, 'a blank draft is rejected');

select is(pg_temp.save('First secret notice', 0, 10) ->> 'revision', '1', 'a draft saves');
select is(public.read_public_privacy_notice(), null, 'a draft is never public');
select is(pg_temp.events(), 1, 'the draft save is audited');
select is(pg_temp.save('First secret notice', 0, 10) ->> 'revision', '1', 'a retry replays');
select is(pg_temp.save('Other', 0, 11) ->> 'code', 'stale_revision', 'a stale editor conflicts');
select is(pg_temp.publish(1, 10) ->> 'code', 'mutation_id_reused', 'a reused ID conflicts');
select is(pg_temp.save('First secret notice', 1, 12) ->> 'changed', 'false', 'an unchanged draft is a no-op');
select is(pg_temp.events(), 1, 'conflicts, replays, and no-ops add no event');

select is(pg_temp.publish(1, 20) ->> 'version', '1', 'publishing creates version 1');
select is(
    public.read_public_privacy_notice() - 'published_at',
    '{"version":1,"body":"First secret notice"}'::jsonb,
    'the public read returns only the published fields'
);
select is(
    public.get_privacy_notice('f3000000-0000-4000-8000-000000000001') ->> 'draft_body',
    null, 'publishing clears the draft'
);
select is(pg_temp.save('First secret notice', 2, 21) ->> 'changed', 'false',
    'saving the published text unchanged makes no draft');

select is(pg_temp.save('Second notice', 2, 30) ->> 'revision', '3', 'a new draft saves');
select is(public.read_public_privacy_notice() ->> 'body', 'First secret notice',
    'a new draft leaves the public notice alone');

create function pg_temp.fail_audit() returns trigger language plpgsql as $$
begin raise exception 'audit refused'; end $$;
create trigger fail_privacy_audit before insert on public.settings_audit_events
for each row execute function pg_temp.fail_audit();
select throws_ok($$select pg_temp.publish(3, 31)$$, 'P0001', 'audit refused',
    'an audit failure aborts publication');
select is(
    (select count(*)::integer from public.privacy_notice_versions),
    1, 'the failed publication left no version'
);
drop trigger fail_privacy_audit on public.settings_audit_events;

select is(pg_temp.publish(3, 32) ->> 'version', '2', 'versions increase');
select results_eq(
    $$select version from public.list_privacy_notice_versions('f3000000-0000-4000-8000-000000000001', null, 10)$$,
    $$values (2), (1)$$,
    'history is newest first'
);
select results_eq(
    $$select version from public.list_privacy_notice_versions('f3000000-0000-4000-8000-000000000001', 2, 10)$$,
    $$values (1)$$,
    'history pages by version'
);
select is(
    public.get_privacy_notice_version('f3000000-0000-4000-8000-000000000001', 1) ->> 'body',
    'First secret notice', 'an old version is unchanged'
);
select is(
    (select count(*)::integer from public.settings_audit_events as event
     where event.actor_id = 'f3000000-0000-4000-8000-000000000001'
       and (event.before_value::text || event.after_value::text) ~* 'secret|second notice'),
    0, 'audit events carry no notice text'
);
select is(
    (select count(*)::integer from public.settings_audit_mutations as mutation
     where mutation.actor_id = 'f3000000-0000-4000-8000-000000000001'
       and mutation.response::text ~* 'secret|second notice'),
    0, 'stored replay responses carry no notice text'
);

select * from finish();
rollback;
