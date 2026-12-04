create table public.direct_conversations (
    id uuid primary key default gen_random_uuid(),
    participant_a_id uuid not null
        references public.profiles (id) on delete restrict,
    participant_b_id uuid not null
        references public.profiles (id) on delete restrict,
    created_at timestamptz not null default clock_timestamp(),
    constraint direct_conversations_participant_order_check
        check (participant_a_id < participant_b_id),
    constraint direct_conversations_participant_pair_unique
        unique (participant_a_id, participant_b_id)
);

create table public.direct_conversation_members (
    conversation_id uuid not null
        references public.direct_conversations (id) on delete cascade,
    profile_id uuid not null
        references public.profiles (id) on delete restrict,
    archived_at timestamptz,
    created_at timestamptz not null default clock_timestamp(),
    constraint direct_conversation_members_pkey
        primary key (conversation_id, profile_id)
);

create index direct_conversation_members_profile_idx
    on public.direct_conversation_members (profile_id, conversation_id);

create table public.direct_messages (
    id uuid primary key default gen_random_uuid(),
    conversation_id uuid not null,
    sender_id uuid not null,
    client_message_id uuid not null,
    message_type text not null default 'text',
    body text not null,
    sent_at timestamptz not null default clock_timestamp(),
    delivered_at timestamptz,
    seen_at timestamptz,
    constraint direct_messages_sender_membership_fkey
        foreign key (conversation_id, sender_id)
        references public.direct_conversation_members (
            conversation_id, profile_id
        ) on delete cascade,
    constraint direct_messages_sender_client_message_unique
        unique (sender_id, client_message_id),
    constraint direct_messages_kind_check
        check (message_type = 'text'),
    constraint direct_messages_text_check
        check (
            body !~ '^[[:space:]]*$'
            and char_length(body) between 1 and 2000
        ),
    constraint direct_messages_status_order_check
        check (
            (delivered_at is null or delivered_at >= sent_at)
            and (
                seen_at is null
                or (delivered_at is not null and seen_at >= delivered_at)
            )
        )
);

create index direct_messages_conversation_sent_idx
    on public.direct_messages (conversation_id, sent_at desc, id desc);
create index direct_messages_conversation_sender_idx
    on public.direct_messages (conversation_id, sender_id);

create function public.create_direct_conversation_members()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    insert into public.direct_conversation_members (
        conversation_id,
        profile_id
    )
    values
        (new.id, new.participant_a_id),
        (new.id, new.participant_b_id);

    return new;
end;
$$;

create trigger direct_conversations_create_members
    after insert on public.direct_conversations
    for each row
    execute function public.create_direct_conversation_members();

create function public.validate_direct_conversation_member()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    if not exists (
        select 1
        from public.direct_conversations as conversation
        where conversation.id = new.conversation_id
            and new.profile_id in (
                conversation.participant_a_id,
                conversation.participant_b_id
            )
    ) then
        raise exception using
            errcode = '23514',
            message = 'Profile is not a participant in this conversation';
    end if;

    return new;
end;
$$;

create trigger direct_conversation_members_validate
    before insert or update of conversation_id, profile_id
    on public.direct_conversation_members
    for each row
    execute function public.validate_direct_conversation_member();

revoke all on function public.create_direct_conversation_members()
    from public, anon, authenticated, service_role;
revoke all on function public.validate_direct_conversation_member()
    from public, anon, authenticated, service_role;

alter table public.direct_conversations enable row level security;
alter table public.direct_conversation_members enable row level security;
alter table public.direct_messages enable row level security;

revoke all on table public.direct_conversations
    from public, anon, authenticated, service_role;
revoke all on table public.direct_conversation_members
    from public, anon, authenticated, service_role;
revoke all on table public.direct_messages
    from public, anon, authenticated, service_role;

grant select, insert on table public.direct_conversations to service_role;
grant select, insert, update
    on table public.direct_conversation_members to service_role;
grant select, insert on table public.direct_messages to service_role;
