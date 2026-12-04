-- Editable retention for resolved Admin and Teacher Help & Feedback reports.
-- Reports from Student (shared Student/Parent) accounts, and any other role,
-- keep the fixed 180 days.
create table public.help_feedback_retention (
    id boolean primary key default true check (id),
    active_days integer not null default 180
        check (active_days between 90 and 365),
    pending_days integer check (pending_days between 90 and 365),
    pending_effective_at timestamptz,
    revision bigint not null default 0 check (revision >= 0),
    check ((pending_days is null) = (pending_effective_at is null))
);

alter table public.help_feedback_retention enable row level security;
revoke all on table public.help_feedback_retention
    from public, anon, authenticated, service_role;
insert into public.help_feedback_retention default values;

alter table public.settings_audit_events
    drop constraint settings_audit_events_setting_key_check;
alter table public.settings_audit_events
    add constraint settings_audit_events_setting_key_check
    check (setting_key in (
        'settings_audit.retention_days',
        'security.session_policy',
        'operations.maintenance_window',
        'operations.privacy_notice',
        'retention.help_feedback'
    ));

-- A due pending period counts as active, with the next revision, so no job has
-- to run for it to take effect.
create function private.help_feedback_retention_at(p_at timestamptz)
returns table (
    active_days integer,
    pending_days integer,
    pending_effective_at timestamptz,
    revision bigint
)
language sql
stable
security definer
set search_path = ''
as $$
    select
        case when due.is_due then policy.pending_days else policy.active_days end,
        case when due.is_due then null else policy.pending_days end,
        case when due.is_due then null else policy.pending_effective_at end,
        policy.revision + case when due.is_due then 1 else 0 end
    from public.help_feedback_retention as policy
    cross join lateral (
        select policy.pending_days is not null
            and policy.pending_effective_at <= p_at as is_due
    ) as due;
$$;

-- The one expiry rule shared by reads and cleanup.
create function private.help_feedback_report_expired(
    p_status text,
    p_resolved_at timestamptz,
    p_reporter_id uuid,
    p_at timestamptz
)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
    select p_status = 'resolved'
        and p_resolved_at <= p_at - pg_catalog.make_interval(days => case
            when exists (
                select 1 from public.profiles as profile
                where profile.id = p_reporter_id
                    and profile.role in ('Admin', 'Teacher')
            ) then (
                select policy.active_days
                from private.help_feedback_retention_at(p_at) as policy
            )
            else 180
        end);
$$;

-- shortcut: the rule runs per row; move to a set-based join if reports reach
-- many thousands.
create view public.visible_help_feedback_reports
with (security_invoker = true)
as
select report.*
from public.help_feedback_reports as report
where not private.help_feedback_report_expired(
    report.status,
    report.resolved_at,
    report.reporter_id,
    pg_catalog.statement_timestamp()
);

revoke all on table public.visible_help_feedback_reports
    from public, anon, authenticated, service_role;
grant select, update on table public.visible_help_feedback_reports
    to service_role;

-- Reports that a change would newly expire, compared at the same moment.
create function private.help_feedback_retention_impact(
    p_baseline_days integer,
    p_requested_days integer,
    p_at timestamptz
)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
    select pg_catalog.jsonb_build_object(
        'affected_count', pg_catalog.count(*),
        'affected_digest', pg_catalog.encode(extensions.digest(
            coalesce(
                pg_catalog.string_agg(report.id::text, ',' order by report.id),
                ''
            )::bytea,
            'sha256'
        ), 'hex')
    )
    from public.help_feedback_reports as report
    join public.profiles as profile on profile.id = report.reporter_id
    where report.status = 'resolved'
        and profile.role in ('Admin', 'Teacher')
        and report.resolved_at
            <= p_at - pg_catalog.make_interval(days => p_requested_days)
        and report.resolved_at
            > p_at - pg_catalog.make_interval(days => p_baseline_days);
$$;

create function public.get_help_feedback_retention(p_actor_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
begin
    perform 1 from private.settings_audit_assert_actor(p_actor_id);
    return (
        select pg_catalog.to_jsonb(policy)
        from private.help_feedback_retention_at(
            pg_catalog.clock_timestamp()
        ) as policy
    );
end;
$$;

create function public.preview_help_feedback_retention(
    p_actor_id uuid,
    p_retention_days numeric
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_now timestamptz;
    v_policy record;
    v_effective_at timestamptz;
    v_baseline_days integer;
begin
    if p_retention_days is null
       or p_retention_days <> pg_catalog.trunc(p_retention_days)
       or p_retention_days not between 90 and 365 then
        raise exception using
            errcode = '22023',
            message = 'retention days must be a whole number from 90 through 365';
    end if;

    perform pg_catalog.pg_advisory_xact_lock(1163082545, 5);
    perform 1 from private.settings_audit_assert_actor(p_actor_id);
    v_now := pg_catalog.clock_timestamp();
    select * into v_policy from private.help_feedback_retention_at(v_now);

    v_effective_at := case
        when p_retention_days < v_policy.active_days
            then v_now + interval '7 days'
        else v_now
    end;
    v_baseline_days := case
        when v_policy.pending_effective_at <= v_effective_at
            then v_policy.pending_days
        else v_policy.active_days
    end;

    return pg_catalog.jsonb_build_object(
        'actor_id', p_actor_id,
        'dataset', 'help_feedback',
        'current_days', v_policy.active_days,
        'requested_days', p_retention_days::integer,
        'revision', v_policy.revision,
        'effective_at', v_effective_at,
        'previewed_at', v_now
    ) || private.help_feedback_retention_impact(
        v_baseline_days, p_retention_days::integer, v_effective_at
    );
end;
$$;

create function public.apply_help_feedback_retention(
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
    v_actor record;
    v_existing public.settings_audit_mutations%rowtype;
    v_policy public.help_feedback_retention%rowtype;
    v_now timestamptz;
    v_days integer;
    v_effective_at timestamptz;
    v_impact jsonb;
    v_changed boolean;
    v_before jsonb;
    v_after jsonb;
    v_event_id uuid;
    v_response jsonb;
begin
    if p_retention_days is null
       or p_retention_days <> pg_catalog.trunc(p_retention_days)
       or p_retention_days not between 90 and 365
       or p_expected_revision is null
       or p_expected_revision < 0
       or p_mutation_id is null
       or p_request_digest is null
       or p_request_digest !~ '^[0-9a-f]{64}$' then
        raise exception using
            errcode = '22023',
            message = 'invalid retention mutation request';
    end if;
    v_days := p_retention_days::integer;

    perform pg_catalog.pg_advisory_xact_lock(1163082545, 5);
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

    v_now := pg_catalog.clock_timestamp();
    update public.help_feedback_retention
    set active_days = pending_days,
        pending_days = null,
        pending_effective_at = null,
        revision = revision + 1
    where id and pending_effective_at <= v_now;
    select * into v_policy from public.help_feedback_retention for update;

    if p_expected_revision <> v_policy.revision then
        return pg_catalog.jsonb_build_object(
            'status', 'conflict', 'code', 'stale_revision'
        );
    end if;

    v_effective_at := case
        when v_days < v_policy.active_days then v_now + interval '7 days'
        else v_now
    end;
    v_impact := private.help_feedback_retention_impact(
        case
            when v_policy.pending_effective_at <= v_effective_at
                then v_policy.pending_days
            else v_policy.active_days
        end,
        v_days,
        v_effective_at
    );

    -- Every comparison is null-safe: a missing claim must count as stale.
    if (p_preview_claims ->> 'actor_id') is distinct from p_actor_id::text
       or (p_preview_claims ->> 'dataset') is distinct from 'help_feedback'
       or (p_preview_claims ->> 'requested_days') is distinct from v_days::text
       or (p_preview_claims ->> 'revision')
            is distinct from v_policy.revision::text
       or (p_preview_claims ->> 'affected_count')
            is distinct from (v_impact ->> 'affected_count')
       or (p_preview_claims ->> 'affected_digest')
            is distinct from (v_impact ->> 'affected_digest')
       or ((p_preview_claims ->> 'previewed_at')::timestamptz
            between v_now - interval '5 minutes' and v_now) is not true then
        return pg_catalog.jsonb_build_object(
            'status', 'conflict', 'code', 'stale_preview'
        );
    end if;

    insert into public.settings_audit_mutations (
        actor_id, mutation_id, request_digest, expected_revision
    ) values (
        p_actor_id, p_mutation_id, p_request_digest, p_expected_revision
    );

    -- Asking again for the scheduled period must not restart its seven days.
    v_changed := v_days is distinct from
        coalesce(v_policy.pending_days, v_policy.active_days);

    if v_changed then
        v_before := pg_catalog.to_jsonb(v_policy) - 'id';
        update public.help_feedback_retention
        set active_days = case
                when v_days >= active_days then v_days else active_days
            end,
            pending_days = case when v_days < active_days then v_days end,
            pending_effective_at = case
                when v_days < active_days then v_now + interval '7 days'
            end,
            revision = revision + 1
        -- API connections load safeupdate, which rejects a bare UPDATE.
        where id
        returning * into v_policy;
        v_after := pg_catalog.to_jsonb(v_policy) - 'id';

        insert into public.settings_audit_events (
            actor_id, actor_name, actor_role, action_key, setting_key,
            before_value, after_value, mutation_id
        ) values (
            p_actor_id, v_actor.actor_name, v_actor.actor_role,
            'settings.changed', 'retention.help_feedback',
            v_before, v_after, p_mutation_id
        )
        returning id into v_event_id;
    end if;

    v_response := (pg_catalog.to_jsonb(v_policy) - 'id')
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

-- The existing daily cron job keeps calling this name.
create or replace function public.delete_expired_help_feedback_reports()
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_now timestamptz;
    v_deleted_count bigint;
begin
    perform pg_catalog.pg_advisory_xact_lock(1163082545, 5);
    v_now := pg_catalog.clock_timestamp();
    delete from public.help_feedback_reports as report
    where private.help_feedback_report_expired(
        report.status, report.resolved_at, report.reporter_id, v_now
    );
    get diagnostics v_deleted_count = row_count;
    return v_deleted_count;
end;
$$;

revoke all on function private.help_feedback_retention_at(timestamptz)
    from public, anon, authenticated, service_role;
revoke all on function private.help_feedback_report_expired(
    text, timestamptz, uuid, timestamptz
) from public, anon, authenticated, service_role;
revoke all on function private.help_feedback_retention_impact(
    integer, integer, timestamptz
) from public, anon, authenticated, service_role;
-- The invoker view evaluates the rule as service_role.
grant execute on function private.help_feedback_report_expired(
    text, timestamptz, uuid, timestamptz
) to service_role;

revoke all on function public.get_help_feedback_retention(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.preview_help_feedback_retention(uuid, numeric)
    from public, anon, authenticated, service_role;
revoke all on function public.apply_help_feedback_retention(
    uuid, numeric, bigint, uuid, text, jsonb
) from public, anon, authenticated, service_role;
grant execute on function public.get_help_feedback_retention(uuid)
    to service_role;
grant execute on function public.preview_help_feedback_retention(uuid, numeric)
    to service_role;
grant execute on function public.apply_help_feedback_retention(
    uuid, numeric, bigint, uuid, text, jsonb
) to service_role;
