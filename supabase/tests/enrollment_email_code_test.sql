begin;

select plan(15);

insert into public.daycares (id, name, timezone_name)
values ('c2000000-0000-4000-8000-000000000001', 'Codes', 'Asia/Manila');
insert into public.school_years (id, daycare_id, name, starts_on, ends_on)
values ('c3000000-0000-4000-8000-000000000001', 'c2000000-0000-4000-8000-000000000001',
        '2026-2027', '2026-06-15', '2027-03-19');
insert into public.enrollment_settings
    (school_year_id, daycare_id, age_cutoff_on, window_opens_at, window_closes_at)
values ('c3000000-0000-4000-8000-000000000001', 'c2000000-0000-4000-8000-000000000001',
        '2026-06-15', now() - interval '1 day', now() + interval '1 day');
insert into public.enrollment_programs (school_year_id, name, min_age_months, max_age_months)
values ('c3000000-0000-4000-8000-000000000001', 'Pre-K', 36, 59);

create temporary table made (n integer, id uuid) on commit drop;

select is(public.create_enrollment_email_challenge('a@example.test', 'hash-a'), null,
    'no code is created while intake is closed');

update public.enrollment_settings set enabled = true, confirmed_at = now();

insert into made select 1, public.create_enrollment_email_challenge('A@Example.test ', 'hash-a');
select isnt((select id from made where n = 1), null, 'an open portal creates a code');
select is((select email from public.enrollment_email_challenges), 'a@example.test',
    'the email is stored normalised');

select is(public.verify_enrollment_email_code((select id from made where n = 1), 'wrong'), false,
    'a wrong code fails');
select is(public.verify_enrollment_email_code((select id from made where n = 1), 'hash-a'), true,
    'the right code passes');
select is(public.verify_enrollment_email_code((select id from made where n = 1), 'hash-a'), false,
    'a code works once');

insert into made select 2, public.create_enrollment_email_challenge('b@example.test', 'hash-b');
select public.verify_enrollment_email_code((select id from made where n = 2), 'wrong')
from generate_series(1, 5);
select is(public.verify_enrollment_email_code((select id from made where n = 2), 'hash-b'), false,
    'five wrong tries burn the code');

insert into made select 3, public.create_enrollment_email_challenge('c@example.test', 'hash-c');
update public.enrollment_email_challenges set expires_at = now() - interval '1 second'
where id = (select id from made where n = 3);
select is(public.verify_enrollment_email_code((select id from made where n = 3), 'hash-c'), false,
    'an expired code fails');

select public.create_enrollment_email_challenge('d@example.test', 'hash-d') from generate_series(1, 3);
select throws_ok(
    $$ select public.create_enrollment_email_challenge('d@example.test', 'hash-d') $$,
    'P0001', 'too_many_codes', 'one address gets three codes in fifteen minutes');

insert into public.enrollment_email_challenges (email, code_hash, expires_at)
select 'bulk' || n || '@example.test', 'x', now() from generate_series(1, 100) as n;
select throws_ok(
    $$ select public.create_enrollment_email_challenge('e@example.test', 'hash-e') $$,
    'P0001', 'too_many_codes', 'a total hourly cap protects the mail quota');

update public.enrollment_email_challenges set created_at = now() - interval '2 days';
select public.create_enrollment_email_challenge('f@example.test', 'hash-f');
select is((select count(*) from public.enrollment_email_challenges), 1::bigint,
    'day-old challenges and their addresses are removed');

insert into made select 4, public.create_enrollment_email_challenge('g@example.test', 'hash-g');
update public.enrollment_settings set enabled = false;
select is(public.verify_enrollment_email_code((select id from made where n = 4), 'hash-g'), null,
    'a closed portal verifies nothing');

select ok(not has_table_privilege('anon', 'public.enrollment_email_challenges', 'select')
    and not has_table_privilege('authenticated', 'public.enrollment_email_challenges', 'select'),
    'clients cannot read challenges');
select ok(not has_function_privilege('anon', 'public.create_enrollment_email_challenge(text,text,boolean)', 'execute')
    and not has_function_privilege('authenticated', 'public.verify_enrollment_email_code(uuid,text,boolean)', 'execute'),
    'clients cannot call the code functions');
select ok(has_function_privilege('service_role', 'public.create_enrollment_email_challenge(text,text,boolean)', 'execute')
    and has_function_privilege('service_role', 'public.verify_enrollment_email_code(uuid,text,boolean)', 'execute'),
    'the server can');

select * from finish();
rollback;
