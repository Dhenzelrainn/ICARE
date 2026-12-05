begin;

select plan(19);

insert into auth.users (id, email)
select ('d1000000-0000-4000-8000-00000000000' || n)::uuid,
       'decide-' || n || '@example.test'
from generate_series(1, 4) as n;

insert into public.daycares (id, name, timezone_name)
values
    ('d2000000-0000-4000-8000-000000000001', 'Decision One', 'Asia/Manila'),
    ('d2000000-0000-4000-8000-000000000002', 'Decision Two', 'Asia/Manila');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('d1000000-0000-4000-8000-000000000001', 'decide.admin', 'Admin', 'active', 'd2000000-0000-4000-8000-000000000001'),
    ('d1000000-0000-4000-8000-000000000002', 'decide.other', 'Admin', 'active', 'd2000000-0000-4000-8000-000000000002'),
    ('d1000000-0000-4000-8000-000000000003', 'decide.teacher', 'Teacher', 'active', 'd2000000-0000-4000-8000-000000000001'),
    ('d1000000-0000-4000-8000-000000000004', 'decide.superadmin', 'SuperAdmin', 'active', null);

insert into public.school_years (id, daycare_id, name, starts_on, ends_on)
values
    ('d3000000-0000-4000-8000-000000000001', 'd2000000-0000-4000-8000-000000000001',
     '2026-2027', '2026-06-15', '2027-03-19'),
    ('d3000000-0000-4000-8000-000000000002', 'd2000000-0000-4000-8000-000000000001',
     '2025-2026', '2025-06-15', '2026-03-19');

insert into public.sections (id, daycare_id, school_year_id, name)
values
    ('d4000000-0000-4000-8000-000000000001', 'd2000000-0000-4000-8000-000000000001',
     'd3000000-0000-4000-8000-000000000001', 'Pre-K'),
    ('d4000000-0000-4000-8000-000000000002', 'd2000000-0000-4000-8000-000000000001',
     'd3000000-0000-4000-8000-000000000002', 'Pre-K');

-- 1: one seat. 2: two seats, one already placed. 3: last year's.
insert into public.batches (id, daycare_id, section_id, name, session_period, capacity)
values
    ('d5000000-0000-4000-8000-000000000001', 'd2000000-0000-4000-8000-000000000001',
     'd4000000-0000-4000-8000-000000000001', 'Morning', 'AM', 1),
    ('d5000000-0000-4000-8000-000000000002', 'd2000000-0000-4000-8000-000000000001',
     'd4000000-0000-4000-8000-000000000001', 'Afternoon', 'PM', 2),
    ('d5000000-0000-4000-8000-000000000003', 'd2000000-0000-4000-8000-000000000001',
     'd4000000-0000-4000-8000-000000000002', 'Morning', 'AM', 5);

insert into public.students (id, daycare_id, first_name, last_name)
values ('d6000000-0000-4000-8000-000000000001', 'd2000000-0000-4000-8000-000000000001',
        'Placed', 'Child');
insert into public.student_batch_placements (daycare_id, student_id, batch_id, starts_on)
values ('d2000000-0000-4000-8000-000000000001', 'd6000000-0000-4000-8000-000000000001',
        'd5000000-0000-4000-8000-000000000002', '2026-06-15');

insert into public.enrollment_settings
    (school_year_id, daycare_id, age_cutoff_on, window_opens_at, window_closes_at,
     confirmed_at, enabled)
values ('d3000000-0000-4000-8000-000000000001', 'd2000000-0000-4000-8000-000000000001',
        '2026-06-15', now() - interval '1 day', now() + interval '1 day', now(), true);
insert into public.enrollment_programs (school_year_id, name, min_age_months, max_age_months)
values ('d3000000-0000-4000-8000-000000000001', 'Pre-Kindergarten', 36, 59);

insert into public.privacy_notice_versions (version, body, published_by)
values (9002, 'Test notice', 'd1000000-0000-4000-8000-000000000004');
update public.privacy_notice set current_version = 9002;
-- Only this fixture's year may be open inside the rolled-back test.
update public.enrollment_settings set enabled = false
where school_year_id <> 'd3000000-0000-4000-8000-000000000001';

create temporary table applications (n integer primary key, id uuid not null);

do $$
begin
    for n in 1..4 loop
        perform public.submit_enrollment_application('guardian@example.test', jsonb_build_object(
            'first_name', 'Synthetic', 'middle_name', '', 'last_name', 'Decide' || n,
            'suffix', '', 'birth_date', '2023-06-15', 'sex', 'Female',
            'address_line', '1 Test Street', 'barangay', 'Test',
            'guardian_first_name', 'Synthetic', 'guardian_last_name', 'Guardian', 'guardian_relationship', 'Parent',
            'guardian_mobile', '09170000000',
            'emergency_name', 'Synthetic Contact', 'emergency_relationship', 'Aunt',
            'emergency_mobile', '09170000001',
            'allergies', '', 'medical_conditions', '', 'preferred_session', 'AM',
            'privacy_version', 9002, 'privacy_consent', true));
        insert into applications
        select n, id from public.enrollment_applications where child_last_name = 'Decide' || n;
    end loop;
end;
$$;

create function pg_temp.decide(
    p_n integer, p_decision text, p_batch integer default null, p_reason text default '',
    p_actor integer default 1, p_revision integer default 1
)
returns jsonb
language sql
as $$
    select public.decide_enrollment_application(
        ('d1000000-0000-4000-8000-00000000000' || p_actor)::uuid,
        (select id from applications where n = p_n),
        p_revision, p_decision,
        ('d5000000-0000-4000-8000-00000000000' || p_batch)::uuid,
        p_reason)
$$;

select throws_ok($$ select pg_temp.decide(1, 'approve', 1, '', 3) $$,
    'P0001', 'not_admin', 'a Teacher cannot decide');
select throws_ok($$ select pg_temp.decide(1, 'approve', 1, '', 2) $$,
    'P0001', 'not_found', 'another daycare cannot see the application');
select throws_ok($$ select pg_temp.decide(1, 'approve', 1, '', 1, 2) $$,
    'P0001', 'stale_application', 'the revision must match');
select throws_ok($$ select pg_temp.decide(1, 'approve', 3) $$,
    'P0001', 'invalid_batch', 'a batch of another school year is refused');
select throws_ok($$ select pg_temp.decide(1, 'approve') $$,
    'P0001', 'invalid_batch', 'approval needs a batch');
select is(public.enrollment_batch_slots_left('d5000000-0000-4000-8000-000000000002'), 1,
    'a placed student takes a seat');
select is(pg_temp.decide(1, 'approve', 1) ->> 'status', 'Approved', 'approval succeeds');
select results_eq(
    $$ select assigned_batch_id, revision, decided_by, decided_at is not null
       from public.enrollment_applications where id = (select id from applications where n = 1) $$,
    $$ values ('d5000000-0000-4000-8000-000000000001'::uuid, 2,
               'd1000000-0000-4000-8000-000000000001'::uuid, true) $$,
    'approval records the batch, revision and actor');
select throws_ok($$ select pg_temp.decide(1, 'reject', null, 'Late', 1, 2) $$,
    'P0001', 'already_decided', 'a decision is final');
select throws_ok($$ select pg_temp.decide(2, 'approve', 1) $$,
    'P0001', 'no_slots', 'a full batch is refused');
select throws_ok($$ select pg_temp.decide(2, 'reject', null, '   ') $$,
    'P0001', 'reason_required', 'rejection needs a reason');
select throws_ok($$ select pg_temp.decide(2, 'reject', null, repeat('x', 501)) $$,
    'P0001', 'reason_required', 'a reason is at most 500 characters');
select is(pg_temp.decide(2, 'reject', null, ' No documents. ') ->> 'status', 'Rejected',
    'rejection succeeds');
select is(
    (select decision_reason from public.enrollment_applications
     where id = (select id from applications where n = 2)),
    'No documents.', 'the reason is trimmed');
select results_eq(
    $$ select action, detail ?| array['reason', 'child_first_name']
       from public.enrollment_audit_events
       where daycare_id = 'd2000000-0000-4000-8000-000000000001' order by occurred_at $$,
    $$ values ('application.approved', false), ('application.rejected', false) $$,
    'each decision is audited without applicant data');

update public.batches set capacity = 0 where id = 'd5000000-0000-4000-8000-000000000001';
select is(public.enrollment_batch_slots_left('d5000000-0000-4000-8000-000000000001'), 0,
    'slots never go below zero');

select results_eq(
    $$ select b ->> 'name', (b ->> 'slots_left')::integer
       from jsonb_array_elements(public.get_enrollment_application(
           'd1000000-0000-4000-8000-000000000001',
           (select id from applications where n = 3)) -> 'batches') as b
       order by 1 $$,
    $$ values ('Afternoon', 1), ('Morning', 0) $$,
    'the detail lists this year''s batches with their free seats');
select is(
    public.get_enrollment_application(
        'd1000000-0000-4000-8000-000000000001',
        (select id from applications where n = 1)) ->> 'assigned_batch',
    'Pre-K Morning', 'the detail names the assigned batch');
select ok(
    not has_function_privilege('anon',
        'public.decide_enrollment_application(uuid, uuid, integer, text, uuid, text)', 'execute')
    and not has_function_privilege('authenticated',
        'public.decide_enrollment_application(uuid, uuid, integer, text, uuid, text)', 'execute'),
    'only the server can decide');

select * from finish();
rollback;
