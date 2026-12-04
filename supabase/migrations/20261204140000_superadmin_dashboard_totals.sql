-- Aggregate dashboard totals for an active SuperAdmin: counts, months, and
-- class names only. No student name or row leaves the database.
create or replace function superadmin_private.superadmin_dashboard_totals()
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $function$
declare
    v_month date;
begin
    if not exists (
        select 1
        from public.profiles as viewer
        where viewer.id = (select auth.uid())
          and viewer.role = 'SuperAdmin'
          and viewer.status = 'active'
    ) then
        return null;
    end if;

    -- The product has one daycare; its local month ends the history.
    v_month := date_trunc('month', coalesce(
        (select timezone(d.timezone_name, now())
         from public.daycares as d
         order by d.created_at, d.id
         limit 1),
        timezone('UTC', now())
    ))::date;

    return (
        with current_placements as (
            select p.student_id, p.batch_id
            from public.student_batch_placements as p
            join public.daycares as d on d.id = p.daycare_id
            where p.starts_on <= timezone(d.timezone_name, now())::date
              and (p.ends_on is null
                   or p.ends_on >= timezone(d.timezone_name, now())::date)
        ),
        months as (
            select (v_month - make_interval(months => n))::date as starts_on,
                   (v_month - make_interval(months => n - 1))::date as ends_before,
                   n
            from generate_series(0, 5) as n
        )
        select jsonb_build_object(
            'metrics', jsonb_build_object(
                'admins', (select count(*) from public.profiles
                           where role = 'Admin' and status in ('active', 'inactive')),
                'teachers', (select count(*) from public.profiles
                             where role = 'Teacher' and status in ('active', 'inactive')),
                'students', (select count(distinct student_id) from current_placements),
                -- No activity table exists yet.
                'activities', 0
            ),
            'enrollmentHistory', (
                select jsonb_agg(jsonb_build_object(
                    'month', to_char(m.starts_on, 'FMMon YYYY'),
                    'count', (
                        select count(distinct p.student_id)
                        from public.student_batch_placements as p
                        where p.starts_on < m.ends_before
                          and (p.ends_on is null or p.ends_on >= m.starts_on)
                    )
                ) order by m.n desc)
                from months as m
            ),
            'attendance', (
                select jsonb_build_object(
                    'present', count(*) filter (where a.status = 'Present'),
                    'absent', count(*) filter (where a.status = 'Absent')
                )
                from public.attendance_records as a
                join public.daycares as d on d.id = a.daycare_id
                where a.attendance_date = timezone(d.timezone_name, now())::date
            ),
            'classCounts', (
                select coalesce(jsonb_agg(jsonb_build_object(
                    'class', s.name || ' / ' || b.name,
                    'count', (select count(distinct c.student_id)
                              from current_placements as c
                              where c.batch_id = b.id)
                ) order by s.name, b.name, b.id), '[]'::jsonb)
                from public.batches as b
                join public.sections as s on s.id = b.section_id
                join public.school_years as y on y.id = s.school_year_id
                where b.archived_at is null
                  and s.archived_at is null
                  and y.archived_at is null
            )
        )
    );
end;
$function$;

revoke all on function superadmin_private.superadmin_dashboard_totals()
    from public, anon, authenticated, service_role;
grant execute on function superadmin_private.superadmin_dashboard_totals()
    to authenticated;

create or replace function public.superadmin_dashboard_totals()
returns jsonb
language sql
stable
security invoker
set search_path = ''
as $function$
    select superadmin_private.superadmin_dashboard_totals();
$function$;

revoke all on function public.superadmin_dashboard_totals()
    from public, anon, authenticated, service_role;
grant execute on function public.superadmin_dashboard_totals()
    to authenticated;
