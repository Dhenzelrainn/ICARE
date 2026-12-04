create function public.list_superadmin_notifications(
    p_actor_id uuid,
    p_cursor text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_actor_id uuid;
    v_cursor_created_at timestamptz;
    v_cursor_id uuid;
    v_cursor_payload jsonb;
    v_cursor_text text;
    v_cursor_body text;
begin
    select profile.id
    into v_actor_id
    from public.profiles as profile
    where profile.id = p_actor_id
      and profile.role = 'SuperAdmin'
      and profile.status = 'active'
    for share;

    if not found then
        raise exception using
            errcode = '42501',
            message = 'active Super Admin required';
    end if;

    if p_cursor is not null then
        if pg_catalog.length(p_cursor) > 512
           or p_cursor !~ '^v1\.[A-Za-z0-9_-]+$' then
            raise exception using
                errcode = '22023',
                message = 'invalid notification cursor';
        end if;

        begin
            v_cursor_body := pg_catalog.substr(p_cursor, 4);
            v_cursor_text := pg_catalog.convert_from(
                pg_catalog.decode(
                    pg_catalog.translate(v_cursor_body, '-_', '+/')
                    || pg_catalog.repeat(
                        '=',
                        (4 - pg_catalog.length(v_cursor_body) % 4) % 4
                    ),
                    'base64'
                ),
                'UTF8'
            );
            v_cursor_payload := v_cursor_text::jsonb;

            if pg_catalog.jsonb_typeof(v_cursor_payload) is distinct from 'object'
               or (v_cursor_payload - 'created_at' - 'id') <> '{}'::jsonb
               or pg_catalog.jsonb_typeof(
                   v_cursor_payload -> 'created_at'
               ) is distinct from 'string'
               or pg_catalog.jsonb_typeof(
                   v_cursor_payload -> 'id'
               ) is distinct from 'string'
               or (v_cursor_payload ->> 'created_at')
                    !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z$'
               or (v_cursor_payload ->> 'id')
                    !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' then
                raise exception using
                    errcode = '22023',
                    message = 'invalid notification cursor';
            end if;

            v_cursor_created_at :=
                (v_cursor_payload ->> 'created_at')::timestamptz;
            v_cursor_id := (v_cursor_payload ->> 'id')::uuid;
        exception
            when others then
                raise exception using
                    errcode = '22023',
                    message = 'invalid notification cursor';
        end;
    end if;

    return (
        with page_candidates as materialized (
            select
                notification.id,
                notification.event_key,
                notification.summary,
                notification.created_at,
                notification.effective_at,
                notification.read_at
            from public.superadmin_notifications as notification
            where notification.recipient_profile_id = v_actor_id
              and (
                  v_cursor_created_at is null
                  or (notification.created_at, notification.id)
                      < (v_cursor_created_at, v_cursor_id)
              )
            order by notification.created_at desc, notification.id desc
            limit 21
        ),
        ranked_page as (
            select
                candidate.*,
                pg_catalog.row_number() over (
                    order by candidate.created_at desc, candidate.id desc
                ) as page_position
            from page_candidates as candidate
        ),
        visible_page as (
            select *
            from ranked_page
            where page_position <= 20
        ),
        page_document as (
            select coalesce(
                pg_catalog.jsonb_agg(
                    pg_catalog.jsonb_build_object(
                        'id', page.id,
                        'event_key', page.event_key,
                        'summary', page.summary,
                        'created_at', page.created_at,
                        'effective_at', page.effective_at,
                        'read_at', page.read_at
                    )
                    order by page.page_position
                ),
                '[]'::jsonb
            ) as items
            from visible_page as page
        ),
        cursor_boundary as (
            select page.created_at, page.id
            from ranked_page as page
            where page.page_position = 20
              and exists (
                  select 1
                  from ranked_page as extra
                  where extra.page_position = 21
              )
        ),
        unread_total as (
            select pg_catalog.count(*)::bigint as unread_count
            from public.superadmin_notifications as notification
            where notification.recipient_profile_id = v_actor_id
              and notification.read_at is null
        )
        select pg_catalog.jsonb_build_object(
            'items',
            page_document.items,
            'next_cursor',
            (
                select
                    'v1.'
                    || pg_catalog.rtrim(
                        pg_catalog.translate(
                            pg_catalog.replace(
                                pg_catalog.encode(
                                    pg_catalog.convert_to(
                                        pg_catalog.jsonb_build_object(
                                            'created_at',
                                            pg_catalog.to_char(
                                                boundary.created_at
                                                    at time zone 'UTC',
                                                'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
                                            ),
                                            'id',
                                            boundary.id
                                        )::text,
                                        'UTF8'
                                    ),
                                    'base64'
                                ),
                                E'\n',
                                ''
                            ),
                            '+/',
                            '-_'
                        ),
                        '='
                    )
                from cursor_boundary as boundary
            ),
            'unread_count',
            unread_total.unread_count
        )
        from page_document
        cross join unread_total
    );
end;
$function$;

create function public.mark_superadmin_notification_read(
    p_actor_id uuid,
    p_notification_id uuid
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_actor_id uuid;
    v_notification_id uuid;
    v_read_at timestamptz;
begin
    select profile.id
    into v_actor_id
    from public.profiles as profile
    where profile.id = p_actor_id
      and profile.role = 'SuperAdmin'
      and profile.status = 'active'
    for share;

    if not found then
        raise exception using
            errcode = '42501',
            message = 'active Super Admin required';
    end if;

    select notification.id, notification.read_at
    into v_notification_id, v_read_at
    from public.superadmin_notifications as notification
    where notification.id = p_notification_id
      and notification.recipient_profile_id = v_actor_id
    for update;

    if not found then
        raise exception using
            errcode = 'P0002',
            message = 'Notification not found';
    end if;

    if v_read_at is null then
        update public.superadmin_notifications as notification
        set read_at = pg_catalog.clock_timestamp()
        where notification.id = v_notification_id
          and notification.recipient_profile_id = v_actor_id
        returning notification.read_at into v_read_at;
    end if;

    return pg_catalog.jsonb_build_object(
        'id', v_notification_id,
        'read_at', v_read_at
    );
end;
$function$;

revoke all on function public.list_superadmin_notifications(uuid, text)
    from public, anon, authenticated, service_role;
revoke all on function public.mark_superadmin_notification_read(uuid, uuid)
    from public, anon, authenticated, service_role;

grant execute on function public.list_superadmin_notifications(uuid, text)
    to service_role;
grant execute on function public.mark_superadmin_notification_read(uuid, uuid)
    to service_role;
