-- Management reads and writes revalidate the Super Admin. Audit events and
-- stored replay responses carry versions and digests, never the notice text.
create function private.privacy_notice_publication(p_version integer)
returns jsonb
language sql
stable
set search_path = ''
as $$
    select pg_catalog.jsonb_build_object(
        'version', published.version,
        'published_at', published.published_at,
        'body', published.body
    )
    from public.privacy_notice_versions as published
    where published.version = p_version;
$$;

create function private.privacy_notice_digest(p_body text)
returns text
language sql
immutable
set search_path = ''
as $$
    select pg_catalog.encode(
        pg_catalog.sha256(pg_catalog.convert_to(p_body, 'UTF8')), 'hex'
    );
$$;

create function public.read_public_privacy_notice()
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
    select private.privacy_notice_publication(notice.current_version)
    from public.privacy_notice as notice;
$$;

create function public.get_privacy_notice(p_actor_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_notice public.privacy_notice%rowtype;
begin
    perform 1 from private.settings_audit_assert_actor(p_actor_id);
    select * into v_notice from public.privacy_notice;
    return pg_catalog.jsonb_build_object(
        'revision', v_notice.revision,
        'draft_body', v_notice.draft_body,
        'published',
        private.privacy_notice_publication(v_notice.current_version)
    );
end;
$$;

-- Returns the stored response for a retry, or a conflict, or null when new.
create function private.privacy_notice_replay(
    p_actor_id uuid,
    p_mutation_id uuid,
    p_request_digest text,
    p_expected_revision bigint
)
returns jsonb
language sql
set search_path = ''
as $$
    select case
        when mutation.request_digest <> p_request_digest
            or mutation.expected_revision <> p_expected_revision
        then pg_catalog.jsonb_build_object(
            'status', 'conflict', 'code', 'mutation_id_reused'
        )
        else mutation.response
    end
    from public.settings_audit_mutations as mutation
    where mutation.actor_id = p_actor_id
      and mutation.mutation_id = p_mutation_id;
$$;

create function public.save_privacy_notice_draft(
    p_actor_id uuid,
    p_body text,
    p_expected_revision bigint,
    p_mutation_id uuid,
    p_request_digest text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_actor record;
    v_notice public.privacy_notice%rowtype;
    v_current text;
    v_replay jsonb;
    v_before jsonb;
    v_event_id uuid;
    v_response jsonb;
begin
    if p_body is null
       or pg_catalog.char_length(p_body) > 20000
       or p_body !~ '\S'
       or p_expected_revision is null
       or p_expected_revision < 0
       or p_mutation_id is null
       or p_request_digest is null
       or p_request_digest !~ '^[0-9a-f]{64}$' then
        raise exception using
            errcode = '22023',
            message = 'invalid privacy notice draft';
    end if;

    perform pg_catalog.pg_advisory_xact_lock(1163082545, 4);
    select * into v_actor
    from private.settings_audit_assert_actor(p_actor_id);

    v_replay := private.privacy_notice_replay(
        p_actor_id, p_mutation_id, p_request_digest, p_expected_revision
    );
    if v_replay is not null then
        return v_replay;
    end if;

    select * into v_notice from public.privacy_notice for update;
    if p_expected_revision <> v_notice.revision then
        return pg_catalog.jsonb_build_object(
            'status', 'conflict', 'code', 'stale_revision'
        );
    end if;

    insert into public.settings_audit_mutations (
        actor_id, mutation_id, request_digest, expected_revision
    ) values (
        p_actor_id, p_mutation_id, p_request_digest, p_expected_revision
    );

    select published.body into v_current
    from public.privacy_notice_versions as published
    where published.version = v_notice.current_version;

    if p_body is distinct from coalesce(v_notice.draft_body, v_current) then
        v_before := pg_catalog.jsonb_build_object(
            'revision', v_notice.revision,
            'sha256', private.privacy_notice_digest(v_notice.draft_body)
        );
        update public.privacy_notice
        set draft_body = p_body, revision = revision + 1
        -- API connections load safeupdate, which rejects a bare UPDATE.
        where id
        returning * into v_notice;

        insert into public.settings_audit_events (
            actor_id, actor_name, actor_role, action_key, setting_key,
            before_value, after_value, mutation_id
        ) values (
            p_actor_id, v_actor.actor_name, v_actor.actor_role,
            'settings.changed', 'operations.privacy_notice',
            v_before,
            pg_catalog.jsonb_build_object(
                'action', 'draft_saved',
                'revision', v_notice.revision,
                'sha256', private.privacy_notice_digest(p_body)
            ),
            p_mutation_id
        )
        returning id into v_event_id;
    end if;

    v_response := pg_catalog.jsonb_build_object(
        'status', 'ok',
        'changed', v_event_id is not null,
        'revision', v_notice.revision,
        'event_id', v_event_id
    );
    update public.settings_audit_mutations as mutation
    set response = v_response
    where mutation.actor_id = p_actor_id
      and mutation.mutation_id = p_mutation_id;
    return v_response;
end;
$$;

create function public.publish_privacy_notice(
    p_actor_id uuid,
    p_expected_revision bigint,
    p_mutation_id uuid,
    p_request_digest text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_actor record;
    v_notice public.privacy_notice%rowtype;
    v_replay jsonb;
    v_before jsonb;
    v_version integer;
    v_event_id uuid;
    v_response jsonb;
begin
    if p_expected_revision is null
       or p_expected_revision < 0
       or p_mutation_id is null
       or p_request_digest is null
       or p_request_digest !~ '^[0-9a-f]{64}$' then
        raise exception using
            errcode = '22023',
            message = 'invalid privacy notice publication';
    end if;

    perform pg_catalog.pg_advisory_xact_lock(1163082545, 4);
    select * into v_actor
    from private.settings_audit_assert_actor(p_actor_id);

    v_replay := private.privacy_notice_replay(
        p_actor_id, p_mutation_id, p_request_digest, p_expected_revision
    );
    if v_replay is not null then
        return v_replay;
    end if;

    select * into v_notice from public.privacy_notice for update;
    if p_expected_revision <> v_notice.revision then
        return pg_catalog.jsonb_build_object(
            'status', 'conflict', 'code', 'stale_revision'
        );
    end if;
    if v_notice.draft_body is null then
        return pg_catalog.jsonb_build_object(
            'status', 'conflict', 'code', 'no_draft'
        );
    end if;

    insert into public.settings_audit_mutations (
        actor_id, mutation_id, request_digest, expected_revision
    ) values (
        p_actor_id, p_mutation_id, p_request_digest, p_expected_revision
    );

    select coalesce(max(published.version), 0) + 1 into v_version
    from public.privacy_notice_versions as published;
    insert into public.privacy_notice_versions (version, body, published_by)
    values (v_version, v_notice.draft_body, p_actor_id);

    v_before := pg_catalog.jsonb_build_object(
        'version', v_notice.current_version,
        'revision', v_notice.revision
    );
    update public.privacy_notice
    set current_version = v_version,
        draft_body = null,
        revision = revision + 1
    where id
    returning * into v_notice;

    insert into public.settings_audit_events (
        actor_id, actor_name, actor_role, action_key, setting_key,
        before_value, after_value, mutation_id
    )
    select
        p_actor_id, v_actor.actor_name, v_actor.actor_role,
        'settings.changed', 'operations.privacy_notice',
        v_before,
        pg_catalog.jsonb_build_object(
            'action', 'published',
            'version', v_version,
            'revision', v_notice.revision,
            'sha256', private.privacy_notice_digest(published.body)
        ),
        p_mutation_id
    from public.privacy_notice_versions as published
    where published.version = v_version
    returning id into v_event_id;

    v_response := pg_catalog.jsonb_build_object(
        'status', 'ok',
        'changed', true,
        'revision', v_notice.revision,
        'version', v_version,
        'event_id', v_event_id
    );
    update public.settings_audit_mutations as mutation
    set response = v_response
    where mutation.actor_id = p_actor_id
      and mutation.mutation_id = p_mutation_id;
    return v_response;
end;
$$;

create function public.list_privacy_notice_versions(
    p_actor_id uuid,
    p_before_version integer,
    p_limit integer
)
returns table (version integer, published_at timestamptz)
language plpgsql
security definer
set search_path = ''
as $$
begin
    if p_limit is null or p_limit < 1 or p_limit > 51
       or p_before_version < 1 then
        raise exception using
            errcode = '22023',
            message = 'invalid history page';
    end if;
    perform 1 from private.settings_audit_assert_actor(p_actor_id);
    return query
    select published.version, published.published_at
    from public.privacy_notice_versions as published
    where p_before_version is null or published.version < p_before_version
    order by published.version desc
    limit p_limit;
end;
$$;

create function public.get_privacy_notice_version(
    p_actor_id uuid,
    p_version integer
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
begin
    perform 1 from private.settings_audit_assert_actor(p_actor_id);
    return private.privacy_notice_publication(p_version);
end;
$$;

revoke all on function private.privacy_notice_publication(integer)
    from public, anon, authenticated, service_role;
revoke all on function private.privacy_notice_digest(text)
    from public, anon, authenticated, service_role;
revoke all on function private.privacy_notice_replay(uuid, uuid, text, bigint)
    from public, anon, authenticated, service_role;
revoke all on function private.refuse_privacy_notice_version_change()
    from public, anon, authenticated, service_role;

revoke all on function public.read_public_privacy_notice()
    from public, anon, authenticated, service_role;
revoke all on function public.get_privacy_notice(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.save_privacy_notice_draft(uuid, text, bigint, uuid, text)
    from public, anon, authenticated, service_role;
revoke all on function public.publish_privacy_notice(uuid, bigint, uuid, text)
    from public, anon, authenticated, service_role;
revoke all on function public.list_privacy_notice_versions(uuid, integer, integer)
    from public, anon, authenticated, service_role;
revoke all on function public.get_privacy_notice_version(uuid, integer)
    from public, anon, authenticated, service_role;
grant execute on function public.read_public_privacy_notice() to service_role;
grant execute on function public.get_privacy_notice(uuid) to service_role;
grant execute on function public.save_privacy_notice_draft(uuid, text, bigint, uuid, text)
    to service_role;
grant execute on function public.publish_privacy_notice(uuid, bigint, uuid, text)
    to service_role;
grant execute on function public.list_privacy_notice_versions(uuid, integer, integer)
    to service_role;
grant execute on function public.get_privacy_notice_version(uuid, integer)
    to service_role;
