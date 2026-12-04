create table public.portal_activity (
    id uuid primary key default gen_random_uuid(),
    kind text not null check (kind in ('session.login', 'session.logout', 'session.revoked')),
    occurred_at timestamptz not null default clock_timestamp(),
    actor_id uuid not null,
    actor_name text not null,
    actor_role text not null check (actor_role in ('SuperAdmin', 'Admin', 'Teacher', 'Student')),
    target_id uuid,
    target_name text,
    login_event_id uuid,
    ip_address inet,
    browser text,
    device text,
    last_seen_at timestamptz,
    closed_at timestamptz,
    check (
        (kind = 'session.login' and last_seen_at is not null and login_event_id is null)
        or (kind <> 'session.login' and last_seen_at is null and closed_at is null
            and login_event_id is not null and ip_address is null and browser is null and device is null)
    )
);

create index portal_activity_occurred_at_idx on public.portal_activity (occurred_at desc, id desc);
alter table public.portal_activity enable row level security;
revoke all on public.portal_activity from public, anon, authenticated, service_role;
grant select, insert on public.portal_activity to service_role;

create function public.touch_portal_activity_session(p_login_id uuid, p_user_id uuid)
returns boolean
language sql
security definer
set search_path = ''
as $$
    with touched as (
        update public.portal_activity
        set last_seen_at = clock_timestamp()
        where id = p_login_id and actor_id = p_user_id and kind = 'session.login'
            and closed_at is null
            and occurred_at > now() - interval '30 days'
            and last_seen_at > now() - interval '12 hours'
        returning id
    )
    select exists (select 1 from touched);
$$;

create function public.close_portal_activity_session(
    p_login_id uuid, p_actor_id uuid, p_remote boolean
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
        kind, actor_id, actor_name, actor_role, target_id, target_name, login_event_id
    ) values (
        case when p_remote then 'session.revoked' else 'session.logout' end,
        actor.id, actor.username, actor.role,
        target.actor_id, target.actor_name, target.id
    );
    return true;
end;
$$;

revoke all on function public.touch_portal_activity_session(uuid, uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.close_portal_activity_session(uuid, uuid, boolean)
    from public, anon, authenticated, service_role;
grant execute on function public.touch_portal_activity_session(uuid, uuid) to service_role;
grant execute on function public.close_portal_activity_session(uuid, uuid, boolean) to service_role;

create extension if not exists pg_cron;
select cron.schedule(
    'icare-portal-activity-retention',
    '37 * * * *',
    $$delete from public.portal_activity where occurred_at <= now() - interval '30 days'$$
);
