# ICARE-WEB

iCare Daycare Management System. Flask remains the application and security
boundary. React/Vite currently serves only the approved Super Admin dashboard,
Admin Accounts page, and registration preview.

## Super Admin migration

The React pages use these exact Flask routes:

- `/super_admin/dashboard`
- `/super_admin/admins`
- `/super_admin/admins/register`

Flask continues to own authentication, sessions, CSRF, authorization, database
access, and business rules. The Admin Accounts page reads only the protected
`/api/superadmin/admins` endpoint. Its rows contain `id`, `username`, `role`,
`status`, and `created_at`, with a maximum of 100 rows per page and a 100
character search limit.

The registration page is a browser-only preview. It reads the existing
barangay lookup, but does not send form values, passwords, or selected files,
and does not create an account. Account writes remain unavailable.

Dashboard sample data is supplied only by the loopback fixture preview. It is
not included in production HTML or used as live data.

## Local app development

From the repository root, start the normal Flask app and Vite with one command:

```powershell
npm run dev
```

Open `http://127.0.0.1:5000`. Flask remains the app and authorization server;
Vite runs alongside it to provide React hot reload. Press `Ctrl+C` to stop both.
This uses the repository `.venv` and the installed `frontend` dependencies.

## Local fixture preview

Start the fixture-only Flask process in one PowerShell window:

```powershell
.\.venv\Scripts\python.exe tests\ui_preview.py
```

Start Vite in a second window, pointing its proxy at that process:

```powershell
$env:ICARE_FLASK_ORIGIN = "http://127.0.0.1:8765"
npm --prefix frontend run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173/login?preview_role=SuperAdmin` for the dashboard.
Use `/login?preview_role=SuperAdmin-registration` to open the registration
preview. The fixture server binds to loopback and replaces handlers in memory
only. Do not expose it to a network or use it with production data.

Without `ICARE_FLASK_ORIGIN`, Vite proxies to `http://127.0.0.1:5000`.

## Verification

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

For local Supabase setup, migration, role-read verification, and the manual
first-SuperAdmin bootstrap, see [`docs/supabase-setup.md`](docs/supabase-setup.md).
