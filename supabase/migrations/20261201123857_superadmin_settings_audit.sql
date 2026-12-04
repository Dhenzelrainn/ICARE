create table public.app_settings (
    setting_key text primary key
        check (setting_key = 'settings_audit.retention_days'),
    active_days integer not null
        check (active_days between 180 and 1095),
    pending_days integer
        check (pending_days between 180 and 1095),
    pending_effective_at timestamptz,
    revision bigint not null default 0
        check (revision >= 0),
    pending_activation_revision bigint,
    check (
        (pending_days is null
            and pending_effective_at is null
            and pending_activation_revision is null)
        or
        (pending_days is not null
            and pending_effective_at is not null
            and pending_activation_revision = revision + 1)
    )
);

create table public.settings_audit_mutations (
    actor_id uuid not null,
    mutation_id uuid not null,
    request_digest text not null
        check (request_digest ~ '^[0-9a-f]{64}$'),
    retention_days integer not null
        check (retention_days between 180 and 1095),
    expected_revision bigint not null
        check (expected_revision >= 0),
    preview_digest text
        check (preview_digest is null or preview_digest ~ '^[0-9a-f]{64}$'),
    previewed_at timestamptz,
    response jsonb,
    created_at timestamptz not null default clock_timestamp(),
    primary key (actor_id, mutation_id),
    check ((preview_digest is null) = (previewed_at is null))
);

create table public.settings_audit_events (
    id uuid primary key default gen_random_uuid(),
    occurred_at timestamptz not null default clock_timestamp(),
    actor_id uuid not null,
    actor_name text not null,
    actor_role text not null check (actor_role = 'SuperAdmin'),
    action_key text not null check (action_key = 'settings.changed'),
    setting_key text not null
        check (setting_key = 'settings_audit.retention_days'),
    before_value jsonb not null
        check (jsonb_typeof(before_value) = 'object'),
    after_value jsonb not null
        check (jsonb_typeof(after_value) = 'object'),
    mutation_id uuid not null,
    unique (actor_id, mutation_id),
    foreign key (actor_id, mutation_id)
        references public.settings_audit_mutations (actor_id, mutation_id)
        on delete restrict
);

create table public.settings_audit_investigation_holds (
    event_id uuid not null
        references public.settings_audit_events (id) on delete cascade,
    investigation_id uuid not null,
    created_at timestamptz not null default clock_timestamp(),
    released_at timestamptz,
    primary key (event_id, investigation_id),
    check (released_at is null or released_at >= created_at)
);

create table public.settings_audit_cleanup_runs (
    id bigint generated always as identity primary key,
    run_at timestamptz not null,
    retention_days integer not null
        check (retention_days between 180 and 1095),
    policy_revision bigint not null
        check (policy_revision >= 0),
    cutoff_at timestamptz not null,
    deleted_count bigint not null
        check (deleted_count >= 0),
    held_candidate_count bigint not null
        check (held_candidate_count >= 0)
);

create index settings_audit_events_occurred_at_idx
    on public.settings_audit_events (occurred_at desc, id desc);
create index settings_audit_holds_active_event_idx
    on public.settings_audit_investigation_holds (event_id)
    where released_at is null;
create index settings_audit_cleanup_runs_run_at_idx
    on public.settings_audit_cleanup_runs (run_at desc, id desc);

alter table public.app_settings enable row level security;
alter table public.settings_audit_mutations enable row level security;
alter table public.settings_audit_events enable row level security;
alter table public.settings_audit_investigation_holds enable row level security;
alter table public.settings_audit_cleanup_runs enable row level security;

revoke all on table public.app_settings
    from public, anon, authenticated, service_role;
revoke all on table public.settings_audit_mutations
    from public, anon, authenticated, service_role;
revoke all on table public.settings_audit_events
    from public, anon, authenticated, service_role;
revoke all on table public.settings_audit_investigation_holds
    from public, anon, authenticated, service_role;
revoke all on table public.settings_audit_cleanup_runs
    from public, anon, authenticated, service_role;
revoke all on sequence public.settings_audit_cleanup_runs_id_seq
    from public, anon, authenticated, service_role;

insert into public.app_settings (
    setting_key, active_days, revision
) values (
    'settings_audit.retention_days', 365, 0
);
