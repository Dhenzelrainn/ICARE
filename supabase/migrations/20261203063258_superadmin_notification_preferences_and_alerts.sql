create schema if not exists private;

create table public.superadmin_notification_preferences (
    profile_id uuid not null
        references public.profiles (id) on delete cascade,
    event_key text not null
        check (event_key = 'settings_audit_retention_changed'),
    enabled boolean not null default true,
    primary key (profile_id, event_key)
);

create table public.superadmin_notifications (
    id uuid primary key default gen_random_uuid(),
    recipient_profile_id uuid not null
        references public.profiles (id) on delete cascade,
    source_event_id uuid not null
        references public.settings_audit_events (id) on delete cascade,
    event_key text not null
        check (event_key = 'settings_audit_retention_changed'),
    summary text not null,
    created_at timestamptz not null default clock_timestamp(),
    effective_at timestamptz,
    read_at timestamptz,
    unique (source_event_id, recipient_profile_id)
);

create index superadmin_notifications_recipient_created_idx
    on public.superadmin_notifications (
        recipient_profile_id,
        created_at desc,
        id desc
    );

create index superadmin_notifications_unread_recipient_idx
    on public.superadmin_notifications (recipient_profile_id)
    where read_at is null;

alter table public.superadmin_notification_preferences
    enable row level security;
alter table public.superadmin_notifications
    enable row level security;

revoke all on table public.superadmin_notification_preferences
    from public, anon, authenticated, service_role;
revoke all on table public.superadmin_notifications
    from public, anon, authenticated, service_role;

create function private.ensure_superadmin_notification_preference(
    p_profile_id uuid
)
returns void
language plpgsql
security definer
set search_path = ''
as $function$
begin
    insert into public.superadmin_notification_preferences (
        profile_id,
        event_key
    )
    select profile.id, 'settings_audit_retention_changed'
    from public.profiles as profile
    where profile.id = p_profile_id
      and profile.role = 'SuperAdmin'
    on conflict (profile_id, event_key) do nothing;
end;
$function$;

create function private.provision_superadmin_notification_preference()
returns trigger
language plpgsql
security definer
set search_path = ''
as $function$
begin
    if new.role = 'SuperAdmin' then
        perform private.ensure_superadmin_notification_preference(new.id);
    end if;
    return new;
end;
$function$;

revoke all on function private.ensure_superadmin_notification_preference(uuid)
    from public, anon, authenticated, service_role;
revoke all on function private.provision_superadmin_notification_preference()
    from public, anon, authenticated, service_role;

create trigger profiles_provision_superadmin_notification_preference
    after insert or update of role
    on public.profiles
    for each row
    execute function private.provision_superadmin_notification_preference();

do $migration$
declare
    v_profile_id uuid;
begin
    for v_profile_id in
        select profile.id
        from public.profiles as profile
        where profile.role = 'SuperAdmin'
        order by profile.id
    loop
        perform private.ensure_superadmin_notification_preference(v_profile_id);
    end loop;
end;
$migration$;
