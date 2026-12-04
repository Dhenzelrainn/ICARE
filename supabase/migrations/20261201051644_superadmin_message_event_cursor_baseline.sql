create or replace function public.list_superadmin_message_events(
    p_profile_id uuid,
    p_after_sent_at timestamptz,
    p_after_message_id uuid,
    p_limit integer
)
returns table (
    message_id uuid,
    conversation_id uuid,
    sent_at timestamptz
)
language plpgsql
stable
security invoker
set search_path = ''
as $function$
begin
    if p_profile_id is null
        or p_limit is null
        or p_limit < 1
        or p_limit > 100
        or ((p_after_sent_at is null) <> (p_after_message_id is null))
    then
        raise exception using
            errcode = '22023',
            message = 'Invalid message event cursor';
    end if;

    if not public.is_active_superadmin_message_reader(p_profile_id) then
        return;
    end if;

    if p_after_sent_at is null then
        return query
        select message.id,
            message.conversation_id,
            message.sent_at
        from public.direct_conversation_members as membership
        join public.direct_messages as message
            on message.conversation_id = membership.conversation_id
        where membership.profile_id = p_profile_id
            and message.sent_at > pg_catalog.now() - interval '365 days'
        order by message.sent_at desc, message.id desc
        limit 1;
        return;
    end if;

    return query
    select message.id,
        message.conversation_id,
        message.sent_at
    from public.direct_conversation_members as membership
    join public.direct_messages as message
        on message.conversation_id = membership.conversation_id
    where membership.profile_id = p_profile_id
        and message.sent_at > pg_catalog.now() - interval '365 days'
        and (message.sent_at, message.id) >
            (p_after_sent_at, p_after_message_id)
    order by message.sent_at, message.id
    limit p_limit + 1;
end;
$function$;

revoke all on function public.list_superadmin_message_events(
    uuid, timestamptz, uuid, integer
) from public, anon, authenticated, service_role;
grant execute on function public.list_superadmin_message_events(
    uuid, timestamptz, uuid, integer
) to service_role;
