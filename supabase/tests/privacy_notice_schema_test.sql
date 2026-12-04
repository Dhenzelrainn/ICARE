begin;
select plan(14);

-- Make the starting point independent of earlier local use; rolled back below.
update public.privacy_notice
set draft_body = null, current_version = null, revision = 0 where id;
alter table public.privacy_notice_versions disable trigger user;
delete from public.privacy_notice_versions where true;
alter table public.privacy_notice_versions enable trigger user;

select ok(
    (select relrowsecurity from pg_class where oid = name::regclass),
    name || ' has RLS enabled'
)
from unnest(array['public.privacy_notice', 'public.privacy_notice_versions']) as name;

select ok(
    not has_table_privilege(role_name, table_name, 'SELECT, INSERT, UPDATE, DELETE'),
    role_name || ' has no direct access to ' || table_name
)
from unnest(array['anon', 'authenticated', 'service_role']) as role_name,
     unnest(array['public.privacy_notice', 'public.privacy_notice_versions']) as table_name;

select is(
    (select count(*)::integer from public.privacy_notice_versions),
    0, 'no legal text is seeded'
);

select throws_ok(
    $$update public.privacy_notice set draft_body = repeat('x', 20001) where id$$,
    '23514', null, 'a draft longer than 20,000 characters is rejected'
);
select throws_ok(
    $$update public.privacy_notice set draft_body = E' \n ' where id$$,
    '23514', null, 'a blank draft is rejected'
);

insert into public.privacy_notice_versions (version, body, published_by)
values (1, repeat('é', 20000), 'f0000000-0000-4000-8000-000000000001');

select throws_ok(
    $$update public.privacy_notice_versions set body = 'changed' where version = 1$$,
    '55000', null, 'a published version cannot be edited'
);
select throws_ok(
    $$delete from public.privacy_notice_versions where version = 1$$,
    '55000', null, 'a published version cannot be deleted'
);
select throws_ok(
    $$update public.privacy_notice set current_version = 2 where id$$,
    '23503', null, 'the current pointer must name a published version'
);

select * from finish();
rollback;
