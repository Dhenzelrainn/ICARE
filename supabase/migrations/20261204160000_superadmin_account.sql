-- Super Admin's own profile details and private photo. Only the Flask server
-- (service_role) calls these functions, always with the signed-in account id.

create table public.superadmin_profiles (
    profile_id uuid primary key references public.profiles (id) on delete cascade,
    full_name text not null default '',
    contact_number text not null default '',
    contact_email text not null default '',
    photo_path text,
    version bigint not null default 0,
    updated_at timestamptz not null default now(),
    constraint superadmin_profiles_full_name_check check (char_length(full_name) <= 120),
    constraint superadmin_profiles_contact_number_check check (char_length(contact_number) <= 32),
    constraint superadmin_profiles_contact_email_check check (char_length(contact_email) <= 254),
    constraint superadmin_profiles_photo_path_check check (char_length(photo_path) <= 200)
);

-- Storage objects that are not (or no longer) anyone's photo. A staged upload
-- becomes deletable after an hour; a replaced or removed photo immediately.
create table public.superadmin_photo_cleanup (
    object_path text primary key,
    profile_id uuid not null,
    delete_after timestamptz not null
);

create index superadmin_photo_cleanup_due_index
    on public.superadmin_photo_cleanup (profile_id, delete_after);

alter table public.superadmin_profiles enable row level security;
alter table public.superadmin_photo_cleanup enable row level security;

revoke all on table public.superadmin_profiles, public.superadmin_photo_cleanup
    from public, anon, authenticated, service_role;

create function public.assert_active_superadmin(p_actor_id uuid)
returns void
language plpgsql
stable
set search_path = ''
as $function$
begin
    if not exists (
        select 1
        from public.profiles as actor
        where actor.id = p_actor_id
          and actor.role = 'SuperAdmin'
          and actor.status = 'active'
    ) then
        raise exception using errcode = '42501', message = 'Not authorized';
    end if;
end;
$function$;

create function public.get_superadmin_account(p_actor_id uuid)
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
        'full_name', coalesce(account.full_name, ''),
        'contact_number', coalesce(account.contact_number, ''),
        'contact_email', coalesce(account.contact_email, ''),
        'photo_path', account.photo_path,
        'version', coalesce(account.version, 0)
    );
end;
$function$;

create function public.save_superadmin_account(
    p_actor_id uuid,
    p_expected_version bigint,
    p_full_name text,
    p_contact_number text,
    p_contact_email text,
    p_photo_action text,
    p_photo_path text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    account public.superadmin_profiles;
begin
    perform public.assert_active_superadmin(p_actor_id);

    if p_photo_action is null
       or p_photo_action not in ('keep', 'replace', 'remove')
       or (p_photo_action = 'replace') <> (p_photo_path is not null) then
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

    if p_photo_action = 'replace' then
        delete from public.superadmin_photo_cleanup
        where object_path = p_photo_path
          and profile_id = p_actor_id
          and delete_after > now();
        if not found then
            raise exception using errcode = '22023', message = 'Photo was not staged';
        end if;
    end if;

    if p_photo_action <> 'keep' and account.photo_path is not null then
        insert into public.superadmin_photo_cleanup (object_path, profile_id, delete_after)
        values (account.photo_path, p_actor_id, now());
    end if;

    update public.superadmin_profiles
    set full_name = p_full_name,
        contact_number = p_contact_number,
        contact_email = p_contact_email,
        photo_path = case p_photo_action
            when 'replace' then p_photo_path
            when 'remove' then null
            else photo_path
        end,
        version = version + 1,
        updated_at = now()
    where profile_id = p_actor_id;

    return public.get_superadmin_account(p_actor_id);
end;
$function$;

create function public.stage_superadmin_photo(p_actor_id uuid, p_object_path text)
returns void
language plpgsql
security definer
set search_path = ''
as $function$
begin
    perform public.assert_active_superadmin(p_actor_id);

    if p_object_path is null
       or char_length(p_object_path) > 200
       or not starts_with(p_object_path, p_actor_id::text || '/') then
        raise exception using errcode = '22023', message = 'Invalid photo path';
    end if;

    insert into public.superadmin_photo_cleanup (object_path, profile_id, delete_after)
    values (p_object_path, p_actor_id, now() + interval '1 hour');
end;
$function$;

create function public.list_superadmin_photo_cleanup(p_actor_id uuid)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $function$
begin
    perform public.assert_active_superadmin(p_actor_id);

    return (
        select coalesce(jsonb_agg(due.object_path), '[]'::jsonb)
        from (
            select object_path
            from public.superadmin_photo_cleanup
            where profile_id = p_actor_id
              and delete_after <= now()
            order by delete_after, object_path
            limit 20
        ) as due
    );
end;
$function$;

create function public.finish_superadmin_photo_cleanup(p_actor_id uuid, p_object_paths text[])
returns integer
language plpgsql
security definer
set search_path = ''
as $function$
declare
    removed integer;
begin
    perform public.assert_active_superadmin(p_actor_id);

    delete from public.superadmin_photo_cleanup
    where profile_id = p_actor_id
      and object_path = any (p_object_paths)
      and delete_after <= now();
    get diagnostics removed = row_count;
    return removed;
end;
$function$;

revoke all on function public.assert_active_superadmin(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.get_superadmin_account(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.save_superadmin_account(uuid, bigint, text, text, text, text, text)
    from public, anon, authenticated, service_role;
revoke all on function public.stage_superadmin_photo(uuid, text)
    from public, anon, authenticated, service_role;
revoke all on function public.list_superadmin_photo_cleanup(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.finish_superadmin_photo_cleanup(uuid, text[])
    from public, anon, authenticated, service_role;

grant execute on function public.get_superadmin_account(uuid) to service_role;
grant execute on function public.save_superadmin_account(uuid, bigint, text, text, text, text, text)
    to service_role;
grant execute on function public.stage_superadmin_photo(uuid, text) to service_role;
grant execute on function public.list_superadmin_photo_cleanup(uuid) to service_role;
grant execute on function public.finish_superadmin_photo_cleanup(uuid, text[]) to service_role;

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
    'superadmin-profile-photos',
    'superadmin-profile-photos',
    false,
    5242880,
    array['image/jpeg', 'image/png', 'image/webp']
);
