drop policy profiles_superadmin_read_admin_accounts on public.profiles;
drop function private.is_active_superadmin();

drop policy students_select_superadmin on public.students;
drop policy student_batch_placements_select_superadmin
    on public.student_batch_placements;
drop policy teacher_batch_assignments_select_superadmin
    on public.teacher_batch_assignments;
drop policy batch_schedule_slots_select_superadmin
    on public.batch_schedule_slots;
drop policy school_years_select_superadmin on public.school_years;
drop policy sections_select_superadmin on public.sections;
drop policy batches_select_superadmin on public.batches;
drop policy attendance_records_select_superadmin
    on public.attendance_records;

create function public.superadmin_admin_accounts(
    p_search text default null,
    p_page_size integer default 101,
    p_offset integer default 0
)
returns table (
    id uuid,
    username text,
    role text,
    status text,
    created_at timestamptz
)
language plpgsql
stable
security definer
set search_path = ''
as $function$
begin
    if length(coalesce(p_search, '')) > 100
       or p_page_size is null
       or p_page_size not between 1 and 101
       or p_offset is null
       or p_offset < 0 then
        raise exception using
            errcode = '22023',
            message = 'Invalid Admin Accounts query';
    end if;

    return query
    select
        account.id,
        account.username,
        account.role,
        account.status,
        account.created_at
    from public.profiles as account
    where account.role = 'Admin'
      and account.status in ('active', 'inactive')
      and (
          p_search is null
          or position(lower(p_search) in lower(account.username)) > 0
      )
      and exists (
          select 1
          from public.profiles as viewer
          where viewer.id = (select auth.uid())
            and viewer.role = 'SuperAdmin'
            and viewer.status = 'active'
      )
    order by account.created_at desc, account.id
    limit p_page_size
    offset p_offset;
end;
$function$;

revoke all on function public.superadmin_admin_accounts(text, integer, integer)
    from public, anon, authenticated, service_role;
grant execute on function public.superadmin_admin_accounts(text, integer, integer)
    to authenticated;
