create schema if not exists superadmin_private;
revoke all on schema superadmin_private
    from public, anon, authenticated, service_role;
grant usage on schema superadmin_private to authenticated;

drop function if exists public.superadmin_teacher_records(
    text, text, integer, bigint
);
drop function if exists superadmin_private.superadmin_teacher_records(
    text, text, integer, bigint
);

create or replace function superadmin_private.superadmin_teacher_records(
    p_view text default 'active',
    p_search text default null,
    p_page_size numeric default 101,
    p_offset numeric default 0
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
    if not exists (
        select 1
        from public.profiles as viewer
        where viewer.id = (select auth.uid())
          and viewer.role = 'SuperAdmin'
          and viewer.status = 'active'
    ) then
        return;
    end if;

    if p_view is null
       or p_view not in ('active', 'archived')
       or (p_search is not null and char_length(p_search) > 100)
       or p_page_size is null
       or p_page_size not between 1 and 101
       or p_page_size <> trunc(p_page_size)
       or p_offset is null
       or p_offset not between 0 and 9007199254740991
       or p_offset <> trunc(p_offset) then
        raise exception using
            errcode = '22023',
            message = 'Invalid Teacher Records query';
    end if;

    return query
    select
        teacher.id,
        teacher.username,
        teacher.role,
        teacher.status,
        teacher.created_at
    from public.profiles as teacher
    where teacher.role = 'Teacher'
      and (
          (p_view = 'active' and teacher.status in ('active', 'inactive'))
          or (p_view = 'archived' and teacher.status = 'archived')
      )
      and (
          p_search is null
          or position(lower(p_search) in lower(teacher.username)) > 0
          or position(lower(p_search) in teacher.id::text) > 0
      )
    order by teacher.created_at desc, teacher.id
    limit p_page_size::bigint
    offset p_offset::bigint;
end;
$function$;

revoke all on function superadmin_private.superadmin_teacher_records(
    text, text, numeric, numeric
) from public, anon, authenticated, service_role;
grant execute on function superadmin_private.superadmin_teacher_records(
    text, text, numeric, numeric
) to authenticated;

create or replace function superadmin_private.superadmin_teacher_record(
    p_teacher_id uuid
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
    if not exists (
        select 1
        from public.profiles as viewer
        where viewer.id = (select auth.uid())
          and viewer.role = 'SuperAdmin'
          and viewer.status = 'active'
    ) then
        return;
    end if;

    return query
    select
        teacher.id,
        teacher.username,
        teacher.role,
        teacher.status,
        teacher.created_at
    from public.profiles as teacher
    where teacher.id = p_teacher_id
      and teacher.role = 'Teacher';
end;
$function$;

revoke all on function superadmin_private.superadmin_teacher_record(uuid)
    from public, anon, authenticated, service_role;
grant execute on function superadmin_private.superadmin_teacher_record(uuid)
    to authenticated;

create or replace function public.superadmin_teacher_records(
    p_view text default 'active',
    p_search text default null,
    p_page_size numeric default 101,
    p_offset numeric default 0
)
returns table (
    id uuid,
    username text,
    role text,
    status text,
    created_at timestamptz
)
language sql
stable
security invoker
set search_path = ''
as $function$
    select *
    from superadmin_private.superadmin_teacher_records(
        p_view,
        p_search,
        p_page_size,
        p_offset
    );
$function$;

revoke all on function public.superadmin_teacher_records(
    text, text, numeric, numeric
) from public, anon, authenticated, service_role;
grant execute on function public.superadmin_teacher_records(
    text, text, numeric, numeric
) to authenticated;

create or replace function public.superadmin_teacher_record(
    p_teacher_id uuid
)
returns table (
    id uuid,
    username text,
    role text,
    status text,
    created_at timestamptz
)
language sql
stable
security invoker
set search_path = ''
as $function$
    select *
    from superadmin_private.superadmin_teacher_record(p_teacher_id);
$function$;

revoke all on function public.superadmin_teacher_record(uuid)
    from public, anon, authenticated, service_role;
grant execute on function public.superadmin_teacher_record(uuid)
    to authenticated;

drop function if exists private.superadmin_teacher_records(
    text, text, integer, bigint
);
drop function if exists private.superadmin_teacher_record(uuid);
revoke usage on schema private from authenticated;
