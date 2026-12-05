-- Age eligibility: one assessment, refused out of range, and the assessed
-- cutoff and limits kept on the application. There is no override path, and
-- nothing here touches students who are already enrolled.

alter table public.enrollment_settings
    add column eligibility_contact text
        check (btrim(eligibility_contact) <> '');

-- No application can exist yet outside rolled-back tests.
alter table public.enrollment_applications
    add column age_cutoff_on date not null,
    add column min_age_months integer not null,
    add column max_age_months integer not null,
    alter column program_name set not null;

-- The accepted range is the span of the school year's configured age bands.
create function public.enrollment_age_assessment(
    p_school_year_id uuid,
    p_child_birth_date date
)
returns jsonb
language plpgsql
stable
set search_path = ''
as $function$
declare
    v_cutoff date;
    v_months integer;
    v_min integer;
    v_max integer;
    v_program text;
begin
    if p_child_birth_date is null
        or not isfinite(p_child_birth_date)
        or p_child_birth_date > current_date
    then
        raise exception 'invalid_birth_date';
    end if;

    select age_cutoff_on into v_cutoff
    from public.enrollment_settings
    where school_year_id = p_school_year_id;

    select min(min_age_months), max(max_age_months) into v_min, v_max
    from public.enrollment_programs
    where school_year_id = p_school_year_id;

    -- Completed calendar months at the cutoff, never at submission time.
    v_months := extract(year from age(v_cutoff, p_child_birth_date))::integer * 12
        + extract(month from age(v_cutoff, p_child_birth_date))::integer;

    select name into v_program
    from public.enrollment_programs
    where school_year_id = p_school_year_id
      and v_months between min_age_months and max_age_months;

    return jsonb_build_object(
        'result', case
            when v_program is not null then 'eligible'
            when v_months < v_min then 'underage'
            when v_months > v_max then 'overage'
            else 'no_program'
        end,
        'age_months', v_months,
        'program', v_program,
        'age_cutoff_on', v_cutoff,
        'min_age_months', v_min,
        'max_age_months', v_max
    );
end;
$function$;

revoke all on function public.enrollment_age_assessment(uuid, date)
    from public, anon, authenticated, service_role;

-- What the public portal may show, or null when intake is closed.
create function public.open_enrollment()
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

create function public.check_enrollment_eligibility(p_child_birth_date date)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $function$
    select public.enrollment_age_assessment(
        (o.value ->> 'school_year_id')::uuid, p_child_birth_date
    )
    from (select public.open_enrollment() as value) as o
    where o.value is not null;
$function$;

revoke all on function public.open_enrollment()
    from public, anon, authenticated, service_role;
revoke all on function public.check_enrollment_eligibility(date)
    from public, anon, authenticated, service_role;
grant execute on function public.open_enrollment() to service_role;
grant execute on function public.check_enrollment_eligibility(date) to service_role;

-- Server-only. The caller must already have verified the guardian's email.
create or replace function public.submit_enrollment_application(
    p_school_year_id uuid,
    p_idempotency_key uuid,
    p_child_first_name text,
    p_child_last_name text,
    p_child_birth_date date,
    p_guardian_email text,
    p_preferred_batch_id uuid
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_settings public.enrollment_settings;
    v_application public.enrollment_applications;
    v_assessment jsonb;
    v_email text := lower(btrim(p_guardian_email));
begin
    -- The share lock makes closing intake wait for in-flight submissions.
    select * into v_settings
    from public.enrollment_settings
    where school_year_id = p_school_year_id
    for share;

    if v_settings.school_year_id is null
        or not v_settings.enabled
        or v_settings.confirmed_at is null
        or clock_timestamp() < v_settings.window_opens_at
        or clock_timestamp() >= v_settings.window_closes_at
        or not exists (
            select 1 from public.enrollment_programs
            where school_year_id = p_school_year_id
        )
    then
        raise exception 'enrollment_closed';
    end if;

    -- A retry returns what was accepted, even if the rules changed since.
    select * into v_application
    from public.enrollment_applications
    where school_year_id = p_school_year_id
      and idempotency_key = p_idempotency_key;

    if v_application.id is null then
        if p_preferred_batch_id is not null and not exists (
            select 1
            from public.batches as b
            join public.sections as s on s.id = b.section_id
            where b.id = p_preferred_batch_id
              and s.school_year_id = p_school_year_id
              and b.archived_at is null
              and s.archived_at is null
        ) then
            raise exception 'invalid_batch';
        end if;

        v_assessment := public.enrollment_age_assessment(
            p_school_year_id, p_child_birth_date
        );
        if v_assessment ->> 'result' <> 'eligible' then
            raise exception 'age_ineligible';
        end if;

        insert into public.enrollment_applications (
            daycare_id, school_year_id, reference, idempotency_key,
            child_first_name, child_last_name, child_birth_date, guardian_email,
            age_months, program_name, preferred_batch_id,
            age_cutoff_on, min_age_months, max_age_months
        )
        values (
            v_settings.daycare_id,
            p_school_year_id,
            'ENR-' || upper(left(replace(gen_random_uuid()::text, '-', ''), 12)),
            p_idempotency_key,
            btrim(p_child_first_name),
            btrim(p_child_last_name),
            p_child_birth_date,
            v_email,
            (v_assessment ->> 'age_months')::integer,
            v_assessment ->> 'program',
            p_preferred_batch_id,
            (v_assessment ->> 'age_cutoff_on')::date,
            (v_assessment ->> 'min_age_months')::integer,
            (v_assessment ->> 'max_age_months')::integer
        )
        on conflict (school_year_id, idempotency_key) do nothing
        returning * into v_application;

        if v_application.id is not null then
            insert into public.enrollment_application_requirements
                (application_id, code, label, kind)
            select v_application.id, code, label, kind
            from public.enrollment_requirements
            where school_year_id = p_school_year_id and is_required;
        else
            -- A concurrent retry inserted first.
            select * into v_application
            from public.enrollment_applications
            where school_year_id = p_school_year_id
              and idempotency_key = p_idempotency_key;
        end if;
    end if;

    if v_application.guardian_email is distinct from v_email
        or v_application.child_first_name is distinct from btrim(p_child_first_name)
        or v_application.child_last_name is distinct from btrim(p_child_last_name)
        or v_application.child_birth_date is distinct from p_child_birth_date
    then
        raise exception 'idempotency_conflict';
    end if;

    return jsonb_build_object(
        'reference', v_application.reference,
        'status', v_application.status,
        'age_months', v_application.age_months,
        'program', v_application.program_name,
        'missing_documents', (
            select coalesce(jsonb_agg(code order by code), '[]'::jsonb)
            from public.enrollment_application_requirements
            where application_id = v_application.id
              and kind = 'document' and satisfied_at is null
        ),
        'pending_verifications', (
            select coalesce(jsonb_agg(code order by code), '[]'::jsonb)
            from public.enrollment_application_requirements
            where application_id = v_application.id
              and kind = 'verification' and satisfied_at is null
        )
    );
end;
$function$;
