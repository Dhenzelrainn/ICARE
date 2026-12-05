-- Admin enrollment settings: school year, intake window, age rules,
-- requirements and AM/PM batch capacity, saved and audited in one step.

alter table public.batches
    add column capacity integer
        constraint batches_capacity_check check (capacity between 0 and 1000);

alter table public.enrollment_settings
    add column revision integer not null default 1 check (revision > 0);

create table public.enrollment_audit_events (
    id uuid primary key default gen_random_uuid(),
    daycare_id uuid not null references public.daycares (id) on delete restrict,
    school_year_id uuid not null,
    actor_id uuid not null,
    action text not null check (action in ('settings.saved')),
    -- Configuration only. No applicant or guardian data belongs here.
    detail jsonb not null,
    occurred_at timestamptz not null default clock_timestamp()
);

create index enrollment_audit_events_daycare_idx
    on public.enrollment_audit_events (daycare_id, occurred_at);

alter table public.enrollment_audit_events enable row level security;
revoke all on table public.enrollment_audit_events
    from public, anon, authenticated, service_role;

create function public.enrollment_admin_daycare(p_actor_id uuid)
returns uuid
language plpgsql
stable
set search_path = ''
as $function$
declare
    v_daycare uuid;
begin
    select daycare_id into v_daycare
    from public.profiles
    where id = p_actor_id and role = 'Admin' and status = 'active';

    if v_daycare is null then
        raise exception 'not_admin';
    end if;
    return v_daycare;
end;
$function$;

create function public.get_enrollment_admin_settings(p_actor_id uuid)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $function$
declare
    v_daycare uuid := public.enrollment_admin_daycare(p_actor_id);
    v_zone text;
begin
    select timezone_name into v_zone from public.daycares where id = v_daycare;

    return jsonb_build_object(
        'timezone', v_zone,
        'years', (
            select coalesce(jsonb_agg(jsonb_build_object(
                'school_year_id', y.id,
                'name', y.name,
                'starts_on', y.starts_on,
                'ends_on', y.ends_on,
                'revision', coalesce(s.revision, 0),
                'age_cutoff_on', s.age_cutoff_on,
                'opens_at', to_char(s.window_opens_at at time zone v_zone, 'YYYY-MM-DD"T"HH24:MI'),
                'closes_at', to_char(s.window_closes_at at time zone v_zone, 'YYYY-MM-DD"T"HH24:MI'),
                'eligibility_contact', s.eligibility_contact,
                'enabled', coalesce(s.enabled, false),
                'confirmed', s.confirmed_at is not null,
                'programs', (
                    select coalesce(jsonb_agg(jsonb_build_object(
                        'name', p.name,
                        'min_age_months', p.min_age_months,
                        'max_age_months', p.max_age_months
                    ) order by p.min_age_months), '[]'::jsonb)
                    from public.enrollment_programs as p
                    where p.school_year_id = y.id
                ),
                'requirements', (
                    select coalesce(jsonb_agg(jsonb_build_object(
                        'code', r.code,
                        'label', r.label,
                        'kind', r.kind,
                        'is_required', r.is_required
                    ) order by r.code), '[]'::jsonb)
                    from public.enrollment_requirements as r
                    where r.school_year_id = y.id
                ),
                'batches', (
                    select coalesce(jsonb_agg(jsonb_build_object(
                        'id', b.id,
                        'section', c.name,
                        'name', b.name,
                        'session_period', b.session_period,
                        'capacity', b.capacity
                    ) order by c.name, b.name), '[]'::jsonb)
                    from public.batches as b
                    join public.sections as c on c.id = b.section_id
                    where c.school_year_id = y.id
                      and b.archived_at is null and c.archived_at is null
                )
            ) order by y.starts_on desc, y.name), '[]'::jsonb)
            from public.school_years as y
            left join public.enrollment_settings as s on s.school_year_id = y.id
            where y.daycare_id = v_daycare and y.archived_at is null
        )
    );
end;
$function$;

-- p_expected_revision is 0 for a year that has no enrollment settings yet.
create function public.save_enrollment_settings(
    p_actor_id uuid,
    p_school_year_id uuid,
    p_expected_revision integer,
    p_settings jsonb
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_daycare uuid := public.enrollment_admin_daycare(p_actor_id);
    v_zone text;
    v_year uuid := p_school_year_id;
    v_revision integer;
    v_enabled boolean;
    v_confirmed boolean;
    v_opens timestamptz;
    v_closes timestamptz;
    v_batch jsonb;
    v_section uuid;
begin
    select timezone_name into v_zone from public.daycares where id = v_daycare;

    -- One save at a time, so two years cannot be opened side by side.
    perform pg_advisory_xact_lock(hashtext('save_enrollment_settings'));

    v_enabled := (p_settings ->> 'enabled')::boolean;
    v_confirmed := (p_settings ->> 'confirmed')::boolean;
    v_opens := (p_settings ->> 'opens_at')::timestamp at time zone v_zone;
    v_closes := (p_settings ->> 'closes_at')::timestamp at time zone v_zone;

    if v_enabled and not v_confirmed then
        raise exception 'not_confirmed';
    end if;
    if v_enabled and jsonb_array_length(p_settings -> 'programs') = 0 then
        raise exception 'program_required';
    end if;

    if v_year is null then
        insert into public.school_years (daycare_id, name, starts_on, ends_on)
        values (
            v_daycare,
            btrim(p_settings ->> 'name'),
            (p_settings ->> 'starts_on')::date,
            (p_settings ->> 'ends_on')::date
        )
        returning id into v_year;
    else
        update public.school_years
        set name = btrim(p_settings ->> 'name'),
            starts_on = (p_settings ->> 'starts_on')::date,
            ends_on = (p_settings ->> 'ends_on')::date
        where id = v_year and daycare_id = v_daycare and archived_at is null;
        if not found then
            raise exception 'not_found';
        end if;
    end if;

    -- Locking the row makes in-flight submissions finish first.
    select revision into v_revision
    from public.enrollment_settings
    where school_year_id = v_year
    for update;

    if coalesce(v_revision, 0) is distinct from p_expected_revision then
        raise exception 'stale_settings';
    end if;

    if v_enabled and exists (
        select 1 from public.enrollment_settings as s
        where s.school_year_id <> v_year
          and s.enabled
          and s.window_opens_at < v_closes
          and s.window_closes_at > v_opens
    ) then
        raise exception 'another_year_open';
    end if;

    insert into public.enrollment_settings as s (
        school_year_id, daycare_id, age_cutoff_on, window_opens_at,
        window_closes_at, enabled, confirmed_at, eligibility_contact
    )
    values (
        v_year,
        v_daycare,
        (p_settings ->> 'age_cutoff_on')::date,
        v_opens,
        v_closes,
        v_enabled,
        case when v_confirmed then now() end,
        nullif(btrim(p_settings ->> 'eligibility_contact'), '')
    )
    on conflict (school_year_id) do update
    set age_cutoff_on = excluded.age_cutoff_on,
        window_opens_at = excluded.window_opens_at,
        window_closes_at = excluded.window_closes_at,
        enabled = excluded.enabled,
        -- Keep the first confirmation time while it stays confirmed.
        confirmed_at = case
            when excluded.confirmed_at is not null
                then coalesce(s.confirmed_at, excluded.confirmed_at)
        end,
        eligibility_contact = excluded.eligibility_contact,
        revision = s.revision + 1
    returning revision into v_revision;

    delete from public.enrollment_programs where school_year_id = v_year;
    insert into public.enrollment_programs
        (school_year_id, name, min_age_months, max_age_months)
    select v_year, btrim(p.name), p.min_age_months, p.max_age_months
    from jsonb_to_recordset(p_settings -> 'programs')
        as p(name text, min_age_months integer, max_age_months integer);

    delete from public.enrollment_requirements where school_year_id = v_year;
    insert into public.enrollment_requirements
        (school_year_id, code, label, kind, is_required)
    select v_year, r.code, btrim(r.label), r.kind, r.is_required
    from jsonb_to_recordset(p_settings -> 'requirements')
        as r(code text, label text, kind text, is_required boolean);

    -- Batches are shared with placements: add or adjust, never remove here.
    for v_batch in select * from jsonb_array_elements(p_settings -> 'batches') loop
        if v_batch ->> 'id' is not null then
            update public.batches as b
            set session_period = v_batch ->> 'session_period',
                capacity = (v_batch ->> 'capacity')::integer
            from public.sections as c
            where b.id = (v_batch ->> 'id')::uuid
              and c.id = b.section_id
              and c.school_year_id = v_year
              and b.daycare_id = v_daycare;
            if not found then
                raise exception 'not_found';
            end if;
        else
            insert into public.sections (daycare_id, school_year_id, name)
            values (v_daycare, v_year, btrim(v_batch ->> 'section'))
            on conflict (school_year_id, name) do nothing;

            select id into v_section
            from public.sections
            where school_year_id = v_year and name = btrim(v_batch ->> 'section');

            insert into public.batches
                (daycare_id, section_id, name, session_period, capacity)
            values (
                v_daycare,
                v_section,
                btrim(v_batch ->> 'name'),
                v_batch ->> 'session_period',
                (v_batch ->> 'capacity')::integer
            );
        end if;
    end loop;

    insert into public.enrollment_audit_events
        (daycare_id, school_year_id, actor_id, action, detail)
    values (v_daycare, v_year, p_actor_id, 'settings.saved', p_settings);

    return jsonb_build_object('school_year_id', v_year, 'revision', v_revision);
exception
    when unique_violation then
        raise exception 'duplicate_name';
    when exclusion_violation then
        raise exception 'overlapping_programs';
    when check_violation or not_null_violation or data_exception then
        raise exception 'invalid_settings';
end;
$function$;

revoke all on function public.enrollment_admin_daycare(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.get_enrollment_admin_settings(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.save_enrollment_settings(uuid, uuid, integer, jsonb)
    from public, anon, authenticated, service_role;
grant execute on function public.get_enrollment_admin_settings(uuid) to service_role;
grant execute on function public.save_enrollment_settings(uuid, uuid, integer, jsonb)
    to service_role;
