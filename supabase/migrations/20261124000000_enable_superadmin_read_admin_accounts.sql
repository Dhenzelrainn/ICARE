create function private.is_active_superadmin()
returns boolean
language sql
stable
security definer
set search_path = ''
as $function$
    select exists (
        select 1
        from public.profiles
        where id = (select auth.uid())
          and role = 'SuperAdmin'
          and status = 'active'
    );
$function$;

revoke all on function private.is_active_superadmin()
    from public, anon, authenticated, service_role;

grant usage on schema private to authenticated;
grant execute on function private.is_active_superadmin()
    to authenticated;
grant select (created_at) on table public.profiles
    to authenticated;

create policy profiles_superadmin_read_admin_accounts
    on public.profiles
    for select
    to authenticated
    using (
        role = 'Admin'
        and status in ('active', 'inactive')
        and (select private.is_active_superadmin())
    );
