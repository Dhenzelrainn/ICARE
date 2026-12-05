-- Assisted walk-in enrollment: a Teacher sends the same application for a
-- guardian who is present. Staff attestation replaces the email code.

alter table public.enrollment_applications
    add column enrollment_method text not null default 'online'
        constraint enrollment_applications_method_check
            check (enrollment_method in ('online', 'assisted_walk_in')),
    add column assisted_by uuid,
    add column verified_at timestamptz,
    alter column guardian_email drop not null,
    add constraint enrollment_applications_assisted_check check (
        case enrollment_method
            when 'online' then guardian_email is not null and assisted_by is null
            else assisted_by is not null and verified_at is not null
        end
    );

alter table public.enrollment_audit_events
    drop constraint enrollment_audit_events_action_check,
    add constraint enrollment_audit_events_action_check
        check (action in ('settings.saved', 'application.approved',
            'application.rejected', 'application.assisted_submitted'));

drop function public.submit_enrollment_application(text, jsonb);

create function public.submit_enrollment_application(
    p_email text, p_application jsonb, p_assisted_by uuid default null
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_year uuid := (public.open_enrollment() ->> 'school_year_id')::uuid;
    v_settings public.enrollment_settings;
    v_application public.enrollment_applications;
    v_assessment jsonb;
    v_email text := nullif(lower(btrim(p_email)), '');
    v_mobile text := btrim(p_application ->> 'guardian_mobile');
    v_first text := btrim(p_application ->> 'first_name');
    v_last text := btrim(p_application ->> 'last_name');
    v_birth date;
    v_key uuid;
    v_new boolean := false;
begin
    -- The share lock makes closing intake wait for in-flight submissions.
    select * into v_settings
    from public.enrollment_settings
    where school_year_id = v_year
    for share;

    if v_settings.school_year_id is null
        or not v_settings.enabled
        or clock_timestamp() >= v_settings.window_closes_at
    then
        raise exception 'enrollment_closed';
    end if;

    if p_assisted_by is not null then
        if not exists (
            select 1 from public.profiles
            where id = p_assisted_by and role = 'Teacher' and status = 'active'
              and daycare_id = v_settings.daycare_id
        ) then
            raise exception 'not_teacher';
        end if;
        -- A staff address would give staff the guardian's later email access.
        if exists (
            select 1 from auth.users as u
            join public.profiles as p on p.id = u.id
            where p.role <> 'Student' and lower(u.email) = v_email
        ) then
            raise exception 'staff_email';
        end if;
    end if;

    v_birth := (p_application ->> 'birth_date')::date;
    -- One application per child and school year for the same guardian, known by
    -- email or mobile, whichever way it arrives. The lock covers two arriving at once.
    -- shortcut: a rejected child cannot reapply, revisit with rejection.
    v_key := md5(concat_ws('|', coalesce(v_email, 'mobile:' || v_mobile),
        lower(v_first), lower(v_last), v_birth))::uuid;
    perform pg_advisory_xact_lock(hashtext(
        concat_ws('|', v_year, lower(v_first), lower(v_last), v_birth)));

    select * into v_application
    from public.enrollment_applications
    where school_year_id = v_year
      and (idempotency_key = v_key or (
          guardian_mobile = v_mobile
          and child_birth_date = v_birth
          and lower(child_first_name) = lower(v_first)
          and lower(child_last_name) = lower(v_last)
      ))
    order by submitted_at
    limit 1;

    if v_application.id is null then
        if (p_application ->> 'privacy_consent')::boolean is not true
            or (p_application ->> 'privacy_version')::integer is distinct from
                (select current_version from public.privacy_notice)
        then
            raise exception 'privacy_consent_required';
        end if;

        v_assessment := public.enrollment_age_assessment(v_year, v_birth);
        if v_assessment ->> 'result' <> 'eligible' then
            raise exception 'age_ineligible';
        end if;

        insert into public.enrollment_applications (
            daycare_id, school_year_id, reference, idempotency_key,
            child_first_name, child_middle_name, child_last_name, child_suffix,
            child_birth_date, child_sex, address_line, barangay,
            guardian_first_name, guardian_middle_name, guardian_last_name, guardian_suffix,
            guardian_name, guardian_relationship, guardian_mobile, guardian_email,
            emergency_name, emergency_relationship, emergency_mobile,
            allergies, medical_conditions, preferred_session, privacy_version,
            age_months, program_name, age_cutoff_on, min_age_months, max_age_months,
            enrollment_method, assisted_by, verified_at
        )
        values (
            v_settings.daycare_id, v_year,
            'ENR-' || upper(left(replace(gen_random_uuid()::text, '-', ''), 12)),
            v_key,
            v_first,
            nullif(btrim(p_application ->> 'middle_name'), ''),
            v_last,
            nullif(btrim(p_application ->> 'suffix'), ''),
            v_birth,
            p_application ->> 'sex',
            btrim(p_application ->> 'address_line'),
            btrim(p_application ->> 'barangay'),
            btrim(p_application ->> 'guardian_first_name'),
            nullif(btrim(p_application ->> 'guardian_middle_name'), ''),
            btrim(p_application ->> 'guardian_last_name'),
            nullif(btrim(p_application ->> 'guardian_suffix'), ''),
            concat_ws(' ',
                btrim(p_application ->> 'guardian_first_name'),
                nullif(btrim(p_application ->> 'guardian_middle_name'), ''),
                btrim(p_application ->> 'guardian_last_name'),
                nullif(btrim(p_application ->> 'guardian_suffix'), '')),
            btrim(p_application ->> 'guardian_relationship'),
            btrim(p_application ->> 'guardian_mobile'),
            v_email,
            btrim(p_application ->> 'emergency_name'),
            btrim(p_application ->> 'emergency_relationship'),
            btrim(p_application ->> 'emergency_mobile'),
            nullif(btrim(p_application ->> 'allergies'), ''),
            nullif(btrim(p_application ->> 'medical_conditions'), ''),
            nullif(p_application ->> 'preferred_session', ''),
            (p_application ->> 'privacy_version')::integer,
            (v_assessment ->> 'age_months')::integer,
            v_assessment ->> 'program',
            (v_assessment ->> 'age_cutoff_on')::date,
            (v_assessment ->> 'min_age_months')::integer,
            (v_assessment ->> 'max_age_months')::integer,
            case when p_assisted_by is null then 'online' else 'assisted_walk_in' end,
            p_assisted_by,
            case when p_assisted_by is not null then clock_timestamp() end
        )
        on conflict (school_year_id, idempotency_key) do nothing
        returning * into v_application;

        if v_application.id is not null then
            v_new := true;
            insert into public.enrollment_application_requirements
                (application_id, code, label, kind)
            select v_application.id, code, label, kind
            from public.enrollment_requirements
            where school_year_id = v_year and is_required;
            if p_assisted_by is not null then
                -- IDs only, as for decisions.
                insert into public.enrollment_audit_events
                    (daycare_id, school_year_id, actor_id, action, detail)
                values (v_application.daycare_id, v_year, p_assisted_by,
                    'application.assisted_submitted',
                    jsonb_build_object('application_id', v_application.id,
                        'verification', 'staff_verification'));
            end if;
        else
            -- A concurrent retry inserted first.
            select * into v_application
            from public.enrollment_applications
            where school_year_id = v_year and idempotency_key = v_key;
        end if;
    end if;

    return jsonb_build_object(
        'reference', v_application.reference,
        'status', v_application.status,
        'age_months', v_application.age_months,
        'program', v_application.program_name,
        'already_received', not v_new,
        'missing_documents', (
            select coalesce(jsonb_agg(label order by label), '[]'::jsonb)
            from public.enrollment_application_requirements
            where application_id = v_application.id
              and kind = 'document' and satisfied_at is null
        ),
        'pending_verifications', (
            select coalesce(jsonb_agg(label order by label), '[]'::jsonb)
            from public.enrollment_application_requirements
            where application_id = v_application.id
              and kind = 'verification' and satisfied_at is null
        )
    );
exception
    when check_violation or not_null_violation or data_exception then
        raise exception 'invalid_application';
end;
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
                    select count(*) from public.enrollment_application_requirements as r
                    where r.application_id = a.id
                      and r.kind = 'document' and r.satisfied_at is null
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

revoke all on function public.submit_enrollment_application(text, jsonb, uuid)
    from public, anon, authenticated, service_role;
grant execute on function public.submit_enrollment_application(text, jsonb, uuid)
    to service_role;
