begin;

select plan(27);

insert into auth.users (id, email) values
    ('a1111111-0000-4000-8000-000000000001', 'hfr-super@example.test'),
    ('a1111111-0000-4000-8000-000000000002', 'hfr-admin@example.test'),
    ('a1111111-0000-4000-8000-000000000003', 'hfr-student@example.test');
insert into public.daycares (id, name, timezone_name)
values ('d1111111-0000-4000-8000-000000000001', 'Retention Test', 'Asia/Manila');
insert into public.profiles (id, username, role, status, daycare_id) values
    ('a1111111-0000-4000-8000-000000000001', 'hfr.super', 'SuperAdmin', 'active', null),
    ('a1111111-0000-4000-8000-000000000002', 'hfr.admin', 'Admin', 'active',
     'd1111111-0000-4000-8000-000000000001'),
    ('a1111111-0000-4000-8000-000000000003', 'hfr.student', 'Student', 'active',
     'd1111111-0000-4000-8000-000000000001');

delete from public.help_feedback_reports;

-- b1: Admin 100 days, b2: Admin 181, b3: Student 100, b4: Student 181,
-- b5: Admin open and old.
insert into public.help_feedback_reports (
    id, reporter_id, category, title, description, status, resolved_at, created_at
)
select ('b1111111-0000-4000-8000-00000000000' || n)::uuid,
    ('a1111111-0000-4000-8000-00000000000' || reporter)::uuid,
    'bug', 'Report ' || n, 'Fixture', status,
    case when status = 'resolved'
        then clock_timestamp() - make_interval(days => age) end,
    clock_timestamp() - make_interval(days => age)
from (values
    (1, 2, 'resolved', 100), (2, 2, 'resolved', 181),
    (3, 3, 'resolved', 100), (4, 3, 'resolved', 181), (5, 2, 'new', 400)
) as fixture(n, reporter, status, age);

create function pg_temp.visible() returns text language sql as $$
    select coalesce(string_agg(right(id::text, 1), ',' order by id), '')
    from public.visible_help_feedback_reports;
$$;
create function pg_temp.preview(p_days integer) returns jsonb language sql as $$
    select public.preview_help_feedback_retention(
        'a1111111-0000-4000-8000-000000000001', p_days);
$$;
create function pg_temp.apply(
    p_days integer, p_revision bigint, p_mutation integer, p_claims jsonb
) returns jsonb language sql as $$
    select public.apply_help_feedback_retention(
        'a1111111-0000-4000-8000-000000000001', p_days, p_revision,
        ('c1111111-0000-4000-8000-00000000000' || p_mutation)::uuid,
        repeat('a', 64), p_claims);
$$;
create temp table claims (name text primary key, body jsonb);

select is(pg_temp.visible(), '1,3,5',
    'by default every role expires at 180 days and open reports stay');
select ok(not has_table_privilege(
    'authenticated', 'public.visible_help_feedback_reports', 'select'),
    'signed-in clients cannot read the view directly');
select ok(not has_table_privilege(
    'service_role', 'public.help_feedback_retention', 'select,update'),
    'the policy changes only through its functions');
set local role service_role;
select lives_ok(
    'select count(*) from public.visible_help_feedback_reports',
    'the server role can read through the view');
reset role;

select throws_ok($$ select pg_temp.preview(89) $$, '22023', null,
    '89 days is below the approved minimum');
select throws_ok($$ select pg_temp.preview(366) $$, '22023', null,
    '366 days is above the approved maximum');
select throws_ok($$
    select public.get_help_feedback_retention(
        'a1111111-0000-4000-8000-000000000002')
$$, '42501', null, 'an Admin cannot read the policy');

insert into claims values ('short', pg_temp.preview(90));
select is((select body ->> 'affected_count' from claims where name = 'short'),
    '1', 'only the Admin report becomes newly eligible');

select is(pg_temp.apply(90, 0, 1, null) ->> 'code', 'stale_preview',
    'a change without a preview is rejected');
select is(pg_temp.apply(
    90, 0, 1,
    (select body || jsonb_build_object('affected_digest', repeat('0', 64))
     from claims where name = 'short')
) ->> 'code', 'stale_preview',
    'an equal count with different records is rejected');

insert into claims values ('applied',
    pg_temp.apply(90, 0, 2, (select body from claims where name = 'short')));
select is((select body ->> 'pending_days' from claims where name = 'applied'),
    '90', 'a shorter period is scheduled');
select is((select body ->> 'active_days' from claims where name = 'applied'),
    '180', 'the previous period stays active during the grace period');
select ok((select (body ->> 'pending_effective_at')::timestamptz
    between clock_timestamp() + interval '7 days' - interval '1 minute'
        and clock_timestamp() + interval '7 days'
    from claims where name = 'applied'),
    'the shorter period starts seven days after confirmation');
select is(pg_temp.visible(), '1,3,5', 'nothing expires during the grace period');
select is(
    pg_temp.apply(90, 0, 2, (select body from claims where name = 'short')),
    (select body from claims where name = 'applied'),
    'retrying a committed change returns the same result');
select is(pg_temp.apply(90, 0, 3, (select body from claims where name = 'short'))
    ->> 'code', 'stale_revision', 'a second change on the old revision is rejected');
select is((select count(*) from public.settings_audit_events
    where setting_key = 'retention.help_feedback'), 1::bigint,
    'one change writes one audit event');

insert into claims values ('same', pg_temp.preview(90));
select is(
    pg_temp.apply(90, 1, 4, (select body from claims where name = 'same'))
        ->> 'pending_effective_at',
    (select body ->> 'pending_effective_at' from claims where name = 'applied'),
    'asking for the scheduled period again does not restart the grace period');

insert into claims values ('cancel', pg_temp.preview(180));
select is(
    pg_temp.apply(180, 1, 5, (select body from claims where name = 'cancel'))
        ->> 'pending_days',
    null, 'choosing the active period cancels the scheduled change');

-- Failed audit must roll the policy back.
alter table public.settings_audit_events
    add constraint hfr_block_audit check (false) not valid;
insert into claims values ('blocked', pg_temp.preview(365));
select throws_ok($$
    select pg_temp.apply(365, 2, 6,
        (select body from claims where name = 'blocked'))
$$, '23514', null, 'a failed audit write fails the change');
select is((select active_days from public.help_feedback_retention), 180,
    'the policy is unchanged when the audit fails');
alter table public.settings_audit_events drop constraint hfr_block_audit;

insert into claims values ('short2', pg_temp.preview(90));
select is(
    pg_temp.apply(90, 2, 7, (select body from claims where name = 'short2'))
        ->> 'pending_days',
    '90', 'the shorter period is scheduled again');
update public.help_feedback_retention
set pending_effective_at = clock_timestamp() where id;
select is(pg_temp.visible(), '3,5',
    'once due, the Admin report is hidden and the Student report keeps 180 days');
select is(
    (select revision from private.help_feedback_retention_at(clock_timestamp())),
    4::bigint, 'a due change counts as the next revision');

select is(public.delete_expired_help_feedback_reports(), 3::bigint,
    'cleanup deletes exactly the hidden reports');
select is(
    (select string_agg(right(id::text, 1), ',' order by id)
     from public.help_feedback_reports),
    '3,5', 'cleanup and reads agree');

insert into claims values ('longer', pg_temp.preview(365));
select is(
    pg_temp.apply(365, 4, 8, (select body from claims where name = 'longer'))
        ->> 'active_days',
    '365', 'a longer period applies immediately');

select * from finish();
rollback;
