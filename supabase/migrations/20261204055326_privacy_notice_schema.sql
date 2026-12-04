-- One mutable draft and append-only published versions. No notice is seeded.
create table public.privacy_notice_versions (
    version integer primary key check (version > 0),
    body text not null
        check (char_length(body) <= 20000 and body ~ '\S'),
    published_at timestamptz not null default clock_timestamp(),
    published_by uuid not null
);

create table public.privacy_notice (
    id boolean primary key default true check (id),
    draft_body text
        check (char_length(draft_body) <= 20000 and draft_body ~ '\S'),
    current_version integer
        references public.privacy_notice_versions (version),
    revision bigint not null default 0 check (revision >= 0)
);

alter table public.privacy_notice_versions enable row level security;
alter table public.privacy_notice enable row level security;
revoke all on table public.privacy_notice_versions
    from public, anon, authenticated, service_role;
revoke all on table public.privacy_notice
    from public, anon, authenticated, service_role;
insert into public.privacy_notice default values;

create function private.refuse_privacy_notice_version_change()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    raise exception using
        errcode = '55000',
        message = 'published privacy notice versions are immutable';
end;
$$;

create trigger privacy_notice_versions_are_immutable
before update or delete on public.privacy_notice_versions
for each row execute function private.refuse_privacy_notice_version_change();

alter table public.settings_audit_events
    drop constraint settings_audit_events_setting_key_check;
alter table public.settings_audit_events
    add constraint settings_audit_events_setting_key_check
    check (setting_key in (
        'settings_audit.retention_days',
        'security.session_policy',
        'operations.maintenance_window',
        'operations.privacy_notice'
    ));
