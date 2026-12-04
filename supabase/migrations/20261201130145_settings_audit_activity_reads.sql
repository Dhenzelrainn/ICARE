create function public.list_portal_activity_events(
    p_actor_id uuid,
    p_cursor_at timestamptz,
    p_cursor_source text,
    p_cursor_id uuid,
    p_limit integer
)
returns table (
    id uuid,
    kind text,
    occurred_at timestamptz,
    actor_name text,
    actor_role text,
    target_name text,
    last_seen_at timestamptz,
    closed_at timestamptz
)
language plpgsql
security definer
set search_path = ''
as $$
begin
    if p_limit is null or p_limit < 1 or p_limit > 101 then
        raise exception using
            errcode = '22023',
            message = 'activity page size is invalid';
    end if;
    if p_cursor_at is null
       and (p_cursor_source is not null or p_cursor_id is not null) then
        raise exception using
            errcode = '22023',
            message = 'activity cursor is invalid';
    end if;
    if p_cursor_at is not null
       and (p_cursor_source is null
            or p_cursor_source not in ('session', 'settings')
            or p_cursor_id is null) then
        raise exception using
            errcode = '22023',
            message = 'activity cursor is invalid';
    end if;

    perform 1
    from private.settings_audit_assert_actor(p_actor_id);

    return query
    select
        event.id,
        event.kind,
        event.occurred_at,
        event.actor_name,
        event.actor_role,
        event.target_name,
        event.last_seen_at,
        event.closed_at
    from public.portal_activity as event
    where event.occurred_at
            > pg_catalog.transaction_timestamp() - interval '30 days'
      and (
          p_cursor_at is null
          or (event.occurred_at, 'session'::text, event.id)
              < (p_cursor_at, p_cursor_source, p_cursor_id)
      )
    order by event.occurred_at desc, event.id desc
    limit p_limit;
end;
$$;

create function public.list_settings_audit_events(
    p_actor_id uuid,
    p_cursor_at timestamptz,
    p_cursor_source text,
    p_cursor_id uuid,
    p_limit integer
)
returns table (
    id uuid,
    occurred_at timestamptz,
    actor_name text,
    actor_role text,
    setting_key text,
    after_value jsonb
)
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_policy record;
    v_now timestamptz := pg_catalog.transaction_timestamp();
    v_cutoff timestamptz;
begin
    if p_limit is null or p_limit < 1 or p_limit > 101 then
        raise exception using
            errcode = '22023',
            message = 'activity page size is invalid';
    end if;
    if p_cursor_at is null
       and (p_cursor_source is not null or p_cursor_id is not null) then
        raise exception using
            errcode = '22023',
            message = 'activity cursor is invalid';
    end if;
    if p_cursor_at is not null
       and (p_cursor_source is null
            or p_cursor_source not in ('session', 'settings')
            or p_cursor_id is null) then
        raise exception using
            errcode = '22023',
            message = 'activity cursor is invalid';
    end if;

    perform 1
    from private.settings_audit_assert_actor(p_actor_id);

    select *
    into v_policy
    from private.settings_audit_policy_at(v_now);
    if not found then
        raise exception using
            errcode = '55000',
            message = 'Settings audit retention policy is unavailable';
    end if;
    v_cutoff := v_now - (v_policy.active_days * interval '1 day');

    return query
    select
        event.id,
        event.occurred_at,
        event.actor_name,
        event.actor_role,
        event.setting_key,
        event.after_value
    from public.settings_audit_events as event
    where event.occurred_at > v_cutoff
      and (
          p_cursor_at is null
          or (event.occurred_at, 'settings'::text, event.id)
              < (p_cursor_at, p_cursor_source, p_cursor_id)
      )
    order by event.occurred_at desc, event.id desc
    limit p_limit;
end;
$$;

create function public.get_settings_audit_event(
    p_actor_id uuid,
    p_event_id uuid
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_policy record;
    v_now timestamptz := pg_catalog.transaction_timestamp();
    v_cutoff timestamptz;
    v_event public.settings_audit_events%rowtype;
begin
    perform 1
    from private.settings_audit_assert_actor(p_actor_id);

    select *
    into v_policy
    from private.settings_audit_policy_at(v_now);
    if not found then
        raise exception using
            errcode = '55000',
            message = 'Settings audit retention policy is unavailable';
    end if;
    v_cutoff := v_now - (v_policy.active_days * interval '1 day');

    select event.*
    into v_event
    from public.settings_audit_events as event
    where event.id = p_event_id
      and event.occurred_at > v_cutoff;

    if not found then
        return null;
    end if;

    return pg_catalog.jsonb_build_object(
        'id', v_event.id,
        'source', 'settings',
        'kind', v_event.action_key,
        'occurred_at', v_event.occurred_at,
        'actor_name', v_event.actor_name,
        'actor_role', v_event.actor_role,
        'setting_key', v_event.setting_key,
        'before_value', v_event.before_value,
        'after_value', v_event.after_value
    );
end;
$$;

revoke all on function public.list_portal_activity_events(
    uuid, timestamptz, text, uuid, integer
) from public, anon, authenticated, service_role;
revoke all on function public.list_settings_audit_events(
    uuid, timestamptz, text, uuid, integer
) from public, anon, authenticated, service_role;
revoke all on function public.get_settings_audit_event(uuid, uuid)
    from public, anon, authenticated, service_role;

grant execute on function public.list_portal_activity_events(
    uuid, timestamptz, text, uuid, integer
) to service_role;
grant execute on function public.list_settings_audit_events(
    uuid, timestamptz, text, uuid, integer
) to service_role;
grant execute on function public.get_settings_audit_event(uuid, uuid)
    to service_role;
