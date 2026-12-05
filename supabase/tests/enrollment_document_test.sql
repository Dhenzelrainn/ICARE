begin;

select plan(32);

insert into auth.users (id, email)
select ('f1000000-0000-4000-8000-00000000000' || n)::uuid, 'doc-' || n || '@example.test'
from generate_series(1, 4) as n;
insert into public.daycares (id, name, timezone_name)
values ('f2000000-0000-4000-8000-000000000001', 'Documents One', 'Asia/Manila'),
       ('f2000000-0000-4000-8000-000000000002', 'Documents Two', 'Asia/Manila');
insert into public.profiles (id, username, role, status, daycare_id)
values
    ('f1000000-0000-4000-8000-000000000001', 'doc.admin', 'Admin', 'active', 'f2000000-0000-4000-8000-000000000001'),
    ('f1000000-0000-4000-8000-000000000002', 'doc.other', 'Admin', 'active', 'f2000000-0000-4000-8000-000000000002'),
    ('f1000000-0000-4000-8000-000000000003', 'doc.teacher', 'Teacher', 'active', 'f2000000-0000-4000-8000-000000000001'),
    ('f1000000-0000-4000-8000-000000000004', 'doc.super', 'SuperAdmin', 'active', null);
-- Two open years keep intake closed, so close local ones for this rolled-back run.
update public.enrollment_settings set enabled = false;
insert into public.school_years (id, daycare_id, name, starts_on, ends_on)
values ('f3000000-0000-4000-8000-000000000001', 'f2000000-0000-4000-8000-000000000001',
        '2026-2027', '2026-06-15', '2027-03-19');
insert into public.enrollment_settings
    (school_year_id, daycare_id, age_cutoff_on, window_opens_at, window_closes_at, enabled, confirmed_at)
values ('f3000000-0000-4000-8000-000000000001', 'f2000000-0000-4000-8000-000000000001',
        '2026-06-15', now() - interval '1 day', now() + interval '1 day', true, now());
insert into public.enrollment_programs (school_year_id, name, min_age_months, max_age_months)
values ('f3000000-0000-4000-8000-000000000001', 'Pre-K', 36, 59);
insert into public.enrollment_requirements (school_year_id, code, label, kind, is_required)
values ('f3000000-0000-4000-8000-000000000001', 'birth_certificate', 'Birth Certificate', 'document', true),
       ('f3000000-0000-4000-8000-000000000001', 'guardian_interview', 'Guardian Interview', 'verification', true);
insert into public.privacy_notice_versions (version, body, published_by)
values (9002, 'Test notice', 'f1000000-0000-4000-8000-000000000004');
update public.privacy_notice set current_version = 9002;

select is(public.open_enrollment() -> 'documents',
    '[{"code":"birth_certificate","label":"Birth Certificate"}]'::jsonb,
    'the portal lists required documents only');

select public.submit_enrollment_application('guardian@example.test', jsonb_build_object(
    'first_name', 'Synthetic', 'last_name', 'Child', 'birth_date', '2023-01-15', 'sex', 'Female',
    'address_line', '1 Test Street', 'barangay', 'Test',
    'guardian_first_name', 'Synthetic', 'guardian_last_name', 'Guardian',
    'guardian_relationship', 'Parent', 'guardian_mobile', '09170000000',
    'emergency_name', 'Synthetic Contact', 'emergency_relationship', 'Aunt',
    'emergency_mobile', '09170000001', 'privacy_version', 9002, 'privacy_consent', true));

-- Only this test's daycare: the local database may hold real applications.
create temp table app as select id, reference from public.enrollment_applications
where daycare_id = 'f2000000-0000-4000-8000-000000000001';

create function pg_temp.upload(p_path text, p_actor uuid default null)
returns text language sql as $$
    select public.add_enrollment_document((select id from app), 'birth_certificate',
        p_path, 'image/png', 10, p_actor) -> 0 ->> 'state'
$$;
create function pg_temp.review(p_decision text, p_reason text default '', p_actor uuid default 'f1000000-0000-4000-8000-000000000001')
returns text language sql as $$
    select public.review_enrollment_document(p_actor, (select id from app),
        'birth_certificate', p_decision, p_reason) -> 0 ->> 'state'
$$;

select is((select public.find_enrollment_follow_up(reference, 'GUARDIAN@example.test') ->> 'child_name' from app),
    'Synthetic Child', 'the guardian email finds the application');
select is((select public.find_enrollment_follow_up(reference, 'other@example.test') from app),
    null, 'another email finds nothing');
select isnt((select public.find_enrollment_follow_up(reference, null,
    'f1000000-0000-4000-8000-000000000003', '2023-01-15') from app), null,
    'a Teacher finds it with the birth date');
select is((select public.find_enrollment_follow_up(reference, null,
    'f1000000-0000-4000-8000-000000000003', '2023-01-16') from app), null,
    'a wrong birth date finds nothing');
select is((select public.find_enrollment_follow_up(reference, null,
    'f1000000-0000-4000-8000-000000000001', '2023-01-15') from app), null,
    'only a Teacher uses the birth date');

select throws_ok($$ select pg_temp.review('accept') $$, 'P0001', 'stale_application',
    'nothing to accept before a file arrives');
select is(pg_temp.upload('a/1'), 'uploaded', 'a guardian upload awaits review');
select is(pg_temp.upload('a/2', 'f1000000-0000-4000-8000-000000000003'), 'uploaded', 'a Teacher uploads');
select throws_ok($$ select pg_temp.upload('a/3') $$, 'P0001', 'too_many_files', 'two files at most');
select throws_ok($$ select pg_temp.review('accept', '', 'f1000000-0000-4000-8000-000000000002') $$,
    'P0001', 'not_found', 'another daycare Admin cannot review');
select throws_ok($$ select pg_temp.review('return') $$, 'P0001', 'reason_required', 'a return needs a reason');
select is(pg_temp.review('return', 'Blurred'), 'returned', 'a returned document is needed again');
select is(
    (public.list_enrollment_applications('f1000000-0000-4000-8000-000000000001')
        -> 'applications' -> 0 ->> 'missing_documents'), '1', 'a returned document counts as missing');
select is(pg_temp.upload('a/4'), 'uploaded', 'it can be sent again');
select is(pg_temp.review('accept'), 'accepted', 'the Admin accepts it');
select throws_ok($$ select pg_temp.upload('a/5') $$, 'P0001', 'document_not_needed',
    'an accepted document takes no more files');
select is((select count(*) from public.enrollment_documents
    where returned_at is not null and application_id = (select id from app)),
    2::bigint, 'returned files are kept');

-- A twin under the same guardian email. Added last so the upload checks see one application.
select public.submit_enrollment_application('guardian@example.test', jsonb_build_object(
    'first_name', 'Twin', 'middle_name', 'Santos', 'last_name', 'Child',
    'birth_date', '2023-01-15', 'sex', 'Female',
    'address_line', '1 Test Street', 'barangay', 'Test',
    'guardian_first_name', 'Synthetic', 'guardian_last_name', 'Guardian',
    'guardian_relationship', 'Parent', 'guardian_mobile', '09170000000',
    'emergency_name', 'Synthetic Contact', 'emergency_relationship', 'Aunt',
    'emergency_mobile', '09170000001', 'privacy_version', 9002, 'privacy_consent', true));

create function pg_temp.listed(p_email text, p_actor uuid default null,
    p_name text default null, p_birth date default null)
returns integer language sql as $$
    select jsonb_array_length(
        public.list_enrollment_follow_ups(p_email, p_actor, p_name, p_birth) -> 'applications')
$$;
create function pg_temp.by_name(p_name text, p_birth date default '2023-01-15',
    p_actor uuid default 'f1000000-0000-4000-8000-000000000003')
returns integer language sql as $$ select pg_temp.listed(null, p_actor, p_name, p_birth) $$;

select is(pg_temp.listed('GUARDIAN@example.test'), 2, 'the guardian sees both children');
select is(pg_temp.listed('other@example.test'), 0, 'another email lists nothing');
select is(pg_temp.by_name('child'), 2, 'twins both match the surname and birth date');
select is(pg_temp.by_name('twin child'), 1, 'every word matches, the middle name may be skipped');
select is(pg_temp.by_name('child', '2023-01-16'), 0, 'a wrong birth date lists nothing');
select is(pg_temp.by_name('%%'), 0, 'wildcards are plain text');
select is(pg_temp.by_name('c'), 0, 'one letter lists nothing');
select is(pg_temp.by_name('c d'), 0, 'single letters alone list nothing');
select is(pg_temp.by_name('child', '2023-01-15', 'f1000000-0000-4000-8000-000000000001'), 0,
    'only a Teacher searches by name');
select is(pg_temp.by_name('child', '2023-01-15', 'f1000000-0000-4000-8000-000000000002'), 0,
    'another daycare lists nothing');
select ok(
    not has_function_privilege('anon', 'public.list_enrollment_follow_ups(text,uuid,text,date)', 'execute')
    and not has_function_privilege('authenticated', 'public.list_enrollment_follow_ups(text,uuid,text,date)', 'execute'),
    'clients cannot list follow-ups');
update public.enrollment_applications set status = 'Rejected'
where child_first_name = 'Twin' and daycare_id = 'f2000000-0000-4000-8000-000000000001';
select is(pg_temp.listed('guardian@example.test'), 1, 'a decided application leaves the list');

update public.enrollment_settings set window_closes_at = now() - interval '1 minute'
where school_year_id = 'f3000000-0000-4000-8000-000000000001';
select ok(
    public.create_enrollment_email_challenge('guardian@example.test', 'h') is null
    and public.create_enrollment_email_challenge('guardian@example.test', 'h', true) is not null,
    'after closing, only a follow-up code is created');
select ok(
    not has_function_privilege('anon', 'public.add_enrollment_document(uuid,text,text,text,integer,uuid)', 'execute')
    and not has_function_privilege('authenticated', 'public.find_enrollment_follow_up(text,text,uuid,date)', 'execute')
    and not has_table_privilege('authenticated', 'public.enrollment_documents', 'select'),
    'clients cannot reach documents');

select * from finish();
rollback;
