create table public.security_policy (
    id boolean primary key default true check (id),
    max_session_hours integer not null default 24
        check (max_session_hours between 1 and 24),
    idle_timeout_minutes integer not null default 30
        check (idle_timeout_minutes between 5 and 60),
    max_failed_attempts integer not null default 5
        check (max_failed_attempts between 3 and 10),
    lockout_minutes integer not null default 15
        check (lockout_minutes between 5 and 30),
    revision bigint not null default 0 check (revision >= 0)
);

alter table public.security_policy enable row level security;
revoke all on table public.security_policy
    from public, anon, authenticated, service_role;
insert into public.security_policy default values;

-- The shared audit tables previously accepted only the retention setting.
alter table public.settings_audit_events
    drop constraint settings_audit_events_setting_key_check;
alter table public.settings_audit_events
    add constraint settings_audit_events_setting_key_check
    check (setting_key in (
        'settings_audit.retention_days',
        'security.session_policy'
    ));
alter table public.settings_audit_mutations
    alter column retention_days drop not null;

create function public.read_security_policy_for_enforcement()
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
    select pg_catalog.to_jsonb(policy) - 'id'
    from public.security_policy as policy;
$$;

create function public.get_security_policy(p_actor_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
begin
    perform 1 from private.settings_audit_assert_actor(p_actor_id);
    return public.read_security_policy_for_enforcement();
end;
$$;

create function public.apply_security_policy(
    p_actor_id uuid,
    p_max_session_hours integer,
    p_idle_timeout_minutes integer,
    p_max_failed_attempts integer,
    p_lockout_minutes integer,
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
    v_policy public.security_policy%rowtype;
    v_existing public.settings_audit_mutations%rowtype;
    v_before jsonb;
    v_after jsonb;
    v_event_id uuid;
    v_response jsonb;
begin
    if p_max_session_hours is null
       or p_max_session_hours not between 1 and 24
       or p_idle_timeout_minutes is null
       or p_idle_timeout_minutes not between 5 and 60
       or p_max_failed_attempts is null
       or p_max_failed_attempts not between 3 and 10
       or p_lockout_minutes is null
       or p_lockout_minutes not between 5 and 30
       or p_expected_revision is null
       or p_expected_revision < 0
       or p_mutation_id is null
       or p_request_digest is null
       or p_request_digest !~ '^[0-9a-f]{64}$' then
        raise exception using
            errcode = '22023',
            message = 'invalid security policy request';
    end if;

    perform pg_catalog.pg_advisory_xact_lock(1163082545, 2);
    select * into v_actor
    from private.settings_audit_assert_actor(p_actor_id);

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

    select * into v_policy from public.security_policy for update;
    if p_expected_revision <> v_policy.revision then
        return pg_catalog.jsonb_build_object(
            'status', 'conflict', 'code', 'stale_revision'
        );
    end if;

    v_before := pg_catalog.to_jsonb(v_policy) - 'id' - 'revision';
    v_after := pg_catalog.jsonb_build_object(
        'max_session_hours', p_max_session_hours,
        'idle_timeout_minutes', p_idle_timeout_minutes,
        'max_failed_attempts', p_max_failed_attempts,
        'lockout_minutes', p_lockout_minutes
    );

    insert into public.settings_audit_mutations (
        actor_id, mutation_id, request_digest, expected_revision
    ) values (
        p_actor_id, p_mutation_id, p_request_digest, p_expected_revision
    );

    if v_before <> v_after then
        update public.security_policy
        set max_session_hours = p_max_session_hours,
            idle_timeout_minutes = p_idle_timeout_minutes,
            max_failed_attempts = p_max_failed_attempts,
            lockout_minutes = p_lockout_minutes,
            revision = revision + 1
        -- API connections load safeupdate, which rejects a bare UPDATE.
        where id
        returning * into v_policy;

        insert into public.settings_audit_events (
            actor_id, actor_name, actor_role, action_key, setting_key,
            before_value, after_value, mutation_id
        ) values (
            p_actor_id, v_actor.actor_name, v_actor.actor_role,
            'settings.changed', 'security.session_policy',
            v_before, v_after, p_mutation_id
        )
        returning id into v_event_id;
    end if;

    v_response := (pg_catalog.to_jsonb(v_policy) - 'id')
        || pg_catalog.jsonb_build_object(
            'status', 'ok',
            'changed', v_event_id is not null,
            'event_id', v_event_id
        );
    update public.settings_audit_mutations as mutation
    set response = v_response
    where mutation.actor_id = p_actor_id
      and mutation.mutation_id = p_mutation_id;
    return v_response;
end;
$$;

revoke all on function public.read_security_policy_for_enforcement()
    from public, anon, authenticated, service_role;
revoke all on function public.get_security_policy(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.apply_security_policy(
    uuid, integer, integer, integer, integer, bigint, uuid, text
) from public, anon, authenticated, service_role;
grant execute on function public.read_security_policy_for_enforcement()
    to service_role;
grant execute on function public.get_security_policy(uuid) to service_role;
grant execute on function public.apply_security_policy(
    uuid, integer, integer, integer, integer, bigint, uuid, text
) to service_role;

-- The idle timeout is now configurable, so Flask decides when a session is
-- inactive. The fixed 12-hour condition would drop that logout reason.
create or replace function public.close_portal_activity_session(
    p_login_id uuid,
    p_actor_id uuid,
    p_remote boolean,
    p_reason text
)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
    actor public.profiles%rowtype;
    target public.portal_activity%rowtype;
begin
    if p_remote is null
        or p_reason is null
        or p_reason not in (
            'manual_logout',
            'inactivity_timeout',
            'session_expired',
            'forced_logout',
            'unknown'
        )
        or (p_remote and p_reason <> 'forced_logout')
        or (not p_remote and p_reason = 'forced_logout')
    then
        return false;
    end if;

    select * into actor from public.profiles
    where id = p_actor_id and status = 'active';

    if not found or (p_remote and actor.role <> 'SuperAdmin') then
        return false;
    end if;

    update public.portal_activity as login
    set closed_at = clock_timestamp()
    where login.id = p_login_id and login.kind = 'session.login'
        and login.closed_at is null and login.occurred_at > now() - interval '30 days'
        and (
            (not p_remote and login.actor_id = p_actor_id)
            or (
                p_remote and login.actor_id <> p_actor_id
                and login.last_seen_at > now() - interval '12 hours'
                and exists (
                    select 1 from public.profiles as profile
                    where profile.id = login.actor_id and profile.status = 'active'
                        and profile.role in ('Admin', 'Teacher')
                )
            )
        )
    returning login.* into target;

    if not found then
        return false;
    end if;

    insert into public.portal_activity (
        kind,
        actor_id,
        actor_name,
        actor_role,
        target_id,
        target_name,
        login_event_id,
        logout_reason
    ) values (
        case when p_remote then 'session.revoked' else 'session.logout' end,
        actor.id,
        actor.username,
        actor.role,
        target.actor_id,
        target.actor_name,
        target.id,
        p_reason
    );
    return true;
end;
$$;
