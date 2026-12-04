alter function public.apply_settings_audit_retention(
    uuid, numeric, bigint, uuid, text, jsonb
) set schema private;
alter function private.apply_settings_audit_retention(
    uuid, numeric, bigint, uuid, text, jsonb
) rename to apply_settings_audit_retention_without_notifications;

create function private.fanout_superadmin_retention_notification()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_before_active integer;
    v_before_pending integer;
    v_before_effective_at timestamptz;
    v_after_active integer;
    v_after_pending integer;
    v_after_effective_at timestamptz;
    v_summary text;
    v_candidate record;
    v_recipient_id uuid;
    v_enabled boolean;
begin
    if pg_catalog.current_setting(
        'icare.settings_notification_fanout',
        true
    ) is distinct from 'on' then
        return new;
    end if;

    if pg_catalog.jsonb_typeof(new.before_value -> 'active_days')
            is distinct from 'number'
       or pg_catalog.jsonb_typeof(new.after_value -> 'active_days')
            is distinct from 'number' then
        raise exception using
            errcode = '55000',
            message = 'retention event contains an invalid active value';
    end if;

    v_before_active := (new.before_value ->> 'active_days')::integer;
    v_after_active := (new.after_value ->> 'active_days')::integer;

    if pg_catalog.jsonb_typeof(new.before_value -> 'pending_days') = 'null' then
        v_before_pending := null;
    elsif pg_catalog.jsonb_typeof(new.before_value -> 'pending_days') = 'number' then
        v_before_pending := (new.before_value ->> 'pending_days')::integer;
    else
        raise exception using
            errcode = '55000',
            message = 'retention event contains an invalid prior pending value';
    end if;

    if pg_catalog.jsonb_typeof(new.after_value -> 'pending_days') = 'null' then
        v_after_pending := null;
    elsif pg_catalog.jsonb_typeof(new.after_value -> 'pending_days') = 'number' then
        v_after_pending := (new.after_value ->> 'pending_days')::integer;
    else
        raise exception using
            errcode = '55000',
            message = 'retention event contains an invalid pending value';
    end if;

    if v_before_pending is null then
        if pg_catalog.jsonb_typeof(
            new.before_value -> 'pending_effective_at'
        ) is distinct from 'null' then
            raise exception using
                errcode = '55000',
                message = 'retention event contains an invalid prior effective time';
        end if;
        v_before_effective_at := null;
    else
        if pg_catalog.jsonb_typeof(
            new.before_value -> 'pending_effective_at'
        ) is distinct from 'string' then
            raise exception using
                errcode = '55000',
                message = 'retention event is missing its prior effective time';
        end if;
        v_before_effective_at :=
            (new.before_value ->> 'pending_effective_at')::timestamptz;
    end if;

    if v_after_pending is null then
        if pg_catalog.jsonb_typeof(
            new.after_value -> 'pending_effective_at'
        ) is distinct from 'null' then
            raise exception using
                errcode = '55000',
                message = 'retention event contains an invalid effective time';
        end if;
        v_after_effective_at := null;
    else
        if pg_catalog.jsonb_typeof(
            new.after_value -> 'pending_effective_at'
        ) is distinct from 'string' then
            raise exception using
                errcode = '55000',
                message = 'retention event is missing its effective time';
        end if;
        v_after_effective_at :=
            (new.after_value ->> 'pending_effective_at')::timestamptz;
    end if;

    if v_before_active not between 180 and 1095
       or v_after_active not between 180 and 1095
       or (v_before_pending is not null
           and v_before_pending not between 180 and 1095)
       or (v_after_pending is not null
           and v_after_pending not between 180 and 1095) then
        raise exception using
            errcode = '55000',
            message = 'retention event contains an out-of-range value';
    end if;

    if v_after_pending is not null then
        if v_after_active <> v_before_active
           or v_after_pending >= v_after_active
           or v_after_pending is not distinct from v_before_pending
           or v_after_effective_at is null then
            raise exception using
                errcode = '55000',
                message = 'retention event is not a recognized scheduled change';
        end if;

        if v_before_pending is null then
            v_summary :=
                'Audit-retention reduction to '
                || v_after_pending::text
                || ' days is scheduled to take effect at '
                || pg_catalog.to_char(
                    v_after_effective_at at time zone 'UTC',
                    'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
                )
                || '.';
        else
            v_summary :=
                'Audit-retention reduction to '
                || v_after_pending::text
                || ' days is scheduled to take effect at '
                || pg_catalog.to_char(
                    v_after_effective_at at time zone 'UTC',
                    'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
                )
                || ', replacing the previous '
                || v_before_pending::text
                || '-day schedule.';
        end if;
    elsif v_after_active > v_before_active then
        if v_after_effective_at is not null then
            raise exception using
                errcode = '55000',
                message = 'immediate retention change has an effective time';
        end if;

        v_summary :=
            'Audit-retention period increased to '
            || v_after_active::text
            || ' days and is active immediately.';

        if v_before_pending is not null then
            v_summary := v_summary
                || ' The pending reduction to '
                || v_before_pending::text
                || ' days was canceled.';
        end if;
    elsif v_after_active = v_before_active
       and v_before_pending is not null then
        if v_after_effective_at is not null then
            raise exception using
                errcode = '55000',
                message = 'canceled retention change has an effective time';
        end if;

        v_summary :=
            'The pending reduction to '
            || v_before_pending::text
            || ' days was canceled; the active retention period remains '
            || v_after_active::text
            || ' days.';
    else
        raise exception using
            errcode = '55000',
            message = 'retention event is not a recognized policy transition';
    end if;

    for v_candidate in
        select profile.id as profile_id
        from public.profiles as profile
        where profile.role = 'SuperAdmin'
          and profile.status = 'active'
        order by profile.id
    loop
        if v_candidate.profile_id = new.actor_id then
            -- The retention RPC already holds this profile FOR SHARE. Do not
            -- upgrade it after a preference writer may be queued for FOR UPDATE.
            select profile.id
            into v_recipient_id
            from public.profiles as profile
            where profile.id = v_candidate.profile_id
              and profile.role = 'SuperAdmin'
              and profile.status = 'active'
            for share;
        else
            select profile.id
            into v_recipient_id
            from public.profiles as profile
            where profile.id = v_candidate.profile_id
              and profile.role = 'SuperAdmin'
              and profile.status = 'active'
            for update;
        end if;

        if not found then
            continue;
        end if;

        select preference.enabled
        into v_enabled
        from public.superadmin_notification_preferences as preference
        where preference.profile_id = v_recipient_id
          and preference.event_key = 'settings_audit_retention_changed'
        for update;

        if not found then
            raise exception using
                errcode = '55000',
                message = 'Super Admin notification preference is unavailable';
        end if;

        if v_enabled then
            insert into public.superadmin_notifications (
                recipient_profile_id,
                source_event_id,
                event_key,
                summary,
                effective_at
            ) values (
                v_recipient_id,
                new.id,
                'settings_audit_retention_changed',
                v_summary,
                v_after_effective_at
            );
        end if;
    end loop;

    return new;
end;
$function$;

create trigger settings_audit_notifications_fanout
after insert on public.settings_audit_events
for each row
execute function private.fanout_superadmin_retention_notification();

create function public.apply_settings_audit_retention(
    p_actor_id uuid,
    p_retention_days numeric,
    p_expected_revision bigint,
    p_mutation_id uuid,
    p_request_digest text,
    p_preview_claims jsonb
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_response jsonb;
begin
    perform pg_catalog.set_config(
        'icare.settings_notification_fanout',
        'on',
        true
    );

    v_response := private.apply_settings_audit_retention_without_notifications(
        p_actor_id,
        p_retention_days,
        p_expected_revision,
        p_mutation_id,
        p_request_digest,
        p_preview_claims
    );

    perform pg_catalog.set_config(
        'icare.settings_notification_fanout',
        'off',
        true
    );

    return v_response;
end;
$function$;

revoke all on function private.fanout_superadmin_retention_notification()
    from public, anon, authenticated, service_role;
revoke all on function private.apply_settings_audit_retention_without_notifications(
    uuid, numeric, bigint, uuid, text, jsonb
) from public, anon, authenticated, service_role;
revoke all on function public.apply_settings_audit_retention(
    uuid, numeric, bigint, uuid, text, jsonb
) from public, anon, authenticated, service_role;

grant execute on function public.apply_settings_audit_retention(
    uuid, numeric, bigint, uuid, text, jsonb
) to service_role;
