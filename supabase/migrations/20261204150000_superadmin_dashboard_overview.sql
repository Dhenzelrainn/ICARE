-- Dashboard overview: counts, a school year name, and event kinds with times.
-- No person's name or row leaves the database.
create or replace function superadmin_private.superadmin_dashboard_overview()
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $function$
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

    return jsonb_build_object(
        'helpReports', (
            select jsonb_build_object(
                'new', count(*) filter (where status = 'new'),
                'inReview', count(*) filter (where status = 'in_review')
            )
            from public.help_feedback_reports
        ),
        'activeUsers', (
            select count(distinct actor_id)
            from public.portal_activity
            where kind = 'session.login'
              and closed_at is null
              and last_seen_at > now() - interval '15 minutes'
        ),
        'schoolYear', (
            select jsonb_build_object(
                'name', y.name,
                'classes', (
                    select count(*)
                    from public.batches as b
                    join public.sections as s on s.id = b.section_id
                    where s.school_year_id = y.id
                      and s.archived_at is null
                      and b.archived_at is null
                )
            )
            from public.school_years as y
            join public.daycares as d on d.id = y.daycare_id
            where y.archived_at is null
              and timezone(d.timezone_name, now())::date between y.starts_on and y.ends_on
            order by y.starts_on desc, y.id
            limit 1
        ),
        'recentActivity', (
            select coalesce(jsonb_agg(
                jsonb_build_object('kind', e.kind, 'occurred_at', e.occurred_at)
                order by e.occurred_at desc, e.kind
            ), '[]'::jsonb)
            from (
                select events.kind, events.occurred_at
                from (
                    (select 'enrollment' as kind, created_at as occurred_at
                     from public.students order by created_at desc limit 5)
                    union all
                    (select 'attendance', max(recorded_at)
                     from public.attendance_records
                     group by daycare_id, attendance_date
                     order by max(recorded_at) desc limit 5)
                    union all
                    (select 'teacher', created_at
                     from public.profiles
                     where role = 'Teacher' order by created_at desc limit 5)
                    union all
                    (select 'class', created_at
                     from public.batches order by created_at desc limit 5)
                ) as events
                order by events.occurred_at desc, events.kind
                limit 5
            ) as e
        )
    );
end;
$function$;

revoke all on function superadmin_private.superadmin_dashboard_overview()
    from public, anon, authenticated, service_role;
grant execute on function superadmin_private.superadmin_dashboard_overview()
    to authenticated;

-- A non-SuperAdmin gets null from both parts, so the concatenation stays null.
create or replace function public.superadmin_dashboard_totals()
returns jsonb
language sql
stable
security invoker
set search_path = ''
as $function$
    select superadmin_private.superadmin_dashboard_totals()
        || superadmin_private.superadmin_dashboard_overview();
$function$;
