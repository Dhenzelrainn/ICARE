create extension if not exists pgcrypto with schema extensions;

create function private.settings_audit_assert_actor(p_actor_id uuid)
returns table (actor_id uuid, actor_name text, actor_role text)
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_actor public.profiles%rowtype;
begin
    select profile.*
    into v_actor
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

    return query
    select v_actor.id, v_actor.username, v_actor.role;
end;
$$;

create function private.settings_audit_policy_at(p_at timestamptz)
returns table (
    active_days integer,
    pending_days integer,
    pending_effective_at timestamptz,
    revision bigint
)
language sql
stable
set search_path = ''
as $$
    select
        case when is_due then setting.pending_days else setting.active_days end,
        case when is_due then null::integer else setting.pending_days end,
        case when is_due then null::timestamptz
             else setting.pending_effective_at end,
        case when is_due then setting.pending_activation_revision
             else setting.revision end
    from public.app_settings as setting
    cross join lateral (
        select setting.pending_days is not null
            and setting.pending_effective_at <= p_at as is_due
    ) as resolved
    where setting.setting_key = 'settings_audit.retention_days';
$$;

create function private.settings_audit_impact(
    p_baseline_cutoff timestamptz,
    p_cutoff timestamptz
)
returns jsonb
language sql
stable
set search_path = ''
as $$
    select pg_catalog.jsonb_build_object(
        'affected_count', pg_catalog.count(*)::bigint,
        'held_count', pg_catalog.count(*) filter (where affected.is_held)::bigint,
        'affected_digest',
            pg_catalog.encode(
                extensions.digest(
                    coalesce(
                        pg_catalog.string_agg(affected.id::text, ',' order by affected.id),
                        ''
                    )::bytea,
                    'sha256'
                ),
                'hex'
            ),
        'held_digest',
            pg_catalog.encode(
                extensions.digest(
                    coalesce(
                        pg_catalog.string_agg(
                            affected.id::text,
                            ',' order by affected.id
                        ) filter (where affected.is_held),
                        ''
                    )::bytea,
                    'sha256'
                ),
                'hex'
            )
    )
    from (
        select
            event.id,
            exists (
                select 1
                from public.settings_audit_investigation_holds as hold
                where hold.event_id = event.id
                  and hold.released_at is null
            ) as is_held
        from public.settings_audit_events as event
        where event.occurred_at > p_baseline_cutoff
          and event.occurred_at <= p_cutoff
    ) as affected;
$$;

create function private.settings_audit_lock_hold_writes()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    perform pg_catalog.pg_advisory_xact_lock(1163082545, 1);
    return null;
end;
$$;

create function private.settings_audit_guard_hold_row()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    if tg_op = 'INSERT' then
        if new.released_at is not null then
            raise exception using
                errcode = '42501',
                message = 'investigation holds must be created active';
        end if;
        return new;
    end if;

    if tg_op = 'UPDATE' then
        if old.released_at is not null
           or new.released_at is null
           or new.event_id is distinct from old.event_id
           or new.investigation_id is distinct from old.investigation_id
           or new.created_at is distinct from old.created_at then
            raise exception using
                errcode = '42501',
                message = 'investigation holds may only be released once';
        end if;
        return new;
    end if;

    if exists (
        select 1
        from public.settings_audit_events as event
        where event.id = old.event_id
    ) then
        raise exception using
            errcode = '42501',
            message = 'investigation holds are removed with their audit event';
    end if;
    return old;
end;
$$;

create trigger settings_audit_hold_writes_lock
before insert or update or delete or truncate
on public.settings_audit_investigation_holds
for each statement
execute function private.settings_audit_lock_hold_writes();

create trigger settings_audit_hold_row_guard
before insert or update or delete
on public.settings_audit_investigation_holds
for each row
execute function private.settings_audit_guard_hold_row();

create function public.get_settings_audit_retention(p_actor_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_policy record;
    v_now timestamptz := pg_catalog.transaction_timestamp();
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

    return pg_catalog.jsonb_build_object(
        'active_days', v_policy.active_days,
        'pending_days', v_policy.pending_days,
        'pending_effective_at', v_policy.pending_effective_at,
        'revision', v_policy.revision
    );
end;
$$;

create function public.preview_settings_audit_retention(
    p_actor_id uuid,
    p_retention_days numeric
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_now timestamptz := pg_catalog.transaction_timestamp();
    v_effective_at timestamptz;
    v_cutoff_at timestamptz;
    v_baseline_days integer;
    v_policy record;
    v_impact jsonb;
begin
    if p_retention_days is null
       or p_retention_days <> pg_catalog.trunc(p_retention_days)
       or p_retention_days < 180
       or p_retention_days > 1095 then
        raise exception using
            errcode = '22023',
            message = 'retention days must be a whole number from 180 through 1095';
    end if;

    perform pg_catalog.pg_advisory_xact_lock(1163082545, 1);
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

    v_effective_at := v_now + interval '7 days';
    v_baseline_days := case
        when v_policy.pending_days is not null
         and v_policy.pending_effective_at <= v_effective_at
            then v_policy.pending_days
        else v_policy.active_days
    end;
    v_cutoff_at := v_effective_at
        - (p_retention_days::integer * interval '1 day');
    v_impact := private.settings_audit_impact(
        v_effective_at - (v_baseline_days * interval '1 day'),
        v_cutoff_at
    );

    return pg_catalog.jsonb_build_object(
        'actor_id', p_actor_id,
        'current_days', v_policy.active_days,
        'requested_days', p_retention_days::integer,
        'baseline_days', v_baseline_days,
        'affected_count', (v_impact ->> 'affected_count')::bigint,
        'held_count', (v_impact ->> 'held_count')::bigint,
        'affected_digest', v_impact ->> 'affected_digest',
        'held_digest', v_impact ->> 'held_digest',
        'effective_at', v_effective_at,
        'cutoff_at', v_cutoff_at,
        'revision', v_policy.revision,
        'previewed_at', v_now
    );
end;
$$;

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
as $$
declare
    v_now timestamptz := pg_catalog.transaction_timestamp();
    v_actor record;
    v_policy record;
    v_setting public.app_settings%rowtype;
    v_existing public.settings_audit_mutations%rowtype;
    v_claimed boolean;
    v_row_count bigint;
    v_previewed_at timestamptz;
    v_preview_effective_at timestamptz;
    v_preview_cutoff_at timestamptz;
    v_baseline_days integer;
    v_impact jsonb;
    v_before jsonb;
    v_after jsonb;
    v_event_id uuid;
    v_response jsonb;
begin
    if p_retention_days is null
       or p_retention_days <> pg_catalog.trunc(p_retention_days)
       or p_retention_days < 180
       or p_retention_days > 1095 then
        raise exception using
            errcode = '22023',
            message = 'retention days must be a whole number from 180 through 1095';
    end if;
    if p_expected_revision is null
       or p_expected_revision < 0
       or p_mutation_id is null
       or p_request_digest is null
       or p_request_digest !~ '^[0-9a-f]{64}$' then
        raise exception using
            errcode = '22023',
            message = 'invalid retention mutation request';
    end if;

    perform pg_catalog.pg_advisory_xact_lock(1163082545, 1);
    select *
    into v_actor
    from private.settings_audit_assert_actor(p_actor_id);

    insert into public.settings_audit_mutations (
        actor_id,
        mutation_id,
        request_digest,
        retention_days,
        expected_revision,
        preview_digest,
        previewed_at
    ) values (
        p_actor_id,
        p_mutation_id,
        p_request_digest,
        p_retention_days::integer,
        p_expected_revision,
        case
            when pg_catalog.jsonb_typeof(p_preview_claims) = 'object'
                then p_preview_claims ->> 'affected_digest'
            else null
        end,
        case
            when pg_catalog.jsonb_typeof(p_preview_claims) = 'object'
                then (p_preview_claims ->> 'previewed_at')::timestamptz
            else null
        end
    )
    on conflict (actor_id, mutation_id) do nothing;

    get diagnostics v_row_count = row_count;
    v_claimed := v_row_count > 0;
    if not v_claimed then
        select *
        into v_existing
        from public.settings_audit_mutations as mutation
        where mutation.actor_id = p_actor_id
          and mutation.mutation_id = p_mutation_id
        for update;

        if not found then
            raise exception using
                errcode = '40001',
                message = 'retention mutation receipt is unavailable';
        end if;

        if v_existing.request_digest <> p_request_digest
           or v_existing.retention_days <> p_retention_days::integer
           or v_existing.expected_revision <> p_expected_revision then
            return pg_catalog.jsonb_build_object(
                'status', 'conflict',
                'code', 'mutation_id_reused'
            );
        end if;

        if v_existing.response is null then
            raise exception using
                errcode = '40001',
                message = 'retention mutation receipt is incomplete';
        end if;
        return v_existing.response;
    end if;

    select *
    into v_setting
    from public.app_settings as setting
    where setting.setting_key = 'settings_audit.retention_days'
    for update;

    if not found then
        raise exception using
            errcode = '55000',
            message = 'Settings audit retention policy is unavailable';
    end if;

    if v_setting.pending_days is not null
       and v_setting.pending_effective_at <= v_now then
        update public.app_settings as setting
        set active_days = setting.pending_days,
            pending_days = null,
            pending_effective_at = null,
            revision = setting.pending_activation_revision,
            pending_activation_revision = null
        where setting.setting_key = 'settings_audit.retention_days'
        returning setting.* into v_setting;
    end if;

    select *
    into v_policy
    from private.settings_audit_policy_at(v_now);

    if p_expected_revision <> v_policy.revision then
        delete from public.settings_audit_mutations as mutation
        where mutation.actor_id = p_actor_id
          and mutation.mutation_id = p_mutation_id;
        return pg_catalog.jsonb_build_object(
            'status', 'conflict',
            'code', 'stale_revision'
        );
    end if;

    v_before := pg_catalog.jsonb_build_object(
        'active_days', v_setting.active_days,
        'pending_days', v_setting.pending_days,
        'pending_effective_at', v_setting.pending_effective_at,
        'revision', v_setting.revision,
        'pending_activation_revision', v_setting.pending_activation_revision
    );

    if (v_setting.pending_days is null
        and p_retention_days::integer = v_setting.active_days)
       or p_retention_days::integer = v_setting.pending_days then
        v_response := pg_catalog.jsonb_build_object(
            'status', 'ok',
            'changed', false,
            'active_days', v_policy.active_days,
            'pending_days', v_policy.pending_days,
            'pending_effective_at', v_policy.pending_effective_at,
            'revision', v_policy.revision,
            'event_id', null
        );
        update public.settings_audit_mutations as mutation
        set response = v_response
        where mutation.actor_id = p_actor_id
          and mutation.mutation_id = p_mutation_id;
        return v_response;
    end if;

    if p_retention_days::integer < v_setting.active_days then
        if p_preview_claims is null
           or pg_catalog.jsonb_typeof(p_preview_claims) <> 'object'
           or p_preview_claims ->> 'actor_id' <> p_actor_id::text
           or p_preview_claims ->> 'requested_days'
                <> p_retention_days::integer::text
           or p_preview_claims ->> 'revision' <> v_policy.revision::text then
            delete from public.settings_audit_mutations as mutation
            where mutation.actor_id = p_actor_id
              and mutation.mutation_id = p_mutation_id;
            return pg_catalog.jsonb_build_object(
                'status', 'conflict',
                'code', 'stale_preview'
            );
        end if;

        v_previewed_at := (p_preview_claims ->> 'previewed_at')::timestamptz;
        v_preview_effective_at :=
            (p_preview_claims ->> 'effective_at')::timestamptz;
        v_preview_cutoff_at :=
            (p_preview_claims ->> 'cutoff_at')::timestamptz;
        if v_previewed_at > v_now
           or v_now > v_previewed_at + interval '5 minutes'
           or v_preview_effective_at <> v_previewed_at + interval '7 days'
           or v_preview_cutoff_at <> v_preview_effective_at
                - (p_retention_days::integer * interval '1 day') then
            delete from public.settings_audit_mutations as mutation
            where mutation.actor_id = p_actor_id
              and mutation.mutation_id = p_mutation_id;
            return pg_catalog.jsonb_build_object(
                'status', 'conflict',
                'code', 'stale_preview'
            );
        end if;

        v_baseline_days := case
            when v_policy.pending_days is not null
             and v_policy.pending_effective_at <= v_preview_effective_at
                then v_policy.pending_days
            else v_policy.active_days
        end;
        if p_preview_claims ->> 'current_days'
                <> v_policy.active_days::text
           or p_preview_claims ->> 'baseline_days'
                <> v_baseline_days::text
           or p_preview_claims ->> 'affected_count' is null
           or p_preview_claims ->> 'held_count' is null
           or p_preview_claims ->> 'affected_digest'
                !~ '^[0-9a-f]{64}$'
           or p_preview_claims ->> 'held_digest'
                !~ '^[0-9a-f]{64}$' then
            delete from public.settings_audit_mutations as mutation
            where mutation.actor_id = p_actor_id
              and mutation.mutation_id = p_mutation_id;
            return pg_catalog.jsonb_build_object(
                'status', 'conflict',
                'code', 'stale_preview'
            );
        end if;

        v_baseline_days := case
            when v_policy.pending_days is not null
             and v_policy.pending_effective_at <= v_now + interval '7 days'
                then v_policy.pending_days
            else v_policy.active_days
        end;
        v_impact := private.settings_audit_impact(
            (v_now + interval '7 days')
                - (v_baseline_days * interval '1 day'),
            (v_now + interval '7 days')
                - (p_retention_days::integer * interval '1 day')
        );

        if (v_impact ->> 'affected_count')::bigint
                <> (p_preview_claims ->> 'affected_count')::bigint
           or (v_impact ->> 'held_count')::bigint
                <> (p_preview_claims ->> 'held_count')::bigint
           or v_impact ->> 'affected_digest'
                <> p_preview_claims ->> 'affected_digest'
           or v_impact ->> 'held_digest'
                <> p_preview_claims ->> 'held_digest' then
            delete from public.settings_audit_mutations as mutation
            where mutation.actor_id = p_actor_id
              and mutation.mutation_id = p_mutation_id;
            return pg_catalog.jsonb_build_object(
                'status', 'conflict',
                'code', 'stale_preview'
            );
        end if;
    elsif p_preview_claims is not null
       and p_preview_claims <> 'null'::jsonb then
        delete from public.settings_audit_mutations as mutation
        where mutation.actor_id = p_actor_id
          and mutation.mutation_id = p_mutation_id;
        return pg_catalog.jsonb_build_object(
            'status', 'conflict',
            'code', 'stale_preview'
        );
    end if;

    if p_retention_days::integer >= v_setting.active_days then
        update public.app_settings as setting
        set active_days = p_retention_days::integer,
            pending_days = null,
            pending_effective_at = null,
            revision = setting.revision + 1,
            pending_activation_revision = null
        where setting.setting_key = 'settings_audit.retention_days'
        returning setting.* into v_setting;
    else
        update public.app_settings as setting
        set pending_days = p_retention_days::integer,
            pending_effective_at = v_now + interval '7 days',
            revision = setting.revision + 1,
            pending_activation_revision = setting.revision + 2
        where setting.setting_key = 'settings_audit.retention_days'
        returning setting.* into v_setting;
    end if;

    v_after := pg_catalog.jsonb_build_object(
        'active_days', v_setting.active_days,
        'pending_days', v_setting.pending_days,
        'pending_effective_at', v_setting.pending_effective_at,
        'revision', v_setting.revision,
        'pending_activation_revision', v_setting.pending_activation_revision
    );

    insert into public.settings_audit_events (
        actor_id,
        actor_name,
        actor_role,
        action_key,
        setting_key,
        before_value,
        after_value,
        mutation_id
    ) values (
        p_actor_id,
        v_actor.actor_name,
        v_actor.actor_role,
        'settings.changed',
        'settings_audit.retention_days',
        v_before,
        v_after,
        p_mutation_id
    )
    returning id into v_event_id;

    v_response := pg_catalog.jsonb_build_object(
        'status', 'ok',
        'changed', true,
        'active_days', v_setting.active_days,
        'pending_days', v_setting.pending_days,
        'pending_effective_at', v_setting.pending_effective_at,
        'revision', v_setting.revision,
        'event_id', v_event_id
    );
    update public.settings_audit_mutations as mutation
    set response = v_response
    where mutation.actor_id = p_actor_id
      and mutation.mutation_id = p_mutation_id;

    return v_response;
end;
$$;

create function public.cleanup_settings_audit_retention()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_now timestamptz := pg_catalog.transaction_timestamp();
    v_setting public.app_settings%rowtype;
    v_policy record;
    v_cutoff_at timestamptz;
    v_deleted_count bigint;
    v_held_count bigint;
begin
    perform pg_catalog.pg_advisory_xact_lock(1163082545, 1);

    select *
    into v_setting
    from public.app_settings as setting
    where setting.setting_key = 'settings_audit.retention_days'
    for update;

    if not found then
        raise exception using
            errcode = '55000',
            message = 'Settings audit retention policy is unavailable';
    end if;

    if v_setting.pending_days is not null
       and v_setting.pending_effective_at <= v_now then
        update public.app_settings as setting
        set active_days = setting.pending_days,
            pending_days = null,
            pending_effective_at = null,
            revision = setting.pending_activation_revision,
            pending_activation_revision = null
        where setting.setting_key = 'settings_audit.retention_days'
        returning setting.* into v_setting;
    end if;

    select *
    into v_policy
    from private.settings_audit_policy_at(v_now);

    v_cutoff_at := v_now - (v_policy.active_days * interval '1 day');

    select pg_catalog.count(distinct event.id)
    into v_held_count
    from public.settings_audit_events as event
    where event.occurred_at <= v_cutoff_at
      and exists (
          select 1
          from public.settings_audit_investigation_holds as hold
          where hold.event_id = event.id
            and hold.released_at is null
      );

    delete from public.settings_audit_events as event
    where event.occurred_at <= v_cutoff_at
      and not exists (
          select 1
          from public.settings_audit_investigation_holds as hold
          where hold.event_id = event.id
            and hold.released_at is null
      );
    get diagnostics v_deleted_count = row_count;

    insert into public.settings_audit_cleanup_runs (
        run_at,
        retention_days,
        policy_revision,
        cutoff_at,
        deleted_count,
        held_candidate_count
    ) values (
        v_now,
        v_policy.active_days,
        v_policy.revision,
        v_cutoff_at,
        v_deleted_count,
        v_held_count
    );

    return pg_catalog.jsonb_build_object(
        'run_at', v_now,
        'retention_days', v_policy.active_days,
        'policy_revision', v_policy.revision,
        'cutoff_at', v_cutoff_at,
        'deleted_count', v_deleted_count,
        'held_candidate_count', v_held_count
    );
end;
$$;

revoke all on function private.settings_audit_assert_actor(uuid)
    from public, anon, authenticated, service_role;
revoke all on function private.settings_audit_policy_at(timestamptz)
    from public, anon, authenticated, service_role;
revoke all on function private.settings_audit_impact(timestamptz, timestamptz)
    from public, anon, authenticated, service_role;
revoke all on function private.settings_audit_lock_hold_writes()
    from public, anon, authenticated, service_role;
revoke all on function private.settings_audit_guard_hold_row()
    from public, anon, authenticated, service_role;

revoke all on function public.get_settings_audit_retention(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.preview_settings_audit_retention(uuid, numeric)
    from public, anon, authenticated, service_role;
revoke all on function public.apply_settings_audit_retention(
    uuid, numeric, bigint, uuid, text, jsonb
) from public, anon, authenticated, service_role;
revoke all on function public.cleanup_settings_audit_retention()
    from public, anon, authenticated, service_role;

grant execute on function public.get_settings_audit_retention(uuid)
    to service_role;
grant execute on function public.preview_settings_audit_retention(uuid, numeric)
    to service_role;
grant execute on function public.apply_settings_audit_retention(
    uuid, numeric, bigint, uuid, text, jsonb
) to service_role;
grant execute on function public.cleanup_settings_audit_retention()
    to postgres;

select cron.schedule(
    'icare-settings-audit-retention',
    '17 * * * *',
    'select public.cleanup_settings_audit_retention();'
);
