create index direct_messages_sent_at_idx
    on public.direct_messages (sent_at, id);

create function public.send_direct_message(
    p_sender_id uuid,
    p_recipient_id uuid,
    p_client_message_id uuid,
    p_body text
)
returns setof public.direct_messages
language plpgsql
set search_path = ''
as $$
declare
    v_existing public.direct_messages%rowtype;
    v_message public.direct_messages%rowtype;
    v_conversation_id uuid;
    v_participant_a_id uuid;
    v_participant_b_id uuid;
begin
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
$$;

revoke all on function public.send_direct_message(uuid, uuid, uuid, text)
    from public, anon, authenticated, service_role;
grant execute on function public.send_direct_message(uuid, uuid, uuid, text)
    to service_role;

create function public.delete_expired_direct_messages(
    p_as_of timestamptz default pg_catalog.clock_timestamp()
)
returns bigint
language plpgsql
set search_path = ''
as $$
declare
    v_deleted_total bigint := 0;
    v_batch_deleted integer;
    v_conversation record;
begin
    if p_as_of is null then
        raise exception using
            errcode = '22004',
            message = 'Retention cutoff time cannot be null';
    end if;

    loop
        with expired_batch as (
            select message.id
            from public.direct_messages as message
            where message.sent_at <= p_as_of - interval '365 days'
            order by message.sent_at, message.id
            limit 1000
            for update skip locked
        ),
        deleted_messages as (
            delete from public.direct_messages as message
            using expired_batch
            where message.id = expired_batch.id
            returning message.id
        )
        select count(*)::integer
        into v_batch_deleted
        from deleted_messages;

        v_deleted_total := v_deleted_total + v_batch_deleted;
        exit when v_batch_deleted < 1000;
    end loop;

    for v_conversation in
        select conversation.id,
            conversation.participant_a_id,
            conversation.participant_b_id
        from public.direct_conversations as conversation
        where conversation.created_at <= p_as_of - interval '365 days'
            and not exists (
                select 1
                from public.direct_messages as message
                where message.conversation_id = conversation.id
            )
        order by conversation.id
    loop
        perform pg_catalog.pg_advisory_xact_lock(
            pg_catalog.hashtextextended(
                'icare:direct-message-pair:'
                    || v_conversation.participant_a_id::text
                    || ':'
                    || v_conversation.participant_b_id::text,
                0
            )
        );

        delete from public.direct_conversations as conversation
        where conversation.id = v_conversation.id
            and conversation.created_at <= p_as_of - interval '365 days'
            and not exists (
                select 1
                from public.direct_messages as message
                where message.conversation_id = conversation.id
            );
    end loop;

    return v_deleted_total;
end;
$$;

revoke all on function public.delete_expired_direct_messages(timestamptz)
    from public, anon, authenticated, service_role;

create extension if not exists pg_cron;
select cron.schedule(
    'icare-superadmin-message-retention',
    '53 3 * * *',
    $$select public.delete_expired_direct_messages()$$
);
