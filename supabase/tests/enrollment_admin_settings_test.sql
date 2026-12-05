begin;

select plan(19);

insert into auth.users (id, email)
select ('a1000000-0000-4000-8000-00000000000' || n)::uuid,
       'settings-' || n || '@example.test'
from generate_series(1, 3) as n;

insert into public.daycares (id, name, timezone_name)
values
    ('a2000000-0000-4000-8000-000000000001', 'Settings One', 'Asia/Manila'),
    ('a2000000-0000-4000-8000-000000000002', 'Settings Two', 'Asia/Manila');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('a1000000-0000-4000-8000-000000000001', 'settings.admin', 'Admin', 'active', 'a2000000-0000-4000-8000-000000000001'),
    ('a1000000-0000-4000-8000-000000000002', 'settings.other', 'Admin', 'active', 'a2000000-0000-4000-8000-000000000002'),
    ('a1000000-0000-4000-8000-000000000003', 'settings.teacher', 'Teacher', 'active', 'a2000000-0000-4000-8000-000000000001');

create function pg_temp.settings(p_changes jsonb default '{}'::jsonb)
returns jsonb
language sql
as $$
    select jsonb_build_object(
        'name', '2026-2027', 'starts_on', '2026-06-15', 'ends_on', '2027-03-19',
        'age_cutoff_on', '2026-06-15',
        'opens_at', '2026-01-01T08:00', 'closes_at', '2099-01-01T17:00',
        'eligibility_contact', '', 'enabled', false, 'confirmed', false,
        'programs', '[{"name":"Pre-Kindergarten 1","min_age_months":36,"max_age_months":47}]'::jsonb,
        'requirements', '[{"code":"birth_certificate","label":"Birth Certificate","kind":"document","is_required":true}]'::jsonb,
        'batches', '[{"id":null,"section":"Pre-K","name":"Morning","session_period":"AM","capacity":25}]'::jsonb
    ) || p_changes
$$;

create function pg_temp.save(p_revision integer, p_changes jsonb default '{}'::jsonb, p_actor integer default 1)
returns jsonb
language sql
as $$
    select public.save_enrollment_settings(
        ('a1000000-0000-4000-8000-00000000000' || p_actor)::uuid,
        (select id from public.school_years
         where daycare_id = 'a2000000-0000-4000-8000-000000000001' and name = '2026-2027'),
        p_revision,
        pg_temp.settings(p_changes))
$$;

select throws_ok($$ select pg_temp.save(0, '{}', 3) $$, 'P0001', 'not_admin', 'a Teacher cannot save');
select throws_ok($$ select pg_temp.save(0, '{"enabled":true}') $$,
    'P0001', 'not_confirmed', 'opening needs the municipality confirmation');
select throws_ok($$ select pg_temp.save(0, '{"enabled":true,"confirmed":true,"programs":[]}') $$,
    'P0001', 'program_required', 'opening needs an age program');
select throws_ok($$ select pg_temp.save(0, '{"age_cutoff_on":""}') $$,
    'P0001', 'invalid_settings', 'a missing date is refused');
select is((select count(*) from public.school_years
           where daycare_id = 'a2000000-0000-4000-8000-000000000001'),
    0::bigint, 'a refused save leaves nothing behind');

select is(pg_temp.save(0) ->> 'revision', '1', 'the first save creates the settings');
select is(
    (select concat_ws('/', session_period, capacity) from public.batches
     where daycare_id = 'a2000000-0000-4000-8000-000000000001'),
    'AM/25', 'the batch keeps its session and capacity');
select throws_ok($$ select pg_temp.save(0) $$, 'P0001', 'stale_settings', 'an older revision is refused');
select throws_ok(
    $$ select pg_temp.save(1, '{"batches":[],"programs":[{"name":"A","min_age_months":36,"max_age_months":48},{"name":"B","min_age_months":48,"max_age_months":59}]}') $$,
    'P0001', 'overlapping_programs', 'age bands cannot overlap');
select throws_ok($$ select pg_temp.save(1) $$,
    'P0001', 'duplicate_name', 'the same new batch cannot be added twice');

select is(public.open_enrollment(), null, 'a closed save does not open intake');
select is(pg_temp.save(1, '{"batches":[],"enabled":true,"confirmed":true}') ->> 'revision', '2', 'a confirmed save can open');
select is(public.open_enrollment() ->> 'school_year', '2026-2027', 'the public portal is open');

select is(
    public.get_enrollment_admin_settings('a1000000-0000-4000-8000-000000000001') #>> '{years,0,opens_at}',
    '2026-01-01T08:00', 'the window is read back in daycare time');
select is(
    public.get_enrollment_admin_settings('a1000000-0000-4000-8000-000000000002') -> 'years',
    '[]'::jsonb, 'another daycare Admin sees none of it');
select throws_ok(
    $$ select public.save_enrollment_settings(
        'a1000000-0000-4000-8000-000000000002',
        (select id from public.school_years where daycare_id = 'a2000000-0000-4000-8000-000000000001'),
        2, pg_temp.settings('{"batches":[]}')) $$,
    'P0001', 'not_found', 'another daycare Admin cannot change it');
select throws_ok(
    $$ select public.save_enrollment_settings(
        'a1000000-0000-4000-8000-000000000002', null, 0,
        pg_temp.settings('{"enabled":true,"confirmed":true,"batches":[]}')) $$,
    'P0001', 'another_year_open', 'two school years cannot be open at once');

select is((select count(*) from public.enrollment_audit_events), 2::bigint, 'each accepted save is audited');
select ok(
    not has_function_privilege('authenticated', 'public.save_enrollment_settings(uuid,uuid,integer,jsonb)', 'execute')
    and not has_function_privilege('anon', 'public.get_enrollment_admin_settings(uuid)', 'execute')
    and not has_table_privilege('authenticated', 'public.enrollment_audit_events', 'select'),
    'only the server reads or writes settings');

select * from finish();
rollback;
