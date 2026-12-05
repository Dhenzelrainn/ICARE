-- One-time email codes for public enrollment. Only a keyed hash of a code is
-- stored. Challenges are for starting an application; tracking, corrections and
-- activation need their own purpose when they are built.

create table public.enrollment_email_challenges (
    id uuid primary key default gen_random_uuid(),
    email text not null,
    code_hash text not null,
    created_at timestamptz not null default now(),
    expires_at timestamptz not null,
    attempts integer not null default 0,
    consumed_at timestamptz
);

create index enrollment_email_challenges_email_idx
    on public.enrollment_email_challenges (email, created_at);

alter table public.enrollment_email_challenges enable row level security;
revoke all on table public.enrollment_email_challenges
    from public, anon, authenticated, service_role;

-- Null means intake is closed.
create function public.create_enrollment_email_challenge(p_email text, p_code_hash text)
returns uuid
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_email text := lower(btrim(p_email));
    v_id uuid;
begin
    if public.open_enrollment() is null then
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

-- Null means intake is closed. A failed try is counted, never raised.
create function public.verify_enrollment_email_code(p_challenge_id uuid, p_code_hash text)
returns boolean
language plpgsql
security definer
set search_path = ''
as $function$
declare
    v_challenge public.enrollment_email_challenges;
begin
    if public.open_enrollment() is null then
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

revoke all on function public.create_enrollment_email_challenge(text, text)
    from public, anon, authenticated, service_role;
revoke all on function public.verify_enrollment_email_code(uuid, text)
    from public, anon, authenticated, service_role;
grant execute on function public.create_enrollment_email_challenge(text, text) to service_role;
grant execute on function public.verify_enrollment_email_code(uuid, text) to service_role;
