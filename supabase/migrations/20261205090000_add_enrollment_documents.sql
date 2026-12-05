-- Enrollment documents: private files, sent by the guardian or an assisting
-- Teacher, accepted or returned by the Admin. satisfied_at means accepted.

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('enrollment-documents', 'enrollment-documents', false, 5242880,
    array['application/pdf', 'image/jpeg', 'image/png']);

alter table public.enrollment_application_requirements
    add column returned_reason text
        check (char_length(returned_reason) between 1 and 500);

create table public.enrollment_documents (
    id uuid primary key default gen_random_uuid(),
    application_id uuid not null,
    code text not null,
    object_path text not null unique,
    mime_type text not null
        check (mime_type in ('application/pdf', 'image/jpeg', 'image/png')),
    size_bytes integer not null check (size_bytes between 1 and 5242880),
    uploaded_at timestamptz not null default clock_timestamp(),
    -- Null when the guardian sent it.
    uploaded_by uuid,
    -- A returned file is kept as review evidence and no longer counts.
    returned_at timestamptz,
    foreign key (application_id, code)
        references public.enrollment_application_requirements (application_id, code)
        on delete cascade
);

create index enrollment_documents_requirement_idx
    on public.enrollment_documents (application_id, code);

alter table public.enrollment_documents enable row level security;
revoke all on table public.enrollment_documents
    from public, anon, authenticated, service_role;

-- A null actor in the trail is the guardian.
alter table public.enrollment_audit_events
    alter column actor_id drop not null,
    drop constraint enrollment_audit_events_action_check,
    add constraint enrollment_audit_events_action_check
        check (action in ('settings.saved', 'application.approved',
            'application.rejected', 'application.assisted_submitted',
            'document.uploaded', 'document.accepted', 'document.returned'));

-- Follow-up codes also work after intake closes, while anything awaits review.
drop function public.create_enrollment_email_challenge(text, text);
drop function public.verify_enrollment_email_code(uuid, text);

create function public.create_enrollment_email_challenge(
    p_email text, p_code_hash text, p_follow_up boolean default false
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_email text := lower(btrim(p_email));
    v_id uuid;
begin
    if public.open_enrollment() is null and not (p_follow_up and exists (
        select 1 from public.enrollment_applications where status = 'Pending Review'
    )) then
        return null;
    end if;

    delete from public.enrollment_email_challenges
    where created_at < now() - interval '1 day';

    -- One lock for all requests, so neither limit can be raced past.
    perform pg_advisory_xact_lock(hashtext('enrollment_email_challenge'));

    if (
        select count(*) from public.enrollment_email_challenges
        where email = v_email and created_at > now() - interval '15 minutes'
    ) >= 3 or (
        select count(*) from public.enrollment_email_challenges
        where created_at > now() - interval '1 hour'
    ) >= 100 then
        raise exception 'too_many_codes';
    end if;

    insert into public.enrollment_email_challenges (email, code_hash, expires_at)
    values (v_email, p_code_hash, now() + interval '10 minutes')
    returning id into v_id;
    return v_id;
end;
$function$;

create function public.verify_enrollment_email_code(
    p_challenge_id uuid, p_code_hash text, p_follow_up boolean default false
)
returns boolean
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_challenge public.enrollment_email_challenges;
begin
    if public.open_enrollment() is null and not (p_follow_up and exists (
        select 1 from public.enrollment_applications where status = 'Pending Review'
    )) then
        return null;
    end if;

    select * into v_challenge
    from public.enrollment_email_challenges
    where id = p_challenge_id
    for update;

    if v_challenge.id is null
        or v_challenge.consumed_at is not null
        or v_challenge.expires_at <= clock_timestamp()
        or v_challenge.attempts >= 5
    then
        return false;
    end if;

    update public.enrollment_email_challenges
    set attempts = attempts + 1,
        consumed_at = case when code_hash = p_code_hash then now() end
    where id = p_challenge_id;

    return v_challenge.code_hash = p_code_hash;
end;
$function$;


create function public.enrollment_document_states(p_application_id uuid)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $function$
    select coalesce(jsonb_agg(jsonb_build_object(
        'code', r.code,
        'label', r.label,
        'state', case
            when r.satisfied_at is not null then 'accepted'
            when f.files <> '[]'::jsonb then 'uploaded'
            when r.returned_reason is not null then 'returned'
            else 'missing'
        end,
        'reason', r.returned_reason,
        'files', f.files
    ) order by r.label), '[]'::jsonb)
    from public.enrollment_application_requirements as r
    cross join lateral (
        select coalesce(jsonb_agg(jsonb_build_object('id', d.id, 'mime_type', d.mime_type)
            order by d.uploaded_at), '[]'::jsonb) as files
        from public.enrollment_documents as d
        where d.application_id = r.application_id and d.code = r.code
          and d.returned_at is null
    ) as f
    where r.application_id = p_application_id and r.kind = 'document'
$function$;

-- The caller has verified either the guardian's email or the Teacher's session.
-- Null for every kind of mismatch.
create function public.find_enrollment_follow_up(
    p_reference text, p_email text default null,
    p_actor_id uuid default null, p_birth_date date default null
)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $function$
    select jsonb_build_object(
        'application_id', a.id,
        'reference', a.reference,
        'child_name', concat_ws(' ', a.child_first_name, a.child_middle_name,
            a.child_last_name, a.child_suffix),
        'documents', public.enrollment_document_states(a.id)
    )
    from public.enrollment_applications as a
    where a.reference = upper(btrim(p_reference))
      and a.status = 'Pending Review'
      and case
          when p_actor_id is null then a.guardian_email = lower(btrim(p_email))
          else a.child_birth_date = p_birth_date and exists (
              select 1 from public.profiles as p
              where p.id = p_actor_id and p.role = 'Teacher' and p.status = 'active'
                and p.daycare_id = a.daycare_id
          )
      end
$function$;

create function public.add_enrollment_document(
    p_application_id uuid, p_code text, p_object_path text,
    p_mime_type text, p_size_bytes integer, p_actor_id uuid default null
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_application public.enrollment_applications;
begin
    -- The lock keeps the two-file limit and a decision from racing an upload.
    select * into v_application
    from public.enrollment_applications
    where id = p_application_id
    for update;

    if v_application.id is null or v_application.status <> 'Pending Review' then
        raise exception 'upload_closed';
    end if;
    if p_actor_id is not null and not exists (
        select 1 from public.profiles
        where id = p_actor_id and role = 'Teacher' and status = 'active'
          and daycare_id = v_application.daycare_id
    ) then
        raise exception 'not_teacher';
    end if;
    if not exists (
        select 1 from public.enrollment_application_requirements
        where application_id = p_application_id and code = p_code
          and kind = 'document' and satisfied_at is null
    ) then
        raise exception 'document_not_needed';
    end if;
    if (
        select count(*) from public.enrollment_documents
        where application_id = p_application_id and code = p_code and returned_at is null
    ) >= 2 then
        raise exception 'too_many_files';
    end if;

    insert into public.enrollment_documents
        (application_id, code, object_path, mime_type, size_bytes, uploaded_by)
    values (p_application_id, p_code, p_object_path, p_mime_type, p_size_bytes, p_actor_id);

    update public.enrollment_application_requirements
    set returned_reason = null
    where application_id = p_application_id and code = p_code;

    insert into public.enrollment_audit_events
        (daycare_id, school_year_id, actor_id, action, detail)
    values (v_application.daycare_id, v_application.school_year_id, p_actor_id,
        'document.uploaded',
        jsonb_build_object('application_id', p_application_id, 'code', p_code));

    return public.enrollment_document_states(p_application_id);
end;
$function$;

create function public.review_enrollment_document(
    p_actor_id uuid, p_application_id uuid, p_code text, p_decision text, p_reason text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_daycare uuid := public.enrollment_admin_daycare(p_actor_id);
    v_application public.enrollment_applications;
    v_reason text := btrim(coalesce(p_reason, ''), E' \t\r\n');
begin
    select * into v_application
    from public.enrollment_applications
    where id = p_application_id and daycare_id = v_daycare
    for update;

    if v_application.id is null then
        raise exception 'not_found';
    end if;
    if v_application.status <> 'Pending Review' then
        raise exception 'already_decided';
    end if;
    -- There must be a file to judge.
    if not exists (
        select 1 from public.enrollment_documents
        where application_id = p_application_id and code = p_code and returned_at is null
    ) then
        raise exception 'stale_application';
    end if;

    if p_decision = 'accept' then
        update public.enrollment_application_requirements
        set satisfied_at = clock_timestamp(), returned_reason = null
        where application_id = p_application_id and code = p_code;
    elsif p_decision = 'return' then
        if char_length(v_reason) not between 1 and 500 then
            raise exception 'reason_required';
        end if;
        update public.enrollment_documents
        set returned_at = clock_timestamp()
        where application_id = p_application_id and code = p_code and returned_at is null;
        update public.enrollment_application_requirements
        set satisfied_at = null, returned_reason = v_reason
        where application_id = p_application_id and code = p_code;
    else
        raise exception 'invalid_application';
    end if;

    insert into public.enrollment_audit_events
        (daycare_id, school_year_id, actor_id, action, detail)
    values (v_daycare, v_application.school_year_id, p_actor_id,
        case p_decision when 'accept' then 'document.accepted' else 'document.returned' end,
        jsonb_build_object('application_id', p_application_id, 'code', p_code));

    return public.enrollment_document_states(p_application_id);
end;
$function$;

create function public.get_enrollment_document(p_actor_id uuid, p_document_id uuid)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $function$
declare
    v_daycare uuid := public.enrollment_admin_daycare(p_actor_id);
    v_result jsonb;
begin
    select jsonb_build_object('object_path', d.object_path, 'mime_type', d.mime_type,
        'code', d.code)
    into v_result
    from public.enrollment_documents as d
    join public.enrollment_applications as a on a.id = d.application_id
    where d.id = p_document_id and a.daycare_id = v_daycare and d.returned_at is null;

    if v_result is null then
        raise exception 'not_found';
    end if;
    return v_result;
end;
$function$;

create or replace function public.open_enrollment()
returns jsonb
language sql
stable
security definer
set search_path = ''
as $function$
    with open_years as (
        select s.*, y.name as school_year
        from public.enrollment_settings as s
        join public.school_years as y on y.id = s.school_year_id
        where s.enabled
          and s.confirmed_at is not null
          and now() >= s.window_opens_at
          and now() < s.window_closes_at
          and y.archived_at is null
          and exists (
              select 1 from public.enrollment_programs as p
              where p.school_year_id = s.school_year_id
          )
    )
    select jsonb_build_object(
        'school_year_id', o.school_year_id,
        'school_year', o.school_year,
        'age_cutoff_on', o.age_cutoff_on,
        'eligibility_contact', o.eligibility_contact,
        'privacy_version', (select current_version from public.privacy_notice),
        'documents', (
            select coalesce(jsonb_agg(jsonb_build_object('code', r.code, 'label', r.label)
                order by r.label), '[]'::jsonb)
            from public.enrollment_requirements as r
            where r.school_year_id = o.school_year_id and r.kind = 'document' and r.is_required
        ),
        'programs', (
            select jsonb_agg(jsonb_build_object(
                'name', p.name,
                'min_age_months', p.min_age_months,
                'max_age_months', p.max_age_months
            ) order by p.min_age_months)
            from public.enrollment_programs as p
            where p.school_year_id = o.school_year_id
        )
    )
    from open_years as o
    -- Two open school years are ambiguous, so intake stays closed.
    where (select count(*) from open_years) = 1;
$function$;

create or replace function public.list_enrollment_applications(p_actor_id uuid)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $function$
declare
    v_daycare uuid := public.enrollment_admin_daycare(p_actor_id);
begin
    return (
        select jsonb_build_object('applications', coalesce(jsonb_agg(row_data), '[]'::jsonb))
        from (
            -- shortcut: newest 200 only, add paging before a daycare can exceed it.
            select jsonb_build_object(
                'id', a.id,
                'reference', a.reference,
                'status', a.status,
                'enrollment_method', a.enrollment_method,
                'submitted_at', a.submitted_at,
                'child_name', concat_ws(' ', a.child_first_name, a.child_middle_name,
                    a.child_last_name, a.child_suffix),
                'program', a.program_name,
                'school_year', y.name,
                'missing_documents', (
                    select count(*)
                    from jsonb_array_elements(public.enrollment_document_states(a.id)) as d
                    where d ->> 'state' in ('missing', 'returned')
                ),
                'documents_to_review', (
                    select count(*)
                    from jsonb_array_elements(public.enrollment_document_states(a.id)) as d
                    where d ->> 'state' = 'uploaded'
                )
            ) as row_data
            from public.enrollment_applications as a
            join public.school_years as y on y.id = a.school_year_id
            where a.daycare_id = v_daycare
            order by a.submitted_at desc, a.id
            limit 200
        ) as newest
    );
end;
$function$;

create or replace function public.get_enrollment_application(p_actor_id uuid, p_application_id uuid)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $function$
declare
    v_daycare uuid := public.enrollment_admin_daycare(p_actor_id);
    v_result jsonb;
begin
    select to_jsonb(a) - 'idempotency_key' - 'daycare_id' - 'preferred_batch_id' - 'decided_by' - 'assisted_by'
        || jsonb_build_object(
            'school_year', y.name,
            'documents', public.enrollment_document_states(a.id),
            'assisted_by_name', (
                select p.username
                from public.profiles as p
                where p.id = a.assisted_by
            ),
            'requirements', (
                select coalesce(jsonb_agg(jsonb_build_object(
                    'label', r.label,
                    'kind', r.kind,
                    'satisfied', r.satisfied_at is not null
                ) order by r.kind, r.label), '[]'::jsonb)
                from public.enrollment_application_requirements as r
                where r.application_id = a.id
            ),
            'assigned_batch', (
                select s.name || ' ' || b.name
                from public.batches as b
                join public.sections as s on s.id = b.section_id
                where b.id = a.assigned_batch_id
            ),
            'batches', (
                select coalesce(jsonb_agg(jsonb_build_object(
                    'id', b.id,
                    'section', s.name,
                    'name', b.name,
                    'session_period', b.session_period,
                    'slots_left', public.enrollment_batch_slots_left(b.id)
                ) order by s.name, b.name), '[]'::jsonb)
                from public.batches as b
                join public.sections as s on s.id = b.section_id
                where s.school_year_id = a.school_year_id and b.daycare_id = a.daycare_id
                  and b.archived_at is null and s.archived_at is null
                  and b.session_period is not null and b.capacity is not null
            )
        )
    into v_result
    from public.enrollment_applications as a
    join public.school_years as y on y.id = a.school_year_id
    where a.id = p_application_id and a.daycare_id = v_daycare;

    if v_result is null then
        raise exception 'not_found';
    end if;
    return v_result;
end;
$function$;

revoke all on function public.create_enrollment_email_challenge(text, text, boolean)
    from public, anon, authenticated, service_role;
grant execute on function public.create_enrollment_email_challenge(text, text, boolean) to service_role;
revoke all on function public.verify_enrollment_email_code(uuid, text, boolean)
    from public, anon, authenticated, service_role;
grant execute on function public.verify_enrollment_email_code(uuid, text, boolean) to service_role;
revoke all on function public.enrollment_document_states(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.find_enrollment_follow_up(text, text, uuid, date)
    from public, anon, authenticated, service_role;
grant execute on function public.find_enrollment_follow_up(text, text, uuid, date) to service_role;
revoke all on function public.add_enrollment_document(uuid, text, text, text, integer, uuid)
    from public, anon, authenticated, service_role;
grant execute on function public.add_enrollment_document(uuid, text, text, text, integer, uuid) to service_role;
revoke all on function public.review_enrollment_document(uuid, uuid, text, text, text)
    from public, anon, authenticated, service_role;
grant execute on function public.review_enrollment_document(uuid, uuid, text, text, text) to service_role;
revoke all on function public.get_enrollment_document(uuid, uuid)
    from public, anon, authenticated, service_role;
grant execute on function public.get_enrollment_document(uuid, uuid) to service_role;
