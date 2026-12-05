-- The approved application form, submission for a verified guardian email, and
-- the Admin queue. File uploads are a separate step.

-- No application can exist yet outside rolled-back tests.
alter table public.enrollment_applications
    add column child_middle_name text check (char_length(child_middle_name) <= 100),
    add column child_suffix text check (char_length(child_suffix) <= 20),
    add column child_sex text not null check (child_sex in ('Male', 'Female')),
    add column address_line text not null check (char_length(address_line) between 1 and 200),
    add column barangay text not null check (char_length(barangay) between 1 and 100),
    add column guardian_name text not null check (char_length(guardian_name) between 1 and 150),
    add column guardian_relationship text not null
        check (char_length(guardian_relationship) between 1 and 50),
    add column guardian_mobile text not null check (guardian_mobile ~ '^[0-9+ ()-]{7,20}$'),
    add column emergency_name text not null check (char_length(emergency_name) between 1 and 150),
    add column emergency_relationship text not null
        check (char_length(emergency_relationship) between 1 and 50),
    add column emergency_mobile text not null check (emergency_mobile ~ '^[0-9+ ()-]{7,20}$'),
    add column allergies text check (char_length(allergies) <= 500),
    add column medical_conditions text check (char_length(medical_conditions) <= 500),
    add column preferred_session text check (preferred_session in ('AM', 'PM')),
    add column privacy_version integer not null
        references public.privacy_notice_versions (version),
    add column privacy_consented_at timestamptz not null default now(),
    add constraint enrollment_applications_name_length_check
        check (char_length(child_first_name) <= 100 and char_length(child_last_name) <= 100);

-- Same as before, plus the notice version a guardian has to accept.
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

drop function public.submit_enrollment_application(uuid, uuid, text, text, date, text, uuid);

-- Server-only. The caller must already have verified p_email.
create function public.submit_enrollment_application(p_email text, p_application jsonb)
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
    v_email text := lower(btrim(p_email));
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

    v_birth := (p_application ->> 'birth_date')::date;
    -- One application per child, guardian email and school year, however
    -- often or from however many sessions it is sent.
    -- shortcut: a rejected child cannot reapply, revisit with rejection.
    v_key := md5(concat_ws('|', v_email, lower(v_first), lower(v_last), v_birth))::uuid;

    select * into v_application
    from public.enrollment_applications
    where school_year_id = v_year and idempotency_key = v_key;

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
            guardian_name, guardian_relationship, guardian_mobile, guardian_email,
            emergency_name, emergency_relationship, emergency_mobile,
            allergies, medical_conditions, preferred_session, privacy_version,
            age_months, program_name, age_cutoff_on, min_age_months, max_age_months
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
            btrim(p_application ->> 'guardian_name'),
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
            (v_assessment ->> 'max_age_months')::integer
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

create function public.list_enrollment_applications(p_actor_id uuid)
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

create function public.get_enrollment_application(p_actor_id uuid, p_application_id uuid)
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
    select to_jsonb(a) - 'idempotency_key' - 'daycare_id' - 'preferred_batch_id'
        || jsonb_build_object(
            'school_year', y.name,
            'requirements', (
                select coalesce(jsonb_agg(jsonb_build_object(
                    'label', r.label,
                    'kind', r.kind,
                    'satisfied', r.satisfied_at is not null
                ) order by r.kind, r.label), '[]'::jsonb)
                from public.enrollment_application_requirements as r
                where r.application_id = a.id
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

revoke all on function public.submit_enrollment_application(text, jsonb)
    from public, anon, authenticated, service_role;
revoke all on function public.list_enrollment_applications(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.get_enrollment_application(uuid, uuid)
    from public, anon, authenticated, service_role;
grant execute on function public.submit_enrollment_application(text, jsonb) to service_role;
grant execute on function public.list_enrollment_applications(uuid) to service_role;
grant execute on function public.get_enrollment_application(uuid, uuid) to service_role;
