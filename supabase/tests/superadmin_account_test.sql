begin;

select plan(36);

insert into auth.users (id, email)
select ('ac000000-0000-4000-8000-00000000000' || n)::uuid,
       'account-' || n || '@example.test'
from generate_series(1, 4) as n;

insert into public.profiles (id, username, role, status, daycare_id)
values
    ('ac000000-0000-4000-8000-000000000001', 'account.owner', 'SuperAdmin', 'active', null),
    ('ac000000-0000-4000-8000-000000000002', 'account.other', 'SuperAdmin', 'active', null),
    ('ac000000-0000-4000-8000-000000000003', 'account.inactive', 'SuperAdmin', 'inactive', null);

insert into public.daycares (id, name, timezone_name)
values ('ac000000-0000-4000-8000-0000000000dc', 'Account Daycare', 'Asia/Manila');

insert into public.profiles (id, username, role, status, daycare_id)
values ('ac000000-0000-4000-8000-000000000004', 'account.admin', 'Admin', 'active', 'ac000000-0000-4000-8000-0000000000dc');

select is(
    public.get_superadmin_account('ac000000-0000-4000-8000-000000000001'),
    '{"first_name":"","middle_name":"","last_name":"","contact_number":"","contact_email":"","photo_path":null,"cover_path":null,"version":0}'::jsonb,
    'an account without a saved row reads as empty'
);

select is(
    public.save_superadmin_account(
        'ac000000-0000-4000-8000-000000000001', 0,
        'Ana', 'Cruz', 'Reyes', '+63 917 000 0000', 'ana@example.test', 'keep', null, 'keep', null
    ),
    '{"first_name":"Ana","middle_name":"Cruz","last_name":"Reyes","contact_number":"+63 917 000 0000","contact_email":"ana@example.test","photo_path":null,"cover_path":null,"version":1}'::jsonb,
    'the first save creates the row'
);

select is(
    public.get_superadmin_account('ac000000-0000-4000-8000-000000000002') ->> 'first_name',
    '',
    'another Super Admin keeps their own empty record'
);

select is(
    (select email from auth.users where id = 'ac000000-0000-4000-8000-000000000001'),
    'account-1@example.test',
    'the sign-in email is unchanged'
);

select throws_ok(
    $$select public.save_superadmin_account('ac000000-0000-4000-8000-000000000001', 0, 'Stale', '', '', '', '', 'keep', null, 'keep', null)$$,
    'P0001', null, 'a stale version is rejected'
);

select throws_ok(
    $$select public.get_superadmin_account('ac000000-0000-4000-8000-000000000004')$$,
    '42501', null, 'an Admin cannot read an account'
);

select throws_ok(
    $$select public.save_superadmin_account('ac000000-0000-4000-8000-000000000003', 0, 'X', '', '', '', '', 'keep', null, 'keep', null)$$,
    '42501', null, 'an inactive Super Admin cannot save'
);

select throws_ok(
    $$select public.save_superadmin_account('ac000000-0000-4000-8000-000000000001', 1, repeat('a', 61), '', '', '', '', 'keep', null, 'keep', null)$$,
    '23514', null, 'the name length is bounded'
);

select is(
    public.save_superadmin_account(
        'ac000000-0000-4000-8000-000000000001', 1, '', '', '', '', '', 'keep', null, 'keep', null
    ) ->> 'first_name',
    '',
    'optional values can be cleared'
);

-- Photo staging, replacement, removal, and cleanup. The version is now 2.
select throws_ok(
    $$select public.save_superadmin_account('ac000000-0000-4000-8000-000000000001', 2, '', '', '', '', '', 'replace', 'ac000000-0000-4000-8000-000000000001/never-staged.png', 'keep', null)$$,
    '22023', null, 'an unstaged object cannot become the photo'
);

select throws_ok(
    $$select public.stage_superadmin_photo('ac000000-0000-4000-8000-000000000001', 'ac000000-0000-4000-8000-000000000002/theirs.png')$$,
    '22023', null, 'a Super Admin cannot stage under another folder'
);

select lives_ok(
    $$select public.stage_superadmin_photo('ac000000-0000-4000-8000-000000000001', 'ac000000-0000-4000-8000-000000000001/first.png')$$,
    'staging an own object works'
);

select is(
    public.list_superadmin_photo_cleanup('ac000000-0000-4000-8000-000000000001'),
    '[]'::jsonb,
    'a freshly staged object is not swept'
);

select is(
    public.save_superadmin_account(
        'ac000000-0000-4000-8000-000000000001', 2, '', '', '', '', '', 'replace',
        'ac000000-0000-4000-8000-000000000001/first.png', 'keep', null
    ) ->> 'photo_path',
    'ac000000-0000-4000-8000-000000000001/first.png',
    'a staged object becomes the photo'
);

select is(
    public.save_superadmin_account(
        'ac000000-0000-4000-8000-000000000001', 3, 'Ana', '', '', '', '', 'keep', null, 'keep', null
    ) ->> 'photo_path',
    'ac000000-0000-4000-8000-000000000001/first.png',
    'saving details keeps the photo'
);

select public.stage_superadmin_photo(
    'ac000000-0000-4000-8000-000000000001',
    'ac000000-0000-4000-8000-000000000001/second.png'
);

select throws_ok(
    $$select public.save_superadmin_account('ac000000-0000-4000-8000-000000000001', 3, 'Ana', '', '', '', '', 'replace', 'ac000000-0000-4000-8000-000000000001/second.png', 'keep', null)$$,
    'P0001', null, 'a stale replacement is rejected'
);

select throws_ok(
    $$select public.save_superadmin_account('ac000000-0000-4000-8000-000000000001', 3, 'Ana', '', '', '', '', 'remove', null, 'keep', null)$$,
    'P0001', null, 'a stale removal is rejected'
);

select is(
    public.get_superadmin_account('ac000000-0000-4000-8000-000000000001') ->> 'photo_path',
    'ac000000-0000-4000-8000-000000000001/first.png',
    'rejected requests leave the photo in place'
);

select public.save_superadmin_account(
    'ac000000-0000-4000-8000-000000000001', 4, 'Ana', '', '', '', '', 'replace',
    'ac000000-0000-4000-8000-000000000001/second.png', 'keep', null
);

select is(
    public.list_superadmin_photo_cleanup('ac000000-0000-4000-8000-000000000001'),
    '["ac000000-0000-4000-8000-000000000001/first.png"]'::jsonb,
    'the replaced object is queued for cleanup, the current one is not'
);

select is(
    public.list_superadmin_photo_cleanup('ac000000-0000-4000-8000-000000000002'),
    '[]'::jsonb,
    'another Super Admin sees no cleanup work'
);

select is(
    public.finish_superadmin_photo_cleanup(
        'ac000000-0000-4000-8000-000000000001',
        array['ac000000-0000-4000-8000-000000000001/first.png']
    ),
    1,
    'finishing cleanup removes the queue entry'
);

select public.save_superadmin_account(
    'ac000000-0000-4000-8000-000000000001', 5, 'Ana', '', '', '', '', 'remove', null, 'keep', null
);

select is(
    public.get_superadmin_account('ac000000-0000-4000-8000-000000000001') -> 'photo_path',
    'null'::jsonb,
    'removal clears the photo'
);

select is(
    public.list_superadmin_photo_cleanup('ac000000-0000-4000-8000-000000000001'),
    '["ac000000-0000-4000-8000-000000000001/second.png"]'::jsonb,
    'the removed object is queued for cleanup'
);

select is(
    (select public from storage.buckets where id = 'superadmin-profile-photos'),
    false,
    'the photo bucket is private'
);

select ok(
    not has_table_privilege('authenticated', 'public.superadmin_profiles', 'select')
    and not has_table_privilege('anon', 'public.superadmin_profiles', 'select')
    and not has_table_privilege('service_role', 'public.superadmin_profiles', 'update'),
    'no role reads or writes the table directly'
);

select ok(
    (select relrowsecurity from pg_class where oid = 'public.superadmin_profiles'::regclass)
    and (select relrowsecurity from pg_class where oid = 'public.superadmin_photo_cleanup'::regclass),
    'RLS is enabled on both tables'
);

select ok(
    not has_function_privilege('authenticated', 'public.get_superadmin_account(uuid)', 'execute')
    and not has_function_privilege('anon', 'public.save_superadmin_account(uuid,bigint,text,text,text,text,text,text,text,text,text)', 'execute')
    and not has_function_privilege('authenticated', 'public.save_superadmin_account(uuid,bigint,text,text,text,text,text,text,text,text,text)', 'execute'),
    'browser roles cannot call the account functions'
);

select ok(
    has_function_privilege('service_role', 'public.get_superadmin_account(uuid)', 'execute')
    and has_function_privilege('service_role', 'public.save_superadmin_account(uuid,bigint,text,text,text,text,text,text,text,text,text)', 'execute'),
    'the server role can call them'
);

-- Cover photo. The version is now 6.
select public.stage_superadmin_photo(
    'ac000000-0000-4000-8000-000000000001',
    'ac000000-0000-4000-8000-000000000001/cover.png'
);

select throws_ok(
    $$select public.save_superadmin_account('ac000000-0000-4000-8000-000000000001', 6, '', '', '', '', '', 'replace', 'ac000000-0000-4000-8000-000000000001/cover.png', 'replace', 'ac000000-0000-4000-8000-000000000001/cover.png')$$,
    '22023', null, 'one object cannot be both photo and cover'
);

select is(
    public.save_superadmin_account(
        'ac000000-0000-4000-8000-000000000001', 6, '', '', '', '', '', 'keep', null,
        'replace', 'ac000000-0000-4000-8000-000000000001/cover.png'
    ) ->> 'cover_path',
    'ac000000-0000-4000-8000-000000000001/cover.png',
    'a staged object becomes the cover'
);

select is(
    public.save_superadmin_account(
        'ac000000-0000-4000-8000-000000000001', 7, '', '', '', '', '', 'keep', null, 'remove', null
    ) -> 'cover_path',
    'null'::jsonb,
    'the cover can be removed'
);

select ok(
    public.list_superadmin_photo_cleanup('ac000000-0000-4000-8000-000000000001')
        ? 'ac000000-0000-4000-8000-000000000001/cover.png',
    'the removed cover is queued for cleanup'
);

-- Deactivation. Only the two fixture Super Admins stay active here.
update public.profiles set status = 'inactive'
where role = 'SuperAdmin' and id::text not like 'ac000000-%';

select throws_ok(
    $$select public.deactivate_superadmin_account('ac000000-0000-4000-8000-000000000004')$$,
    '42501', null, 'an Admin cannot use Super Admin deactivation'
);

select lives_ok(
    $$select public.deactivate_superadmin_account('ac000000-0000-4000-8000-000000000001')$$,
    'a Super Admin can deactivate while another stays active'
);

select is(
    (select status from public.profiles where id = 'ac000000-0000-4000-8000-000000000001'),
    'inactive',
    'the account is inactive, not deleted'
);

select throws_ok(
    $$select public.deactivate_superadmin_account('ac000000-0000-4000-8000-000000000002')$$,
    'P0002', null, 'the last active Super Admin cannot be deactivated'
);

select * from finish();

rollback;
