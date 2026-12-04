begin;

select plan(24);

insert into auth.users (id, email)
select ('db000000-0000-4000-8000-0000000000' || lpad(n::text, 2, '0'))::uuid,
       'dashboard-' || n || '@example.test'
from generate_series(1, 8) as n;

-- Zones 26 hours apart: a UTC "today" is wrong for at least one of them.
insert into public.daycares (id, name, timezone_name)
values
    ('dc000000-0000-4000-8000-000000000001', 'Totals Ahead', 'Pacific/Kiritimati'),
    ('dc000000-0000-4000-8000-000000000002', 'Totals Behind', 'Etc/GMT+12');

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('db000000-0000-4000-8000-000000000001', 'totals.superadmin', 'SuperAdmin', 'active', null),
    ('db000000-0000-4000-8000-000000000002', 'totals.superadmin.inactive', 'SuperAdmin', 'inactive', null);

select set_config('request.jwt.claim.sub', 'db000000-0000-4000-8000-000000000001', true);
create temporary table before_totals as
    select public.superadmin_dashboard_totals() as v;

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('db000000-0000-4000-8000-000000000003', 'totals.admin', 'Admin', 'active', 'dc000000-0000-4000-8000-000000000001'),
    ('db000000-0000-4000-8000-000000000004', 'totals.admin.archived', 'Admin', 'archived', 'dc000000-0000-4000-8000-000000000001'),
    ('db000000-0000-4000-8000-000000000005', 'totals.teacher', 'Teacher', 'active', 'dc000000-0000-4000-8000-000000000001'),
    ('db000000-0000-4000-8000-000000000006', 'totals.teacher.inactive', 'Teacher', 'inactive', 'dc000000-0000-4000-8000-000000000001'),
    ('db000000-0000-4000-8000-000000000007', 'totals.teacher.archived', 'Teacher', 'archived', 'dc000000-0000-4000-8000-000000000001'),
    ('db000000-0000-4000-8000-000000000008', 'totals.student', 'Student', 'active', 'dc000000-0000-4000-8000-000000000001');

insert into public.school_years (id, daycare_id, name, starts_on, ends_on)
select ('5a000000-0000-4000-8000-00000000000' || n)::uuid,
       ('dc000000-0000-4000-8000-00000000000' || n)::uuid,
       'Totals Year', current_date - 400, current_date + 400
from generate_series(1, 2) as n;

insert into public.sections (id, daycare_id, school_year_id, name)
select ('5e000000-0000-4000-8000-00000000000' || n)::uuid,
       ('dc000000-0000-4000-8000-00000000000' || n)::uuid,
       ('5a000000-0000-4000-8000-00000000000' || n)::uuid,
       'Totals Section ' || n
from generate_series(1, 2) as n;

insert into public.batches (id, daycare_id, section_id, name, archived_at)
values
    ('ba000000-0000-4000-8000-000000000001', 'dc000000-0000-4000-8000-000000000001', '5e000000-0000-4000-8000-000000000001', 'One', null),
    ('ba000000-0000-4000-8000-000000000002', 'dc000000-0000-4000-8000-000000000001', '5e000000-0000-4000-8000-000000000001', 'Two', null),
    ('ba000000-0000-4000-8000-000000000003', 'dc000000-0000-4000-8000-000000000001', '5e000000-0000-4000-8000-000000000001', 'Empty', null),
    ('ba000000-0000-4000-8000-000000000004', 'dc000000-0000-4000-8000-000000000001', '5e000000-0000-4000-8000-000000000001', 'Archived', now()),
    ('ba000000-0000-4000-8000-000000000005', 'dc000000-0000-4000-8000-000000000002', '5e000000-0000-4000-8000-000000000002', 'Behind', null);

insert into public.students (id, daycare_id, first_name, last_name)
values
    ('57000000-0000-4000-8000-000000000001', 'dc000000-0000-4000-8000-000000000001', 'Two', 'Batches'),
    ('57000000-0000-4000-8000-000000000002', 'dc000000-0000-4000-8000-000000000002', 'Behind', 'Zone'),
    ('57000000-0000-4000-8000-000000000003', 'dc000000-0000-4000-8000-000000000001', 'Past', 'Only');

insert into public.student_batch_placements (id, daycare_id, student_id, batch_id, starts_on, ends_on)
values
    ('b1000000-0000-4000-8000-000000000001', 'dc000000-0000-4000-8000-000000000001', '57000000-0000-4000-8000-000000000001', 'ba000000-0000-4000-8000-000000000001',
        timezone('Pacific/Kiritimati', now())::date, timezone('Pacific/Kiritimati', now())::date),
    ('b1000000-0000-4000-8000-000000000002', 'dc000000-0000-4000-8000-000000000001', '57000000-0000-4000-8000-000000000001', 'ba000000-0000-4000-8000-000000000002',
        timezone('Pacific/Kiritimati', now())::date, timezone('Pacific/Kiritimati', now())::date),
    ('b1000000-0000-4000-8000-000000000003', 'dc000000-0000-4000-8000-000000000002', '57000000-0000-4000-8000-000000000002', 'ba000000-0000-4000-8000-000000000005',
        timezone('Etc/GMT+12', now())::date, timezone('Etc/GMT+12', now())::date);

insert into public.students (id, daycare_id, first_name, last_name)
values ('57000000-0000-4000-8000-000000000004', 'dc000000-0000-4000-8000-000000000001', 'Ended', 'Yesterday');
insert into public.student_batch_placements (daycare_id, student_id, batch_id, starts_on, ends_on)
select 'dc000000-0000-4000-8000-000000000001', '57000000-0000-4000-8000-000000000004', 'ba000000-0000-4000-8000-000000000001',
       timezone('Pacific/Kiritimati', now())::date - 1, timezone('Pacific/Kiritimati', now())::date - 1;

insert into public.help_feedback_reports (reporter_id, category, title, description, status)
select 'db000000-0000-4000-8000-000000000005', 'bug', 'Report', 'Details', status
from (values ('new'), ('new'), ('in_review')) as t(status);

insert into public.portal_activity (kind, actor_id, actor_name, actor_role, last_seen_at, closed_at)
values
    ('session.login', 'db000000-0000-4000-8000-000000000005', 'totals.teacher', 'Teacher', now(), null),
    ('session.login', 'db000000-0000-4000-8000-000000000005', 'totals.teacher', 'Teacher', now(), null),
    ('session.login', 'db000000-0000-4000-8000-000000000003', 'totals.admin', 'Admin', now() - interval '1 hour', null),
    ('session.login', 'db000000-0000-4000-8000-000000000006', 'totals.teacher.inactive', 'Teacher', now(), now());

insert into public.students (id, daycare_id, first_name, last_name, created_at)
values ('57000000-0000-4000-8000-000000000005', 'dc000000-0000-4000-8000-000000000001', 'Newest', 'Student', now() + interval '1 day');

-- Entirely inside the month two months before the newest history bucket.
insert into public.student_batch_placements (daycare_id, student_id, batch_id, starts_on, ends_on)
select 'dc000000-0000-4000-8000-000000000001', '57000000-0000-4000-8000-000000000003', 'ba000000-0000-4000-8000-000000000001', bucket.day, bucket.day
from (
    select (to_date(v -> 'enrollmentHistory' -> 5 ->> 'month', 'Mon YYYY') - interval '2 months' + interval '9 days')::date as day
    from before_totals
) as bucket;

insert into public.teacher_batch_assignments (daycare_id, teacher_profile_id, batch_id, starts_on, ends_on)
select 'dc000000-0000-4000-8000-000000000001', 'db000000-0000-4000-8000-000000000005', batch_id,
       timezone('Pacific/Kiritimati', now())::date - 1, timezone('Pacific/Kiritimati', now())::date + 1
from (values ('ba000000-0000-4000-8000-000000000001'::uuid), ('ba000000-0000-4000-8000-000000000002'::uuid)) as t(batch_id);

select set_config('request.jwt.claim.sub', 'db000000-0000-4000-8000-000000000005', true);
insert into public.attendance_records (daycare_id, placement_id, attendance_date, status, recorded_by)
values
    ('dc000000-0000-4000-8000-000000000001', 'b1000000-0000-4000-8000-000000000001', timezone('Pacific/Kiritimati', now())::date, 'Present', 'db000000-0000-4000-8000-000000000005'),
    ('dc000000-0000-4000-8000-000000000001', 'b1000000-0000-4000-8000-000000000002', timezone('Pacific/Kiritimati', now())::date, 'Absent', 'db000000-0000-4000-8000-000000000005');

select set_config('request.jwt.claim.sub', 'db000000-0000-4000-8000-000000000001', true);
create temporary table after_totals as
    select public.superadmin_dashboard_totals() as v;

create function pg_temp.delta(p_path text[]) returns integer language sql as $$
    select (a.v #>> p_path)::integer - (b.v #>> p_path)::integer
    from after_totals as a, before_totals as b
$$;

select is(
    (select array_agg(key order by key) from after_totals, jsonb_object_keys(v) as key),
    array['activeUsers', 'attendance', 'classCounts', 'enrollmentHistory', 'helpReports', 'metrics', 'recentActivity', 'schoolYear'],
    'returns exactly the expected sections'
);
select is(pg_temp.delta('{metrics,admins}'), 1, 'archived Admins are not counted');
select is(pg_temp.delta('{metrics,teachers}'), 2, 'active and inactive Teachers are counted');
select is(pg_temp.delta('{metrics,students}'), 2, 'each student placed on the daycare''s today counts once');
-- The students and class counts around this already exclude it from today.
select ok(
    exists (
        select 1
        from after_totals as a
        cross join before_totals as b
        cross join generate_series(0, 5) as i
        where a.v #>> array['enrollmentHistory', i::text, 'month']
              = to_char(timezone('Pacific/Kiritimati', now())::date - 1, 'FMMon YYYY')
          and (a.v #>> array['enrollmentHistory', i::text, 'count'])::integer
              > (b.v #>> array['enrollmentHistory', i::text, 'count'])::integer
    ),
    'a placement that ended yesterday still counts in its month'
);
select is((select v #>> '{metrics,activities}' from after_totals), '0', 'activities is zero');
select is((select jsonb_array_length(v -> 'enrollmentHistory') from after_totals), 6, 'six months of history');
select is(pg_temp.delta('{enrollmentHistory,3,count}'), 1, 'a past placement counts in its month');
select is(pg_temp.delta('{attendance,present}'), 1, 'today''s Present rows are counted');
select is(pg_temp.delta('{attendance,absent}'), 1, 'today''s Absent rows are counted');
select is(
    (select jsonb_agg(item order by item ->> 'class')
     from after_totals, jsonb_array_elements(v -> 'classCounts') as item
     where item ->> 'class' like 'Totals Section %'),
    '[{"class":"Totals Section 1 / Empty","count":0},{"class":"Totals Section 1 / One","count":1},{"class":"Totals Section 1 / Two","count":1},{"class":"Totals Section 2 / Behind","count":1}]'::jsonb,
    'non-archived classes are listed, including empty ones'
);

select is(pg_temp.delta('{helpReports,new}'), 2, 'new help reports are counted');
select is(pg_temp.delta('{helpReports,inReview}'), 1, 'reports in review are counted');
select is(pg_temp.delta('{activeUsers}'), 1, 'only open sessions seen recently count, once per user');
select is(
    (select v -> 'schoolYear' from after_totals),
    '{"name":"Totals Year","classes":3}'::jsonb,
    'the current school year and its non-archived classes'
);
select is((select v #>> '{recentActivity,0,kind}' from after_totals), 'enrollment', 'newest event first');
select ok(
    (select jsonb_array_length(v -> 'recentActivity') = 5
        and not exists (
            select 1 from jsonb_array_elements(v -> 'recentActivity') as item
            where (select array_agg(key order by key) from jsonb_object_keys(item) as key)
                  <> array['kind', 'occurred_at']
        )
     from after_totals),
    'five events with kind and time only'
);

select set_config('request.jwt.claim.sub', 'db000000-0000-4000-8000-000000000002', true);
select is(public.superadmin_dashboard_totals(), null, 'inactive SuperAdmin gets nothing');
select set_config('request.jwt.claim.sub', 'db000000-0000-4000-8000-000000000003', true);
select is(public.superadmin_dashboard_totals(), null, 'Admin gets nothing');
select set_config('request.jwt.claim.sub', 'db000000-0000-4000-8000-000000000005', true);
select is(public.superadmin_dashboard_totals(), null, 'Teacher gets nothing');
select set_config('request.jwt.claim.sub', 'db000000-0000-4000-8000-000000000008', true);
select is(public.superadmin_dashboard_totals(), null, 'Student gets nothing');

select ok(not has_function_privilege('anon', 'public.superadmin_dashboard_totals()', 'execute'), 'anon cannot execute');
select ok(not has_function_privilege('service_role', 'public.superadmin_dashboard_totals()', 'execute'), 'service_role cannot execute');
select ok(has_function_privilege('authenticated', 'public.superadmin_dashboard_totals()', 'execute'), 'authenticated can execute');

select * from finish();
rollback;
