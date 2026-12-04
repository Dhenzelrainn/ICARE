drop policy daycares_select_own on public.daycares;

revoke select on table public.daycares
    from authenticated;
grant select (id, timezone_name)
    on table public.daycares to authenticated;

create policy daycares_select_admin_teacher_scope
    on public.daycares
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.status = 'active'
              and p.role in ('Admin', 'Teacher')
              and p.daycare_id = daycares.id
        )
    );

create policy students_select_assigned_teacher
    on public.students
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.student_batch_placements as placement
            join public.teacher_batch_assignments as assignment
              on assignment.batch_id = placement.batch_id
             and assignment.daycare_id = placement.daycare_id
            join public.profiles as p
              on p.id = assignment.teacher_profile_id
             and p.daycare_id = assignment.daycare_id
            where placement.student_id = students.id
              and placement.daycare_id = students.daycare_id
              and assignment.teacher_profile_id = (select auth.uid())
              and assignment.starts_on <= coalesce(
                  placement.ends_on,
                  'infinity'::date
              )
              and assignment.ends_on >= placement.starts_on
              and p.status = 'active'
              and p.role = 'Teacher'
        )
    );

create policy sections_select_assigned_teacher
    on public.sections
    for select
    to authenticated
    using (
        exists (
            select 1
            from public.batches as b
            join public.teacher_batch_assignments as assignment
              on assignment.batch_id = b.id
             and assignment.daycare_id = b.daycare_id
            join public.profiles as p
              on p.id = assignment.teacher_profile_id
             and p.daycare_id = assignment.daycare_id
            where b.section_id = sections.id
              and b.daycare_id = sections.daycare_id
              and assignment.teacher_profile_id = (select auth.uid())
              and p.status = 'active'
              and p.role = 'Teacher'
        )
    );
