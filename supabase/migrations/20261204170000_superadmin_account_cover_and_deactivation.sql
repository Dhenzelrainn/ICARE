-- Split the name, add a cover photo, and let a Super Admin deactivate their own
-- account while another active Super Admin remains.

alter table public.superadmin_profiles
    add column first_name text not null default '',
    add column middle_name text not null default '',
    add column last_name text not null default '',
    add column cover_path text,
    add constraint superadmin_profiles_first_name_check check (char_length(first_name) <= 60),
    add constraint superadmin_profiles_middle_name_check check (char_length(middle_name) <= 60),
    add constraint superadmin_profiles_last_name_check check (char_length(last_name) <= 60),
    add constraint superadmin_profiles_cover_path_check check (char_length(cover_path) <= 200);

update public.superadmin_profiles
set first_name = left(full_name, 60)
where full_name <> '';

alter table public.superadmin_profiles drop column full_name;

drop function public.save_superadmin_account(uuid, bigint, text, text, text, text, text);

create or replace function public.get_superadmin_account(p_actor_id uuid)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $function$
declare
    account public.superadmin_profiles;
begin
    perform public.assert_active_superadmin(p_actor_id);

    select * into account
    from public.superadmin_profiles
    where profile_id = p_actor_id;

    return jsonb_build_object(
        'first_name', coalesce(account.first_name, ''),
        'middle_name', coalesce(account.middle_name, ''),
        'last_name', coalesce(account.last_name, ''),
        'contact_number', coalesce(account.contact_number, ''),
        'contact_email', coalesce(account.contact_email, ''),
        'photo_path', account.photo_path,
        'cover_path', account.cover_path,
        'version', coalesce(account.version, 0)
    );
end;
$function$;

create function public.save_superadmin_account(
    p_actor_id uuid,
    p_expected_version bigint,
    p_first_name text,
    p_middle_name text,
    p_last_name text,
    p_contact_number text,
    p_contact_email text,
    p_photo_action text,
    p_photo_path text,
    p_cover_action text,
    p_cover_path text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    account public.superadmin_profiles;
    claimed integer;
begin
    perform public.assert_active_superadmin(p_actor_id);

    if p_photo_action is null
       or p_photo_action not in ('keep', 'replace', 'remove')
       or (p_photo_action = 'replace') <> (p_photo_path is not null)
       or p_cover_action is null
       or p_cover_action not in ('keep', 'replace', 'remove')
       or (p_cover_action = 'replace') <> (p_cover_path is not null)
       or p_photo_path = p_cover_path then
        raise exception using errcode = '22023', message = 'Invalid photo change';
    end if;

    insert into public.superadmin_profiles (profile_id)
    values (p_actor_id)
    on conflict (profile_id) do nothing;

    -- Serializes concurrent saves for this account.
    select * into account
    from public.superadmin_profiles
    where profile_id = p_actor_id
    for update;

    if p_expected_version is distinct from account.version then
        raise exception using errcode = 'P0001', message = 'Account changed';
    end if;

    -- Claim staged uploads so cleanup can no longer delete them.
    delete from public.superadmin_photo_cleanup
    where object_path in (p_photo_path, p_cover_path)
      and profile_id = p_actor_id
      and delete_after > now();
    get diagnostics claimed = row_count;
    if claimed <> num_nonnulls(p_photo_path, p_cover_path) then
        raise exception using errcode = '22023', message = 'Photo was not staged';
    end if;

    -- Queue whatever is being replaced or removed.
    insert into public.superadmin_photo_cleanup (object_path, profile_id, delete_after)
    select old.path, p_actor_id, now()
    from (values
        (account.photo_path, p_photo_action),
        (account.cover_path, p_cover_action)
    ) as old (path, action)
    where old.action <> 'keep' and old.path is not null;

    update public.superadmin_profiles
    set first_name = p_first_name,
        middle_name = p_middle_name,
        last_name = p_last_name,
        contact_number = p_contact_number,
        contact_email = p_contact_email,
        photo_path = case p_photo_action
            when 'replace' then p_photo_path
            when 'remove' then null
            else photo_path
        end,
        cover_path = case p_cover_action
            when 'replace' then p_cover_path
            when 'remove' then null
            else cover_path
        end,
        version = version + 1,
        updated_at = now()
    where profile_id = p_actor_id;

    return public.get_superadmin_account(p_actor_id);
end;
$function$;

create function public.deactivate_superadmin_account(p_actor_id uuid)
returns void
language plpgsql
security definer
set search_path = ''
as $function$
begin
    -- Locking every active Super Admin stops two of them leaving none behind.
    perform 1
    from public.profiles
    where role = 'SuperAdmin' and status = 'active'
    order by id
    for update;

    perform public.assert_active_superadmin(p_actor_id);

    if not exists (
        select 1
        from public.profiles
        where role = 'SuperAdmin'
          and status = 'active'
          and id <> p_actor_id
    ) then
        raise exception using errcode = 'P0002', message = 'Last active Super Admin';
    end if;

    update public.profiles
    set status = 'inactive'
    where id = p_actor_id;
end;
$function$;

revoke all on function public.save_superadmin_account(
    uuid, bigint, text, text, text, text, text, text, text, text, text
) from public, anon, authenticated, service_role;
revoke all on function public.deactivate_superadmin_account(uuid)
    from public, anon, authenticated, service_role;

grant execute on function public.save_superadmin_account(
    uuid, bigint, text, text, text, text, text, text, text, text, text
) to service_role;
grant execute on function public.deactivate_superadmin_account(uuid) to service_role;
