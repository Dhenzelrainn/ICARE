alter table public.portal_activity
    add column logout_reason text;

update public.portal_activity
set logout_reason = 'unknown'
where kind <> 'session.login';

alter table public.portal_activity
    add constraint portal_activity_logout_reason_check
    check (
        (kind = 'session.login' and logout_reason is null)
        or (
            kind in ('session.logout', 'session.revoked')
            and logout_reason is not null
            and logout_reason in (
                'manual_logout',
                'inactivity_timeout',
                'session_expired',
                'forced_logout',
                'unknown'
            )
        )
    );

drop function public.close_portal_activity_session(uuid, uuid, boolean);

create function public.close_portal_activity_session(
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
            (
                not p_remote
                and login.actor_id = p_actor_id
                and (
                    p_reason <> 'inactivity_timeout'
                    or login.last_seen_at <= now() - interval '12 hours'
                )
            )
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

revoke all on function public.close_portal_activity_session(uuid, uuid, boolean, text)
    from public, anon, authenticated, service_role;
grant execute on function public.close_portal_activity_session(uuid, uuid, boolean, text)
    to service_role;
