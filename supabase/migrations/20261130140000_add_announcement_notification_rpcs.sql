create function public.get_announcement_unread_count(p_profile_id uuid)
returns integer
language sql
security definer
set search_path = ''
as $$
    select count(*)::integer
    from public.announcement_notifications as notification
    join public.announcements as announcement
        on announcement.id = notification.announcement_id
    join public.profiles as profile
        on profile.id = notification.profile_id
    where notification.profile_id = p_profile_id
        and notification.read_at is null
        and profile.status = 'active'
        and announcement.status = 'published'
        and (
            announcement.expires_at is null
            or announcement.expires_at > clock_timestamp()
        );
$$;

create function public.mark_announcement_read(
    p_announcement_id uuid,
    p_profile_id uuid
)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
    updated_notification_id uuid;
begin
    update public.announcement_notifications as notification
    set read_at = coalesce(notification.read_at, clock_timestamp())
    from public.announcements as announcement,
        public.profiles as profile
    where notification.announcement_id = p_announcement_id
        and notification.profile_id = p_profile_id
        and announcement.id = notification.announcement_id
        and announcement.status = 'published'
        and (
            announcement.expires_at is null
            or announcement.expires_at > clock_timestamp()
        )
        and profile.id = notification.profile_id
        and profile.status = 'active'
    returning notification.id into updated_notification_id;

    return found;
end;
$$;

revoke all on function public.get_announcement_unread_count(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.mark_announcement_read(uuid, uuid)
    from public, anon, authenticated, service_role;
grant execute on function public.get_announcement_unread_count(uuid) to service_role;
grant execute on function public.mark_announcement_read(uuid, uuid) to service_role;
