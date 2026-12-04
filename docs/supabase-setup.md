# Local Supabase Setup and Owner Bootstrap

This guide is for the local, non-production Supabase project only. The Flask
application remains the authentication, authorization, and data-access
boundary. Do not use this procedure with a hosted project.

## Local environment

Keep runtime values in the gitignored repository-root `.env`. If it does not
exist, copy `.env.example`; if it already exists, merge the needed values
carefully rather than overwriting it.

Configure these variables with local values:

| Variable | Purpose |
| --- | --- |
| `APP_ENV` | Use `development` for local work. |
| `FLASK_DEBUG` | Keep `false` for verification. |
| `FLASK_SECRET_KEY` | A locally generated random value of at least 32 characters. |
| `FLASK_TRUSTED_HOSTS` | Local hosts such as `localhost,127.0.0.1`. |
| `SUPABASE_URL` | Local API URL, normally `http://127.0.0.1:54321`. |
| `SUPABASE_PUBLISHABLE_KEY` | Local publishable key from the local CLI output. |
| `SUPABASE_SECRET_KEY` | Local server-only secret key. Never expose it to a browser. |
| `SUPABASE_AUTH_ADMIN_JWT` | Local Auth Admin JWT, server-side only. |
| `SUPABASE_JWT_SECRET` | Local project JWT secret, if required by the local configuration. |
| `REDIS_URL` | Local Redis, normally `redis://127.0.0.1:6379/0`. |

Run `supabase status` from the repository root to inspect local values. Its
output contains credentials: keep it private and do not paste it into source,
logs, screenshots, or chat. Before starting Flask, confirm `SUPABASE_URL` is
loopback. Never copy hosted-project credentials into `.env`.

## Start the local schema

Start Docker Desktop, then start the local stack if it is stopped:

```powershell
supabase start
```

Check the migration target before applying or testing anything:

```powershell
supabase migration list
```

The command must report the local stack at `127.0.0.1:54322`. If local
migrations are pending, `supabase migration up` applies them to the local stack
by default. Do not add `--remote`, `--linked`, or a hosted database URL. Do not
run `supabase db reset`; the test suite does not require a reset.

Apply and verify local RLS tests with:

```powershell
supabase test db
```

This command targets the local stack by default. The current suite has six
transactional pgTAP files and 226 assertions. Each file rolls its fixtures
back. Confirm the output says `Target: local stack`; stop if it names a remote
target.

Run the application and route/read regression tests with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

The role matrix covers SuperAdmin, Admin, Teacher, Student, and anonymous
requests. The local database tests separately check anonymous grants,
role-specific RLS, daycare and assignment scope, Student profile isolation,
explicit empty/error states, and deferred writes. Approved TB-02 management
and attendance writes are tested separately; this does not enable other
application writes or game-score persistence.

For a live Auth/session check using disposable local Teacher identities:

```powershell
.\.venv\Scripts\python.exe supabase\tests\verify_auth_login.py
```

The verifier obtains the Supabase API URL from local CLI status and refuses a
non-loopback URL or Redis host. It creates temporary Auth users and daycare
rows, tests sign-in, role denial, profile RLS, the authenticated Teacher
empty-roster state, and logout, then removes its own fixtures. It uses Redis
database 8 by default and deletes only keys created during that run; existing
Redis keys are preserved. Set `AUTH_VERIFY_REDIS_URL` only to a dedicated local
Redis database if a different test database is needed.

For live role-scoped reads across all four roles, run the disposable role
matrix:

```powershell
.\.venv\Scripts\python.exe supabase\tests\verify_role_read_matrix.py
```

It refuses non-loopback Supabase and Redis URLs, creates temporary local Auth
and school-roster fixtures, verifies the role, anonymous, cross-role, and
cross-student read matrix, and removes only its own rows and Redis keys. It
does not reset the database or grant `anon` access.

To keep the fixtures alive for authenticated browser checks, first run:

```powershell
.\.venv\Scripts\python.exe supabase\tests\verify_role_read_matrix.py --browser
```

In a second PowerShell window, start the isolated Vite server on the port named
by `AUTH_MATRIX_VITE_PORT` (default `5174`):

```powershell
$env:ICARE_FLASK_ORIGIN = "http://127.0.0.1:8768"
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

Open each one-time browser URL printed by the verifier. Check the live
SuperAdmin Admin Accounts page and API response, Admin student list/detail,
Teacher roster/detail/attendance, and Student dashboard. Confirm the rendered
records are the disposable local fixtures, cross-student content is absent,
and the console has no errors. Do not share the one-time URLs or browser
sessions. After checking, send a POST to the printed loopback cleanup URL; it
removes the fixtures and newly created Redis keys. Press Ctrl+C in the verifier
window to stop its loopback server. If the cleanup endpoint is not used, Ctrl+C
also runs cleanup.

The loopback UI preview (`.\.venv\Scripts\python.exe tests\ui_preview.py`)
provides fixture-backed pages for all four roles. Use it for layout and
interaction smoke checks only: preview identities and records do not verify
live Supabase reads. Never use preview credentials or fixture data in a
production environment.

## Manually provision the first SuperAdmin

This is a manual, one-time operation for the technical owner's first
`SuperAdmin` identity in the local development project only. It does not create
a default account, enable public sign-up, add an application provisioning
endpoint, or grant SuperAdmin any operational read beyond the approved Admin
Accounts list.

## Safety checks

- Use the local Supabase Studio at `http://127.0.0.1:54323` and the local API at
  `http://127.0.0.1:54321`. Do not use the hosted Dashboard or a hosted project.
- If the local stack is stopped, start it from the repository root with
  `supabase start`. Do not run `supabase db reset`, `supabase link`, or a
  `--linked` database command for this procedure.
- The local CLI prints development credentials. Keep that output private. Put
  local values only in the gitignored `.env`; never copy them into source,
  fixtures, logs, or chat.
- Before starting Flask, verify `SUPABASE_URL` in `.env` is the loopback URL
  `http://127.0.0.1:54321`. Do not start the app or perform sign-in verification
  while `.env` points to a hosted URL. If `.env` already exists, edit it
  carefully rather than overwriting it with `.env.example`.
- For live Flask sign-in verification, configure a local `FLASK_SECRET_KEY` and
  local `REDIS_URL` as well. Keep all values private. This project loads `.env`
  when Flask starts.
- `supabase/config.toml` keeps `auth.enable_signup = false`. Do not enable
  public self-sign-up to provision this identity.

## Create the Auth identity

1. Open the local Studio at `http://127.0.0.1:54323`.
2. In **Authentication > Users**, create the technical owner's user in the
   local project. Use an owner-controlled email and a unique, strong password.
   Do not put the password in SQL, source, or chat.
3. Copy the new Auth user's UUID for the profile step below. Do not create a
   profile for an identity that is not present in local `auth.users`.

The application does not create profile rows automatically. The profile is the
trusted source for the username, role, account status, and daycare scope.
User-editable Auth metadata must not be used to assign roles.

## Assign the profile role

In the local Studio **SQL Editor**, replace the two placeholders below with the
Auth user's UUID and the exact username they will use to sign in. Run the block
once. It intentionally stops if the Auth user is missing, already has a
profile, the username is already taken, or any SuperAdmin profile already
exists. Inspect an existing identity rather than updating or duplicating it.

```sql
do $provision_superadmin$
declare
    owner_auth_user_id uuid := '00000000-0000-0000-0000-000000000000';
    owner_username text := 'replace-with-exact-login-username';
begin
    if not exists (
        select 1
        from auth.users
        where id = owner_auth_user_id
    ) then
        raise exception 'The local Auth user does not exist';
    end if;

    if exists (
        select 1
        from public.profiles
        where id = owner_auth_user_id
    ) then
        raise exception 'A profile already exists for this Auth user';
    end if;

    if exists (
        select 1
        from public.profiles
        where username = owner_username
    ) then
        raise exception 'The requested username is already in use';
    end if;

    if exists (
        select 1
        from public.profiles
        where role = 'SuperAdmin'
    ) then
        raise exception 'A SuperAdmin profile already exists; inspect it first';
    end if;

    insert into public.profiles (
        id,
        username,
        role,
        status,
        daycare_id
    )
    values (
        owner_auth_user_id,
        owner_username,
        'SuperAdmin',
        'active',
        null
    );
end;
$provision_superadmin$;
```

The SQL Editor is the controlled operator step. `anon`, `authenticated`, and
`service_role` do not have profile write privileges in the project migrations;
ordinary app users cannot assign or change their own role. Do not grant these
roles profile insert or update privileges to make setup easier.

Verify the profile in the local SQL Editor:

```sql
select username, role, status, daycare_id
from public.profiles
where id = 'replace-with-created-auth-user-uuid';
```

The result must show the chosen username, `SuperAdmin`, `active`, and a null
`daycare_id`.

## Sign-in verification

Only after `.env` has been checked for the loopback Supabase URL and configured
with local Supabase and Redis values:

1. Sign in through the Flask login page with the owner's username and password.
   Do not share the credentials or session cookie.
2. Confirm the authenticated session reaches the Super Admin home page.
3. Confirm the SuperAdmin route matrix still denies an Admin, Teacher, and
   Student. The existing local authorization tests cover the non-SuperAdmin
   route denial and deferred writes:

   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_authorization.py"
   ```

4. Confirm the Admin Accounts page returns only its approved fields:
   `id`, `username`, `role`, `status`, and `created_at`.

Do not mark AUTH-07 complete until the owner has performed the local account and
profile steps and confirmed sign-in. Do not record the password, Auth tokens,
session cookie, or local secret keys in the task tracker.

## References

- [Supabase CLI local development](https://supabase.com/docs/guides/local-development/cli/getting-started)
- [Supabase Auth users](https://supabase.com/docs/guides/auth/users)
- [Supabase user management and profile tables](https://supabase.com/docs/guides/auth/managing-user-data)
