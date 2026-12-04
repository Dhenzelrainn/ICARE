create or replace function public.send_direct_message(
    p_sender_id uuid,
    p_recipient_id uuid,
    p_client_message_id uuid,
    p_body text
)
returns setof public.direct_messages
language plpgsql
security invoker
set search_path = ''
as $function$
declare
    v_existing public.direct_messages%rowtype;
    v_message public.direct_messages%rowtype;
    v_conversation_id uuid;
    v_participant_a_id uuid;
    v_participant_b_id uuid;
begin
    perform pg_catalog.pg_advisory_xact_lock(
        pg_catalog.hashtextextended(
            'icare:direct-message-event-order:'
                || least(p_sender_id, p_recipient_id)::text,
            0
        )
    );
    perform pg_catalog.pg_advisory_xact_lock(
        pg_catalog.hashtextextended(
            'icare:direct-message-event-order:'
                || greatest(p_sender_id, p_recipient_id)::text,
            0
        )
    );

    perform pg_catalog.pg_advisory_xact_lock(
        pg_catalog.hashtextextended(
            'icare:direct-message-idempotency:'
                || p_sender_id::text
                || ':'
                || p_client_message_id::text,
            0
        )
    );

    select message.*
    into v_existing
    from public.direct_messages as message
    where message.sender_id = p_sender_id
        and message.client_message_id = p_client_message_id;

    if found then
        select conversation.participant_a_id, conversation.participant_b_id
        into v_participant_a_id, v_participant_b_id
        from public.direct_conversations as conversation
        where conversation.id = v_existing.conversation_id;

        if v_existing.body is distinct from p_body
            or (
                case
                    when v_participant_a_id = p_sender_id
                        then v_participant_b_id
                    else v_participant_a_id
                end
            ) is distinct from p_recipient_id
        then
            raise exception using
                errcode = '23505',
                message = 'Client message ID was reused with a different payload';
        end if;

        return next v_existing;
        return;
    end if;

    insert into public.direct_conversations (
        participant_a_id,
        participant_b_id
    )
    values (
        least(p_sender_id, p_recipient_id),
        greatest(p_sender_id, p_recipient_id)
    )
    on conflict (participant_a_id, participant_b_id) do nothing;

    perform pg_catalog.pg_advisory_xact_lock(
        pg_catalog.hashtextextended(
            'icare:direct-message-pair:'
                || least(p_sender_id, p_recipient_id)::text
                || ':'
                || greatest(p_sender_id, p_recipient_id)::text,
            0
        )
    );

    insert into public.direct_conversations (
        participant_a_id,
        participant_b_id
    )
    values (
        least(p_sender_id, p_recipient_id),
        greatest(p_sender_id, p_recipient_id)
    )
    on conflict (participant_a_id, participant_b_id) do nothing;

    select conversation.id
    into v_conversation_id
    from public.direct_conversations as conversation
    where conversation.participant_a_id =
            least(p_sender_id, p_recipient_id)
        and conversation.participant_b_id =
            greatest(p_sender_id, p_recipient_id);

    insert into public.direct_messages (
        conversation_id,
        sender_id,
        client_message_id,
        message_type,
        body
    )
    values (
        v_conversation_id,
        p_sender_id,
        p_client_message_id,
        'text',
        p_body
    )
    returning * into v_message;

    return next v_message;
end;
$function$;

revoke all on function public.send_direct_message(uuid, uuid, uuid, text)
    from public, anon, authenticated, service_role;
grant execute on function public.send_direct_message(uuid, uuid, uuid, text)
    to service_role;

create function public.list_superadmin_message_events(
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
        or p_after_sent_at is null
        or p_after_message_id is null
        or p_limit is null
        or p_limit < 1
        or p_limit > 100
    then
        raise exception using
            errcode = '22023',
            message = 'Invalid message event cursor';
    end if;

    if not public.is_active_superadmin_message_reader(p_profile_id) then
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
