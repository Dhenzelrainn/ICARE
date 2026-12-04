-- One one-time maintenance window. Whether it is scheduled, active, or over is
-- always derived from these timestamps; no job writes an activation.
create table public.maintenance_window (
    id boolean primary key default true check (id),
    starts_at timestamptz,
    ends_at timestamptz,
    revision bigint not null default 0 check (revision >= 0),
    check (
        (starts_at is null and ends_at is null)
        or (starts_at is not null and ends_at is not null
            and ends_at > starts_at
            and ends_at - starts_at <= interval '72 hours')
    )
);

alter table public.maintenance_window enable row level security;
revoke all on table public.maintenance_window
    from public, anon, authenticated, service_role;
insert into public.maintenance_window default values;

alter table public.settings_audit_events
    drop constraint settings_audit_events_setting_key_check;
alter table public.settings_audit_events
    add constraint settings_audit_events_setting_key_check
    check (setting_key in (
        'settings_audit.retention_days',
        'security.session_policy',
        'operations.maintenance_window'
    ));

create function public.read_maintenance_window_for_enforcement()
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
    select pg_catalog.to_jsonb(current_window) - 'id'
    from public.maintenance_window as current_window;
$$;

create function public.get_maintenance_window(p_actor_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
begin
    perform 1 from private.settings_audit_assert_actor(p_actor_id);
    return public.read_maintenance_window_for_enforcement();
end;
$$;

create function public.apply_maintenance_window(
    p_actor_id uuid,
    p_action text,
    p_starts_at timestamptz,
    p_ends_at timestamptz,
    p_expected_revision bigint,
    p_mutation_id uuid,
    p_request_digest text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_actor record;
    v_window public.maintenance_window%rowtype;
    v_existing public.settings_audit_mutations%rowtype;
    v_now timestamptz;
    v_starts_at timestamptz;
    v_ends_at timestamptz;
    v_changed boolean;
    v_before jsonb;
    v_event_id uuid;
    v_response jsonb;
begin
    if p_action is null
       or p_action not in ('schedule', 'start_now', 'cancel')
       or (p_action = 'schedule' and p_starts_at is null)
       or (p_action <> 'schedule' and p_starts_at is not null)
       or (p_action = 'cancel') <> (p_ends_at is null)
       or p_expected_revision is null
       or p_expected_revision < 0
       or p_mutation_id is null
       or p_request_digest is null
       or p_request_digest !~ '^[0-9a-f]{64}$' then
        raise exception using
            errcode = '22023',
            message = 'invalid maintenance request';
    end if;

    perform pg_catalog.pg_advisory_xact_lock(1163082545, 3);
    select * into v_actor
    from private.settings_audit_assert_actor(p_actor_id);

    -- Replay comes before the time checks, so a late retry still succeeds.
    select * into v_existing
    from public.settings_audit_mutations as mutation
    where mutation.actor_id = p_actor_id
      and mutation.mutation_id = p_mutation_id;
    if found then
        if v_existing.request_digest <> p_request_digest
           or v_existing.expected_revision <> p_expected_revision then
            return pg_catalog.jsonb_build_object(
                'status', 'conflict', 'code', 'mutation_id_reused'
            );
        end if;
        return v_existing.response;
    end if;

    select * into v_window from public.maintenance_window for update;
    if p_expected_revision <> v_window.revision then
        return pg_catalog.jsonb_build_object(
            'status', 'conflict', 'code', 'stale_revision'
        );
    end if;

    v_now := pg_catalog.clock_timestamp();
    if p_action = 'cancel' then
        -- A window that is already over has nothing left to cancel.
        v_changed := v_window.ends_at is not null and v_window.ends_at > v_now;
    else
        if v_window.starts_at <= v_now and v_now < v_window.ends_at then
            return pg_catalog.jsonb_build_object(
                'status', 'conflict', 'code', 'window_active'
            );
        end if;
        v_starts_at := coalesce(p_starts_at, v_now);
        v_ends_at := p_ends_at;
        if (p_action = 'schedule' and v_starts_at <= v_now)
           or v_ends_at <= v_starts_at
           or v_ends_at - v_starts_at > interval '72 hours' then
            raise exception using
                errcode = '22023',
                message = 'invalid maintenance window';
        end if;
        v_changed := v_window.starts_at is distinct from v_starts_at
            or v_window.ends_at is distinct from v_ends_at;
    end if;

    insert into public.settings_audit_mutations (
        actor_id, mutation_id, request_digest, expected_revision
    ) values (
        p_actor_id, p_mutation_id, p_request_digest, p_expected_revision
    );

    if v_changed then
        v_before := pg_catalog.jsonb_build_object(
            'starts_at', v_window.starts_at, 'ends_at', v_window.ends_at
        );
        update public.maintenance_window
        set starts_at = v_starts_at,
            ends_at = v_ends_at,
            revision = revision + 1
        -- API connections load safeupdate, which rejects a bare UPDATE.
        where id
        returning * into v_window;

        insert into public.settings_audit_events (
            actor_id, actor_name, actor_role, action_key, setting_key,
            before_value, after_value, mutation_id
        ) values (
            p_actor_id, v_actor.actor_name, v_actor.actor_role,
            'settings.changed', 'operations.maintenance_window',
            v_before,
            pg_catalog.jsonb_build_object(
                'starts_at', v_starts_at, 'ends_at', v_ends_at
            ),
            p_mutation_id
        )
        returning id into v_event_id;
    end if;

    v_response := (pg_catalog.to_jsonb(v_window) - 'id')
        || pg_catalog.jsonb_build_object(
            'status', 'ok',
            'changed', v_changed,
            'event_id', v_event_id
        );
    update public.settings_audit_mutations as mutation
    set response = v_response
    where mutation.actor_id = p_actor_id
      and mutation.mutation_id = p_mutation_id;
    return v_response;
end;
$$;

revoke all on function public.read_maintenance_window_for_enforcement()
    from public, anon, authenticated, service_role;
revoke all on function public.get_maintenance_window(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.apply_maintenance_window(
    uuid, text, timestamptz, timestamptz, bigint, uuid, text
) from public, anon, authenticated, service_role;
grant execute on function public.read_maintenance_window_for_enforcement()
    to service_role;
grant execute on function public.get_maintenance_window(uuid) to service_role;
grant execute on function public.apply_maintenance_window(
    uuid, text, timestamptz, timestamptz, bigint, uuid, text
) to service_role;
