create table public.announcements (
    id uuid primary key default gen_random_uuid(),
    title text not null check (length(title) between 1 and 160),
    body text not null check (length(body) between 1 and 10000),
    status text not null default 'draft'
        check (status in ('draft', 'scheduled', 'published', 'expired', 'archived')),
    author_id uuid references public.profiles (id) on delete set null,
    scheduled_at timestamptz,
    published_at timestamptz,
    expires_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    check (title = btrim(title) and body = btrim(body)),
    check (
        (status = 'scheduled' and scheduled_at is not null and published_at is null)
        or (
            status in ('published', 'expired', 'archived')
            and scheduled_at is not null
            and published_at is not null
        )
        or (
            status in ('published', 'expired', 'archived')
            and scheduled_at is null
            and published_at is not null
        )
        or (
            status = 'draft'
            and scheduled_at is null
            and published_at is null
        )
    ),
    check (
        expires_at is null
        or coalesce(scheduled_at, published_at) is null
        or expires_at > coalesce(scheduled_at, published_at)
    )
);

create index announcements_status_created_idx
    on public.announcements (status, created_at desc, id desc);
create index announcements_scheduled_idx
    on public.announcements (scheduled_at)
    where status = 'scheduled';
create index announcements_expiration_idx
    on public.announcements (expires_at)
    where status = 'published' and expires_at is not null;

create table public.announcement_attachments (
    id uuid primary key default gen_random_uuid(),
    announcement_id uuid not null
        references public.announcements (id) on delete cascade,
    filename text not null check (length(filename) between 1 and 255),
    mime_type text not null
        check (mime_type in ('image/jpeg', 'image/png', 'image/webp', 'application/pdf')),
    size_bytes bigint not null check (size_bytes between 1 and 10485760),
    object_path text not null unique,
    created_at timestamptz not null default now()
);

create index announcement_attachments_announcement_idx
    on public.announcement_attachments (announcement_id, id);

create table public.announcement_notifications (
    id uuid primary key default gen_random_uuid(),
    announcement_id uuid not null
        references public.announcements (id) on delete cascade,
    profile_id uuid not null
        references public.profiles (id) on delete cascade,
    created_at timestamptz not null default now(),
    read_at timestamptz,
    unique (announcement_id, profile_id)
);

create index announcement_notifications_unread_idx
    on public.announcement_notifications (profile_id, created_at desc)
    where read_at is null;

alter table public.announcements enable row level security;
alter table public.announcement_attachments enable row level security;
alter table public.announcement_notifications enable row level security;

revoke all on public.announcements, public.announcement_attachments,
    public.announcement_notifications from public, anon, authenticated, service_role;
grant select, insert, update, delete on public.announcements to service_role;
grant select, insert, update, delete on public.announcement_attachments to service_role;
grant select, insert, update, delete on public.announcement_notifications to service_role;

create function public.notify_announcement_published()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    if new.status = 'published'
        and (tg_op = 'INSERT' or old.status is distinct from new.status)
    then
        insert into public.announcement_notifications (announcement_id, profile_id)
        select new.id, profile.id
        from public.profiles as profile
        where profile.status = 'active'
            and profile.role in ('SuperAdmin', 'Admin', 'Teacher', 'Student')
        on conflict (announcement_id, profile_id) do nothing;
    end if;
    return new;
end;
$$;

revoke all on function public.notify_announcement_published()
    from public, anon, authenticated, service_role;

create trigger announcements_notify_published
    after insert or update of status on public.announcements
    for each row execute function public.notify_announcement_published();

create function public.process_announcement_lifecycle()
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
    transition_count integer;
    expired_count integer;
begin
    update public.announcements
    set status = 'published',
        published_at = scheduled_at,
        updated_at = clock_timestamp()
    where status = 'scheduled'
        and scheduled_at <= clock_timestamp();
    get diagnostics transition_count = row_count;

    update public.announcements
    set status = 'expired',
        updated_at = clock_timestamp()
    where status = 'published'
        and expires_at <= clock_timestamp();
    get diagnostics expired_count = row_count;

    return transition_count + expired_count;
end;
$$;

revoke all on function public.process_announcement_lifecycle()
    from public, anon, authenticated, service_role;
grant execute on function public.process_announcement_lifecycle() to service_role;

select cron.schedule(
    'icare-announcement-lifecycle',
    '* * * * *',
    $$select public.process_announcement_lifecycle()$$
);

insert into storage.buckets (
    id,
    name,
    public,
    file_size_limit,
    allowed_mime_types
)
values (
    'announcement-attachments',
    'announcement-attachments',
    false,
    52428800,
    array['image/jpeg', 'image/png', 'image/webp', 'application/pdf']
);
