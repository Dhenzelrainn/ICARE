-- The guardian's name in parts. guardian_name stays as the joined full name.
-- NOT VALID: applications sent before this have only the full name.

alter table public.enrollment_applications
    add column guardian_first_name text
        check (char_length(guardian_first_name) between 1 and 60),
    add column guardian_middle_name text check (char_length(guardian_middle_name) <= 2),
    add column guardian_last_name text
        check (char_length(guardian_last_name) between 1 and 60),
    add column guardian_suffix text check (char_length(guardian_suffix) <= 20),
    add constraint enrollment_applications_guardian_parts_check
        check (guardian_first_name is not null and guardian_last_name is not null) not valid;

create or replace function public.submit_enrollment_application(p_email text, p_application jsonb)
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
            guardian_first_name, guardian_middle_name, guardian_last_name, guardian_suffix,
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
