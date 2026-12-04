create function public.get_superadmin_notification_preference(
    p_actor_id uuid,
    p_event_key text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_profile_id uuid;
    v_enabled boolean;
begin
    if p_event_key is distinct from 'settings_audit_retention_changed' then
        raise exception using
            errcode = '22023',
            message = 'unsupported notification event key';
    end if;

    select profile.id
    into v_profile_id
    from public.profiles as profile
    where profile.id = p_actor_id
      and profile.role = 'SuperAdmin'
      and profile.status = 'active'
    for share;

    if not found then
        raise exception using
            errcode = '42501',
            message = 'active Super Admin required';
    end if;

    select preference.enabled
    into v_enabled
    from public.superadmin_notification_preferences as preference
    where preference.profile_id = v_profile_id
      and preference.event_key = p_event_key
    for share;

    if not found then
        raise exception using
            errcode = '55000',
            message = 'Super Admin notification preference is unavailable';
    end if;

    return pg_catalog.jsonb_build_object('enabled', v_enabled);
end;
$function$;

create function public.set_superadmin_notification_preference(
    p_actor_id uuid,
    p_event_key text,
    p_enabled boolean
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_profile_id uuid;
    v_enabled boolean;
    v_changed boolean := false;
begin
    if p_event_key is distinct from 'settings_audit_retention_changed' then
        raise exception using
            errcode = '22023',
            message = 'unsupported notification event key';
    end if;
    if p_enabled is null then
        raise exception using
            errcode = '22023',
            message = 'enabled must be true or false';
    end if;

    select profile.id
    into v_profile_id
    from public.profiles as profile
    where profile.id = p_actor_id
      and profile.role = 'SuperAdmin'
      and profile.status = 'active'
    for update;

    if not found then
        raise exception using
            errcode = '42501',
            message = 'active Super Admin required';
    end if;

    select preference.enabled
    into v_enabled
    from public.superadmin_notification_preferences as preference
    where preference.profile_id = v_profile_id
      and preference.event_key = p_event_key
    for update;

    if not found then
        raise exception using
            errcode = '55000',
            message = 'Super Admin notification preference is unavailable';
    end if;

    if v_enabled is distinct from p_enabled then
        update public.superadmin_notification_preferences as preference
        set enabled = p_enabled
        where preference.profile_id = v_profile_id
          and preference.event_key = p_event_key;

        v_enabled := p_enabled;
        v_changed := true;
    end if;

    return pg_catalog.jsonb_build_object(
        'enabled', v_enabled,
        'changed', v_changed
    );
end;
$function$;

revoke all on function public.get_superadmin_notification_preference(uuid, text)
    from public, anon, authenticated, service_role;
revoke all on function public.set_superadmin_notification_preference(
    uuid, text, boolean
) from public, anon, authenticated, service_role;

grant execute on function public.get_superadmin_notification_preference(uuid, text)
    to service_role;
grant execute on function public.set_superadmin_notification_preference(
    uuid, text, boolean
) to service_role;
