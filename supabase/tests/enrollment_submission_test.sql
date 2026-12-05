begin;

select plan(49);

insert into auth.users (id, email)
select ('e1000000-0000-4000-8000-00000000000' || n)::uuid,
       'enroll-' || n || '@example.test'
from generate_series(1, 4) as n;

insert into public.daycares (id, name, timezone_name)
values
    ('e2000000-0000-4000-8000-000000000001', 'Enrollment One', 'Asia/Manila'),
    ('e2000000-0000-4000-8000-000000000002', 'Enrollment Two', 'Asia/Manila');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('e1000000-0000-4000-8000-000000000001', 'enroll.admin', 'Admin', 'active', 'e2000000-0000-4000-8000-000000000001'),
    ('e1000000-0000-4000-8000-000000000002', 'enroll.other', 'Admin', 'active', 'e2000000-0000-4000-8000-000000000002'),
    ('e1000000-0000-4000-8000-000000000003', 'enroll.teacher', 'Teacher', 'active', 'e2000000-0000-4000-8000-000000000001'),
    ('e1000000-0000-4000-8000-000000000004', 'enroll.superadmin', 'SuperAdmin', 'active', null);

-- Provisional SY 2026-2027 local test data, not product rules.
insert into public.school_years (id, daycare_id, name, starts_on, ends_on)
values ('e3000000-0000-4000-8000-000000000001', 'e2000000-0000-4000-8000-000000000001',
        '2026-2027', '2026-06-15', '2027-03-19');

insert into public.sections (id, daycare_id, school_year_id, name)
values ('e4000000-0000-4000-8000-000000000001', 'e2000000-0000-4000-8000-000000000001',
        'e3000000-0000-4000-8000-000000000001', 'Pre-K');

insert into public.batches (id, daycare_id, section_id, name, session_period)
values ('e5000000-0000-4000-8000-000000000001', 'e2000000-0000-4000-8000-000000000001',
        'e4000000-0000-4000-8000-000000000001', 'Morning', 'AM');

select throws_ok(
    $$ update public.batches set session_period = 'Noon'
       where id = 'e5000000-0000-4000-8000-000000000001' $$,
    '23514', null, 'a batch session is AM, PM or unset');

insert into public.enrollment_settings
    (school_year_id, daycare_id, age_cutoff_on, window_opens_at, window_closes_at)
values ('e3000000-0000-4000-8000-000000000001', 'e2000000-0000-4000-8000-000000000001',
        '2026-06-15', now() - interval '1 day', now() + interval '1 day');

insert into public.enrollment_programs (school_year_id, name, min_age_months, max_age_months)
values
    ('e3000000-0000-4000-8000-000000000001', 'Pre-Kindergarten 1', 36, 47),
    ('e3000000-0000-4000-8000-000000000001', 'Pre-Kindergarten 2', 48, 59);

select throws_ok(
    $$ insert into public.enrollment_programs (school_year_id, name, min_age_months, max_age_months)
       values ('e3000000-0000-4000-8000-000000000001', 'Overlap', 47, 50) $$,
    '23P01', null, 'age bands in one school year cannot overlap');

insert into public.enrollment_requirements (school_year_id, code, label, kind, is_required)
values
    ('e3000000-0000-4000-8000-000000000001', 'birth_certificate', 'Birth Certificate (PSA or Local Civil Registrar)', 'document', true),
    ('e3000000-0000-4000-8000-000000000001', 'immunization_card', 'Immunization Card', 'document', false),
    ('e3000000-0000-4000-8000-000000000001', 'guardian_interview', 'Guardian Interview', 'verification', true);

-- A published notice to consent to, whatever the database already has.
insert into public.privacy_notice_versions (version, body, published_by)
values (9001, 'Test notice', 'e1000000-0000-4000-8000-000000000004');
update public.privacy_notice set current_version = 9001;

create function pg_temp.submit(
    p_child integer, p_birth date, p_email text default 'guardian@example.test',
    p_changes jsonb default '{}'::jsonb
)
returns jsonb
language sql
as $$
    select public.submit_enrollment_application(p_email, jsonb_build_object(
        'first_name', 'Synthetic', 'middle_name', '', 'last_name', 'Child' || p_child,
        'suffix', '', 'birth_date', p_birth, 'sex', 'Female',
        'address_line', '1 Test Street', 'barangay', 'Test',
        'guardian_first_name', 'Synthetic', 'guardian_last_name', 'Guardian', 'guardian_relationship', 'Parent',
        'guardian_mobile', '09170000000',
        'emergency_name', 'Synthetic Contact', 'emergency_relationship', 'Aunt',
        'emergency_mobile', '09170000001',
        'allergies', '', 'medical_conditions', '', 'preferred_session', 'AM',
        'privacy_version', 9001, 'privacy_consent', true
    ) || p_changes)
$$;

-- Closed until enabled and municipality-confirmed, and only inside the window.
select throws_ok($$ select pg_temp.submit(1, '2023-06-15') $$,
    'P0001', 'enrollment_closed', 'a saved configuration alone does not open intake');
update public.enrollment_settings set enabled = true;
select throws_ok($$ select pg_temp.submit(1, '2023-06-15') $$,
    'P0001', 'enrollment_closed', 'enabled without municipality confirmation stays closed');
update public.enrollment_settings set confirmed_at = now(), enabled = false;
select throws_ok($$ select pg_temp.submit(1, '2023-06-15') $$,
    'P0001', 'enrollment_closed', 'confirmed but disabled stays closed');
update public.enrollment_settings set enabled = true;

-- Completed months at the configured cutoff.
create function pg_temp.assess(p_birth date)
returns text
language sql
as $$
    select concat_ws('/', r ->> 'result', r ->> 'age_months', r ->> 'program')
    from public.check_enrollment_eligibility(p_birth) as r
$$;

select is(pg_temp.assess('2023-06-16'), 'underage/35', '35 months is underage');
select is(pg_temp.assess('2023-06-15'), 'eligible/36/Pre-Kindergarten 1', '36 months is Pre-K1');
select is(pg_temp.assess('2022-06-16'), 'eligible/47/Pre-Kindergarten 1', '47 months is Pre-K1');
select is(pg_temp.assess('2022-06-15'), 'eligible/48/Pre-Kindergarten 2', '48 months is Pre-K2');
select is(pg_temp.assess('2021-06-16'), 'eligible/59/Pre-Kindergarten 2', '59 months is Pre-K2');
select is(pg_temp.assess('2021-06-15'), 'overage/60', '60 months is overage');

select throws_ok($$ select pg_temp.submit(35, '2023-06-16') $$,
    'P0001', 'age_ineligible', 'an underage child cannot be submitted');
select throws_ok($$ select pg_temp.submit(60, '2021-06-15') $$,
    'P0001', 'age_ineligible', 'an overage child cannot be submitted');
select is(pg_temp.submit(36, '2023-06-15') ->> 'program', 'Pre-Kindergarten 1', 'lower limit submits');
select is(pg_temp.submit(47, '2022-06-16') ->> 'age_months', '47', '47 months submits');
select is(pg_temp.submit(48, '2022-06-15') ->> 'program', 'Pre-Kindergarten 2', '48 months submits');
select is(pg_temp.submit(59, '2021-06-16') ->> 'age_months', '59', 'upper limit submits');

-- Incomplete application: accepted, flagged, verification tracked apart.
select is(pg_temp.submit(36, '2023-06-15') ->> 'status', 'Pending Review',
    'an application without documents is Pending Review');
select is(pg_temp.submit(36, '2023-06-15') -> 'missing_documents',
    '["Birth Certificate (PSA or Local Civil Registrar)"]'::jsonb, 'only required documents are flagged missing');
select is(pg_temp.submit(36, '2023-06-15') -> 'pending_verifications',
    '["Guardian Interview"]'::jsonb, 'verification steps are listed separately');

-- Retry: the same child and email, however it is capitalised.
select is(pg_temp.submit(36, '2023-06-15') ->> 'reference',
    pg_temp.submit(36, '2023-06-15', 'GUARDIAN@example.test', '{"first_name":"SYNTHETIC"}') ->> 'reference',
    'a retry keeps the reference');
select is((select count(*) from public.enrollment_applications), 4::bigint,
    'retries and refusals add no application');
select is(pg_temp.submit(36, '2023-06-15') ->> 'already_received', 'true',
    'a retry says it was already received');
select is(
    (select count(*) from public.enrollment_applications
     where guardian_email = 'guardian@example.test'),
    4::bigint, 'one guardian email can hold several children');
select throws_ok($$ select pg_temp.submit(7, '2023-06-15', 'g@example.test', '{"privacy_consent":false}') $$,
    'P0001', 'privacy_consent_required', 'consent is required');
select throws_ok($$ select pg_temp.submit(7, '2023-06-15', 'g@example.test', '{"guardian_mobile":"abc"}') $$,
    'P0001', 'invalid_application', 'a bad field is refused');

-- Assisted walk-in: a Teacher of this daycare, with or without an email.
create function pg_temp.assist(p_child integer, p_actor uuid, p_email text default null)
returns jsonb
language sql
as $$
    select public.submit_enrollment_application(p_email, jsonb_build_object(
        'first_name', 'Synthetic', 'last_name', 'Child' || p_child,
        'birth_date', '2023-06-15', 'sex', 'Female',
        'address_line', '1 Test Street', 'barangay', 'Test',
        'guardian_first_name', 'Synthetic', 'guardian_last_name', 'Guardian',
        'guardian_relationship', 'Parent', 'guardian_mobile', '09170000009',
        'emergency_name', 'Synthetic Contact', 'emergency_relationship', 'Aunt',
        'emergency_mobile', '09170000001',
        'privacy_version', 9001, 'privacy_consent', true
    ), p_actor)
$$;

select throws_ok($$ select pg_temp.assist(70, 'e1000000-0000-4000-8000-000000000001') $$,
    'P0001', 'not_teacher', 'an Admin cannot send an assisted application');
select throws_ok(
    $$ select pg_temp.assist(70, 'e1000000-0000-4000-8000-000000000003', 'ENROLL-3@example.test') $$,
    'P0001', 'staff_email', 'a staff email cannot stand in for the guardian');
select is(pg_temp.assist(70, 'e1000000-0000-4000-8000-000000000003') ->> 'status',
    'Pending Review', 'a Teacher assists without an email');
select is(pg_temp.assist(70, 'e1000000-0000-4000-8000-000000000003') ->> 'already_received',
    'true', 'an assisted retry adds nothing');
select is(
    (select concat_ws('/', enrollment_method, assisted_by, guardian_email is null, verified_at is not null)
     from public.enrollment_applications where child_last_name = 'Child70'),
    'assisted_walk_in/e1000000-0000-4000-8000-000000000003/t/t',
    'the record keeps who assisted');
select is(
    (select count(*) from public.enrollment_audit_events
     where action = 'application.assisted_submitted'),
    1::bigint, 'one audit event per assisted application');
select is(pg_temp.submit(36, '2023-06-15', 'other@example.test') ->> 'already_received', 'true',
    'the same child and guardian mobile is not duplicated under another email');
select throws_ok(
    $$ update public.enrollment_applications set guardian_email = null
       where child_last_name = 'Child36' $$,
    '23514', null, 'an online application keeps its email');
select is(
    (select enrollment_method from public.enrollment_applications where child_last_name = 'Child36'),
    'online', 'an emailed application is online');

-- A later settings change rewrites neither the assessment nor the application.
update public.enrollment_settings set age_cutoff_on = '2027-06-15';
select is(pg_temp.submit(59, '2021-06-16') ->> 'age_months', '59',
    'a retry returns the stored assessment even after the cutoff moves');
select is(
    (select concat_ws('/', age_cutoff_on, min_age_months, max_age_months, age_months, program_name)
     from public.enrollment_applications
     where child_last_name = 'Child59'),
    '2026-06-15/36/59/59/Pre-Kindergarten 2',
    'the record keeps the cutoff and limits it was assessed against');
update public.enrollment_settings set age_cutoff_on = '2026-06-15';

-- Closing blocks a retry too.
update public.enrollment_settings set window_closes_at = now() - interval '1 minute';
select throws_ok($$ select pg_temp.submit(36, '2023-06-15') $$,
    'P0001', 'enrollment_closed', 'after the window even a retry is refused');
select is(public.check_enrollment_eligibility('2023-06-15'), null,
    'a closed portal gives no assessment');
select is(public.open_enrollment(), null, 'a closed portal exposes no settings');

-- Access.
select ok(
    not has_function_privilege('anon', 'public.check_enrollment_eligibility(date)', 'execute')
    and not has_function_privilege('authenticated', 'public.open_enrollment()', 'execute')
    and not has_function_privilege('service_role', 'public.enrollment_age_assessment(uuid,date)', 'execute'),
    'clients cannot call the assessment functions');
select ok(
    not has_function_privilege('anon', 'public.submit_enrollment_application(text,jsonb,uuid)', 'execute')
    and not has_function_privilege('authenticated', 'public.submit_enrollment_application(text,jsonb,uuid)', 'execute'),
    'only the server can submit');
select ok(
    not has_table_privilege('anon', 'public.enrollment_applications', 'select')
    and not has_table_privilege('authenticated', 'public.enrollment_applications', 'update')
    and not has_table_privilege('authenticated', 'public.enrollment_settings', 'update'),
    'clients cannot read anonymously, change applications or open intake');

set local role authenticated;
select set_config('request.jwt.claim.sub', 'e1000000-0000-4000-8000-000000000001', true);
select is((select count(*) from public.enrollment_applications), 5::bigint, 'the daycare Admin reads its queue');
select set_config('request.jwt.claim.sub', 'e1000000-0000-4000-8000-000000000002', true);
select is((select count(*) from public.enrollment_applications), 0::bigint, 'another daycare Admin sees nothing');
select set_config('request.jwt.claim.sub', 'e1000000-0000-4000-8000-000000000003', true);
select is((select count(*) from public.enrollment_application_requirements), 0::bigint, 'a Teacher sees no requirements');
select set_config('request.jwt.claim.sub', 'e1000000-0000-4000-8000-000000000004', true);
select is((select count(*) from public.enrollment_applications), 0::bigint, 'SuperAdmin has no application access');
reset role;

select is(
    jsonb_array_length(public.list_enrollment_applications('e1000000-0000-4000-8000-000000000001') -> 'applications'),
    5, 'the Admin queue lists each application once');
select throws_ok(
    $$ select public.get_enrollment_application('e1000000-0000-4000-8000-000000000002',
        (select id from public.enrollment_applications limit 1)) $$,
    'P0001', 'not_found', 'another daycare Admin cannot open an application');

select * from finish();
rollback;
