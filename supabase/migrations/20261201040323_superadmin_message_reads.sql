grant usage on schema private to service_role;

create function private.is_active_superadmin_message_reader(
    p_profile_id uuid
)
returns boolean
language sql
stable
security definer
set search_path = ''
as $function$
    select exists (
        select 1
        from public.profiles as profile
        where profile.id = p_profile_id
            and profile.role = 'SuperAdmin'
            and profile.status = 'active'
    );
$function$;

revoke all on function private.is_active_superadmin_message_reader(uuid)
    from public, anon, authenticated, service_role;
grant execute on function private.is_active_superadmin_message_reader(uuid)
    to service_role;

create function public.is_active_superadmin_message_reader(
    p_profile_id uuid
)
returns boolean
language sql
stable
security invoker
set search_path = ''
as $function$
    select private.is_active_superadmin_message_reader(p_profile_id);
$function$;

revoke all on function public.is_active_superadmin_message_reader(uuid)
    from public, anon, authenticated, service_role;
grant execute on function public.is_active_superadmin_message_reader(uuid)
    to service_role;

create function private.list_superadmin_message_recipients(
    p_profile_id uuid,
    p_search text,
    p_cursor integer,
    p_limit integer
)
returns table (
    id uuid,
    username text,
    role text,
    status text
)
language plpgsql
stable
security definer
set search_path = ''
as $function$
begin
    if p_profile_id is null
        or p_search is null
        or pg_catalog.char_length(p_search) > 100
        or p_cursor is null
        or p_cursor < 0
        or p_cursor > 100000
        or p_limit is null
        or p_limit < 1
        or p_limit > 100
    then
        raise exception using
            errcode = '22023',
            message = 'Invalid message recipient query';
    end if;

    return query
    select profile.id,
        profile.username,
        profile.role,
        profile.status
    from public.profiles as profile
    where profile.id <> p_profile_id
        and exists (
            select 1
            from public.profiles as current_profile
            where current_profile.id = p_profile_id
                and current_profile.role = 'SuperAdmin'
                and current_profile.status = 'active'
        )
        and (
            p_search = ''
            or pg_catalog.strpos(
                pg_catalog.lower(profile.username),
                pg_catalog.lower(p_search)
            ) > 0
        )
    order by pg_catalog.lower(profile.username), profile.id
    offset p_cursor
    limit p_limit + 1;
end;
$function$;

revoke all on function private.list_superadmin_message_recipients(
    uuid, text, integer, integer
) from public, anon, authenticated, service_role;
grant execute on function private.list_superadmin_message_recipients(
    uuid, text, integer, integer
) to service_role;

create function public.list_superadmin_message_recipients(
    p_profile_id uuid,
    p_search text,
    p_cursor integer,
    p_limit integer
)
returns table (
    id uuid,
    username text,
    role text,
    status text
)
language sql
stable
security invoker
set search_path = ''
as $function$
    select *
    from private.list_superadmin_message_recipients(
        p_profile_id, p_search, p_cursor, p_limit
    );
$function$;

revoke all on function public.list_superadmin_message_recipients(
    uuid, text, integer, integer
) from public, anon, authenticated, service_role;
grant execute on function public.list_superadmin_message_recipients(
    uuid, text, integer, integer
) to service_role;

create function private.list_superadmin_message_conversations(
    p_profile_id uuid,
    p_folder text,
    p_search text,
    p_cursor integer,
    p_limit integer
)
returns table (
    conversation_id uuid,
    created_at timestamptz,
    last_activity_at timestamptz,
    recipient jsonb,
    last_message jsonb
)
language plpgsql
stable
security definer
set search_path = ''
as $function$
begin
    if p_profile_id is null
        or p_folder is null
        or p_folder not in ('inbox', 'archive')
        or p_search is null
        or pg_catalog.char_length(p_search) > 100
        or p_cursor is null
        or p_cursor < 0
        or p_cursor > 100000
        or p_limit is null
        or p_limit < 1
        or p_limit > 100
    then
        raise exception using
            errcode = '22023',
            message = 'Invalid message conversation query';
    end if;

    return query
    select conversation.id,
        conversation.created_at,
        coalesce(
            latest_message.sent_at,
            conversation.created_at
        ) as last_activity_at,
        pg_catalog.jsonb_build_object(
            'id', recipient_profile.id,
            'username', recipient_profile.username,
            'role', recipient_profile.role,
            'status', recipient_profile.status
        ) as recipient,
        case
            when latest_message.id is null then null::jsonb
            else pg_catalog.jsonb_build_object(
                'id', latest_message.id,
                'conversation_id', latest_message.conversation_id,
                'sender_id', latest_message.sender_id,
                'type', latest_message.message_type,
                'text', latest_message.body,
                'sent_at', latest_message.sent_at,
                'delivered_at', latest_message.delivered_at,
                'seen_at', latest_message.seen_at
            )
        end as last_message
    from public.direct_conversation_members as membership
    join public.direct_conversations as conversation
        on conversation.id = membership.conversation_id
    join public.profiles as recipient_profile
        on recipient_profile.id = case
            when conversation.participant_a_id = p_profile_id
                then conversation.participant_b_id
            else conversation.participant_a_id
        end
    left join lateral (
        select message.id,
            message.conversation_id,
            message.sender_id,
            message.message_type,
            message.body,
            message.sent_at,
            message.delivered_at,
            message.seen_at
        from public.direct_messages as message
        where message.conversation_id = conversation.id
            and message.sent_at > pg_catalog.now() - interval '365 days'
        order by message.sent_at desc, message.id desc
        limit 1
    ) as latest_message on true
    where membership.profile_id = p_profile_id
        and exists (
            select 1
            from public.profiles as current_profile
            where current_profile.id = p_profile_id
                and current_profile.role = 'SuperAdmin'
                and current_profile.status = 'active'
        )
        and (
            (p_folder = 'inbox' and membership.archived_at is null)
            or (p_folder = 'archive' and membership.archived_at is not null)
        )
        and (
            latest_message.id is not null
            or conversation.created_at >
                pg_catalog.now() - interval '365 days'
        )
        and (
            p_search = ''
            or pg_catalog.strpos(
                pg_catalog.lower(recipient_profile.username),
                pg_catalog.lower(p_search)
            ) > 0
        )
    order by coalesce(
            latest_message.sent_at,
            conversation.created_at
        ) desc,
        conversation.id desc
    offset p_cursor
    limit p_limit + 1;
end;
$function$;

revoke all on function private.list_superadmin_message_conversations(
    uuid, text, text, integer, integer
) from public, anon, authenticated, service_role;
grant execute on function private.list_superadmin_message_conversations(
    uuid, text, text, integer, integer
) to service_role;

create function public.list_superadmin_message_conversations(
    p_profile_id uuid,
    p_folder text,
    p_search text,
    p_cursor integer,
    p_limit integer
)
returns table (
    conversation_id uuid,
    created_at timestamptz,
    last_activity_at timestamptz,
    recipient jsonb,
    last_message jsonb
)
language sql
stable
security invoker
set search_path = ''
as $function$
    select *
    from private.list_superadmin_message_conversations(
        p_profile_id, p_folder, p_search, p_cursor, p_limit
    );
$function$;

revoke all on function public.list_superadmin_message_conversations(
    uuid, text, text, integer, integer
) from public, anon, authenticated, service_role;
grant execute on function public.list_superadmin_message_conversations(
    uuid, text, text, integer, integer
) to service_role;
