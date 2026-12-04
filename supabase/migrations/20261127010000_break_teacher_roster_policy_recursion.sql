create function private.teacher_can_read_student_roster(
    p_student_id uuid,
    p_daycare_id uuid
)
returns boolean
language sql
stable
security definer
set search_path = ''
as $function$
    select exists (
        select 1
        from public.student_batch_placements as placement
        join public.teacher_batch_assignments as assignment
          on assignment.batch_id = placement.batch_id
         and assignment.daycare_id = placement.daycare_id
        join public.profiles as p
          on p.id = assignment.teacher_profile_id
         and p.daycare_id = assignment.daycare_id
        where placement.student_id = p_student_id
          and placement.daycare_id = p_daycare_id
          and assignment.teacher_profile_id = (select auth.uid())
          and assignment.starts_on <= coalesce(
              placement.ends_on,
              'infinity'::date
          )
          and assignment.ends_on >= placement.starts_on
          and p.status = 'active'
          and p.role = 'Teacher'
    );
$function$;

revoke all on function private.teacher_can_read_student_roster(uuid, uuid)
    from public, anon, authenticated, service_role;
grant execute on function private.teacher_can_read_student_roster(uuid, uuid)
    to authenticated;

drop policy students_select_assigned_teacher on public.students;

create policy students_select_assigned_teacher
    on public.students
    for select
    to authenticated
    using (
        private.teacher_can_read_student_roster(students.id, students.daycare_id)
    );
