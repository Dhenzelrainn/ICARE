create table public.help_feedback_reports (
    id uuid primary key default gen_random_uuid(),
    reporter_id uuid not null
        references public.profiles (id) on delete cascade,
    category text not null,
    title text not null,
    description text not null,
    status text not null default 'new',
    created_at timestamptz not null default clock_timestamp(),
    updated_at timestamptz not null default clock_timestamp(),
    resolved_at timestamptz,
    constraint help_feedback_reports_category_check
        check (category in ('bug', 'ui_ux', 'feature_request')),
    constraint help_feedback_reports_status_check
        check (status in ('new', 'in_review', 'resolved')),
    constraint help_feedback_reports_title_check
        check (
            title !~ '^[[:space:]]*$'
            and title !~ '^[[:space:]]'
            and title !~ '[[:space:]]$'
            and char_length(title) between 1 and 160
        ),
    constraint help_feedback_reports_description_check
        check (
            description !~ '^[[:space:]]*$'
            and char_length(description) between 1 and 4000
        ),
    constraint help_feedback_reports_resolution_check
        check (
            (status = 'resolved' and resolved_at is not null)
            or (status <> 'resolved' and resolved_at is null)
        )
);

create index help_feedback_reports_created_idx
    on public.help_feedback_reports (created_at desc, id desc);
create index help_feedback_reports_reporter_created_idx
    on public.help_feedback_reports (reporter_id, created_at desc, id desc);
create index help_feedback_reports_status_created_idx
    on public.help_feedback_reports (status, created_at desc, id desc);

alter table public.help_feedback_reports enable row level security;
revoke all on table public.help_feedback_reports
    from public, anon, authenticated, service_role;
grant select, insert, update on table public.help_feedback_reports
    to service_role;

create function public.touch_help_feedback_report()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.updated_at := clock_timestamp();

    if new.status is distinct from old.status then
        if new.status = 'resolved' then
            new.resolved_at := clock_timestamp();
        else
            new.resolved_at := null;
        end if;
    end if;

    return new;
end;
$$;

revoke all on function public.touch_help_feedback_report()
    from public, anon, authenticated, service_role;

create trigger help_feedback_reports_touch_updated_at
    before update on public.help_feedback_reports
    for each row execute function public.touch_help_feedback_report();

create function public.delete_expired_help_feedback_reports()
returns bigint
language plpgsql
security definer
set search_path = ''
as $$
declare
    deleted_count bigint;
begin
    delete from public.help_feedback_reports
    where status = 'resolved'
        and resolved_at <= clock_timestamp() - interval '180 days';

    get diagnostics deleted_count = row_count;
    return deleted_count;
end;
$$;

revoke all on function public.delete_expired_help_feedback_reports()
    from public, anon, authenticated, service_role;

select cron.schedule(
    'icare-help-feedback-retention',
    '41 3 * * *',
    $$select public.delete_expired_help_feedback_reports()$$
);
