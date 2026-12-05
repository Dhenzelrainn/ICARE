-- Centralized enrollment, first database slice: per-school-year settings,
-- submission with age evaluation and missing-requirement flags, Admin reads.
-- Class dates are school_years.starts_on / ends_on.

alter table public.batches
    add column session_period text
        constraint batches_session_period_check
            check (session_period in ('AM', 'PM'));

grant insert (session_period) on table public.batches to authenticated;
grant update (session_period) on table public.batches to authenticated;

-- Intake is open only when enabled, municipality-confirmed and inside the
-- window. No client role can write these columns.
create table public.enrollment_settings (
    school_year_id uuid primary key,
    daycare_id uuid not null,
    age_cutoff_on date not null,
    window_opens_at timestamptz not null,
    window_closes_at timestamptz not null,
    enabled boolean not null default false,
    confirmed_at timestamptz,
    constraint enrollment_settings_window_check
        check (window_opens_at < window_closes_at),
    constraint enrollment_settings_school_year_daycare_fkey
        foreign key (school_year_id, daycare_id)
        references public.school_years (id, daycare_id)
        on delete restrict
);

create table public.enrollment_programs (
    id uuid primary key default gen_random_uuid(),
    school_year_id uuid not null
        references public.enrollment_settings (school_year_id) on delete cascade,
    name text not null check (btrim(name) <> ''),
    min_age_months integer not null check (min_age_months >= 0),
    max_age_months integer not null,
    constraint enrollment_programs_range_check
        check (min_age_months <= max_age_months),
    constraint enrollment_programs_no_overlap
        exclude using gist (
            school_year_id with =,
            int4range(min_age_months, max_age_months, '[]') with &&
        )
);

create table public.enrollment_requirements (
    school_year_id uuid not null
        references public.enrollment_settings (school_year_id) on delete cascade,
    code text not null check (code ~ '^[a-z][a-z0-9_]*$'),
    label text not null check (btrim(label) <> ''),
    kind text not null check (kind in ('document', 'verification')),
    is_required boolean not null default false,
    primary key (school_year_id, code)
);

-- The applicant fields are the minimum this slice needs; the full field list
-- is still pending approval.
create table public.enrollment_applications (
    id uuid primary key default gen_random_uuid(),
    daycare_id uuid not null,
    school_year_id uuid not null,
    reference text not null unique,
    idempotency_key uuid not null,
    status text not null default 'Pending Review'
        check (status in (
            'Pending Review', 'Under Review', 'Requires Correction',
            'Approved', 'Rejected', 'Enrolled', 'Withdrawn'
        )),
    revision integer not null default 1 check (revision > 0),
    child_first_name text not null check (btrim(child_first_name) <> ''),
    child_last_name text not null check (btrim(child_last_name) <> ''),
    child_birth_date date not null,
    guardian_email text not null check (guardian_email ~ '^[^@[:space:]]+@[^@[:space:]]+$'),
    -- Snapshots, so a later settings change does not rewrite a submission.
    age_months integer not null,
    program_name text,
    preferred_batch_id uuid,
    submitted_at timestamptz not null default now(),
    constraint enrollment_applications_birth_date_check
        check (isfinite(child_birth_date) and child_birth_date <= submitted_at::date),
    constraint enrollment_applications_retry_unique
        unique (school_year_id, idempotency_key),
    constraint enrollment_applications_settings_fkey
        foreign key (school_year_id)
        references public.enrollment_settings (school_year_id)
        on delete restrict,
    constraint enrollment_applications_school_year_daycare_fkey
        foreign key (school_year_id, daycare_id)
        references public.school_years (id, daycare_id)
        on delete restrict,
    constraint enrollment_applications_batch_daycare_fkey
        foreign key (preferred_batch_id, daycare_id)
        references public.batches (id, daycare_id)
        on delete restrict
);

create index enrollment_applications_queue_idx
    on public.enrollment_applications (daycare_id, status, submitted_at);

-- The required items at submission time. Documents are received; verification
-- steps are completed by an Admin. Both are open while satisfied_at is null.
create table public.enrollment_application_requirements (
    application_id uuid not null
        references public.enrollment_applications (id) on delete cascade,
    code text not null,
    label text not null,
    kind text not null check (kind in ('document', 'verification')),
    satisfied_at timestamptz,
    primary key (application_id, code)
);

alter table public.enrollment_settings enable row level security;
alter table public.enrollment_programs enable row level security;
alter table public.enrollment_requirements enable row level security;
alter table public.enrollment_applications enable row level security;
alter table public.enrollment_application_requirements enable row level security;

revoke all on table
    public.enrollment_settings,
    public.enrollment_programs,
    public.enrollment_requirements,
    public.enrollment_applications,
    public.enrollment_application_requirements
    from public, anon, authenticated, service_role;

grant select on table
    public.enrollment_settings,
    public.enrollment_programs,
    public.enrollment_requirements,
    public.enrollment_applications,
    public.enrollment_application_requirements
    to authenticated;

create policy enrollment_settings_select_admin
    on public.enrollment_settings for select to authenticated
    using (exists (
        select 1 from public.profiles as p
        where p.id = (select auth.uid()) and p.status = 'active'
          and p.role = 'Admin' and p.daycare_id = enrollment_settings.daycare_id
    ));

-- Each child policy relies on the settings policy above.
create policy enrollment_programs_select_admin
    on public.enrollment_programs for select to authenticated
    using (exists (
        select 1 from public.enrollment_settings as s
        where s.school_year_id = enrollment_programs.school_year_id
    ));

create policy enrollment_requirements_select_admin
    on public.enrollment_requirements for select to authenticated
    using (exists (
        select 1 from public.enrollment_settings as s
        where s.school_year_id = enrollment_requirements.school_year_id
    ));

create policy enrollment_applications_select_admin
    on public.enrollment_applications for select to authenticated
    using (exists (
        select 1 from public.profiles as p
        where p.id = (select auth.uid()) and p.status = 'active'
          and p.role = 'Admin' and p.daycare_id = enrollment_applications.daycare_id
    ));

create policy enrollment_application_requirements_select_admin
    on public.enrollment_application_requirements for select to authenticated
    using (exists (
        select 1 from public.enrollment_applications as a
        where a.id = enrollment_application_requirements.application_id
    ));

-- Server-only. The caller must already have verified the guardian's email.
create function public.submit_enrollment_application(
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
    v_months integer;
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
    then
        raise exception 'enrollment_closed';
    end if;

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

    -- Completed calendar months at the cutoff, never at submission time.
    v_months := extract(year from age(v_settings.age_cutoff_on, p_child_birth_date))::integer * 12
        + extract(month from age(v_settings.age_cutoff_on, p_child_birth_date))::integer;

    insert into public.enrollment_applications (
        daycare_id, school_year_id, reference, idempotency_key,
        child_first_name, child_last_name, child_birth_date, guardian_email,
        age_months, program_name, preferred_batch_id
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
        v_months,
        (
            select name from public.enrollment_programs
            where school_year_id = p_school_year_id
              and v_months between min_age_months and max_age_months
        ),
        p_preferred_batch_id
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
        select * into v_application
        from public.enrollment_applications
        where school_year_id = p_school_year_id
          and idempotency_key = p_idempotency_key;

        if v_application.guardian_email is distinct from v_email
            or v_application.child_first_name is distinct from btrim(p_child_first_name)
            or v_application.child_last_name is distinct from btrim(p_child_last_name)
            or v_application.child_birth_date is distinct from p_child_birth_date
        then
            raise exception 'idempotency_conflict';
        end if;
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

revoke all on function public.submit_enrollment_application(uuid, uuid, text, text, date, text, uuid)
    from public, anon, authenticated, service_role;
grant execute on function public.submit_enrollment_application(uuid, uuid, text, text, date, text, uuid)
    to service_role;
