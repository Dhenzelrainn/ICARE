-- Admin approval and rejection of enrollment applications. Approval reserves one
-- seat in a batch; no student record or account is created here.

alter table public.enrollment_applications
    add column assigned_batch_id uuid,
    add column decision_reason text
        constraint enrollment_applications_reason_length_check
            check (char_length(decision_reason) between 1 and 500),
    add column decided_by uuid,
    add column decided_at timestamptz,
    add constraint enrollment_applications_assigned_batch_fkey
        foreign key (assigned_batch_id, daycare_id)
        references public.batches (id, daycare_id)
        on delete restrict;

create index enrollment_applications_assigned_batch_idx
    on public.enrollment_applications (assigned_batch_id)
    where assigned_batch_id is not null;

alter table public.enrollment_audit_events
    drop constraint enrollment_audit_events_action_check,
    add constraint enrollment_audit_events_action_check
        check (action in ('settings.saved', 'application.approved', 'application.rejected'));

-- Capacity less approved applications and students still placed in the batch.
create function public.enrollment_batch_slots_left(p_batch_id uuid)
returns integer
language sql
stable
security definer
set search_path = ''
as $function$
    select case when b.capacity is not null then greatest(0, b.capacity
        - (select count(*) from public.enrollment_applications as a
           where a.assigned_batch_id = b.id and a.status = 'Approved')
        - (select count(*) from public.student_batch_placements as p
           where p.batch_id = b.id
             and (p.ends_on is null or p.ends_on >= (now() at time zone d.timezone_name)::date))
    )::integer end
    from public.batches as b
    join public.daycares as d on d.id = b.daycare_id
    where b.id = p_batch_id
$function$;

create function public.decide_enrollment_application(
    p_actor_id uuid,
    p_application_id uuid,
    p_revision integer,
    p_decision text,
    p_batch_id uuid,
    p_reason text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_daycare uuid := public.enrollment_admin_daycare(p_actor_id);
    v_application public.enrollment_applications%rowtype;
    v_reason text;
    v_batch uuid;
    v_status text;
begin
    select * into v_application
    from public.enrollment_applications
    where id = p_application_id and daycare_id = v_daycare
    for update;

    if not found then
        raise exception 'not_found';
    end if;
    if v_application.status <> 'Pending Review' then
        raise exception 'already_decided';
    end if;
    if v_application.revision is distinct from p_revision then
        raise exception 'stale_application';
    end if;

    if p_decision = 'approve' then
        -- The batch stays locked until commit, so two approvals cannot share a seat.
        select b.id into v_batch
        from public.batches as b
        join public.sections as s on s.id = b.section_id
        where b.id = p_batch_id
          and b.daycare_id = v_daycare
          and s.school_year_id = v_application.school_year_id
          and b.archived_at is null and s.archived_at is null
          and b.session_period is not null and b.capacity is not null
        for update of b;

        if v_batch is null then
            raise exception 'invalid_batch';
        end if;
        if public.enrollment_batch_slots_left(v_batch) <= 0 then
            raise exception 'no_slots';
        end if;
        v_status := 'Approved';
    elsif p_decision = 'reject' then
        v_reason := btrim(coalesce(p_reason, ''), E' \t\r\n');
        if char_length(v_reason) not between 1 and 500 then
            raise exception 'reason_required';
        end if;
        v_status := 'Rejected';
    else
        raise exception 'invalid_application';
    end if;

    update public.enrollment_applications
    set status = v_status,
        revision = revision + 1,
        assigned_batch_id = v_batch,
        decision_reason = v_reason,
        decided_by = p_actor_id,
        decided_at = clock_timestamp()
    where id = v_application.id;

    -- IDs only: no applicant data or reason in the audit trail.
    insert into public.enrollment_audit_events
        (daycare_id, school_year_id, actor_id, action, detail)
    values (v_daycare, v_application.school_year_id, p_actor_id,
        'application.' || lower(v_status),
        jsonb_build_object('application_id', v_application.id, 'batch_id', v_batch));

    return jsonb_build_object('status', v_status, 'revision', v_application.revision + 1);
end;
$function$;

-- Same as before, plus the batches an Admin can choose from.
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
    select to_jsonb(a) - 'idempotency_key' - 'daycare_id' - 'preferred_batch_id' - 'decided_by'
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

revoke all on function public.enrollment_batch_slots_left(uuid)
    from public, anon, authenticated, service_role;
revoke all on function public.decide_enrollment_application(uuid, uuid, integer, text, uuid, text)
    from public, anon, authenticated, service_role;
grant execute on function public.decide_enrollment_application(uuid, uuid, integer, text, uuid, text)
    to service_role;
