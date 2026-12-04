# Spec: iCare React Host, V1

Status: approved in conversation on 2026-11-26

Module id: `react-host`

Capability map: [`CAPABILITY-MAP-frontend-react.md`](CAPABILITY-MAP-frontend-react.md)

## Objective

Establish the React/Vite runtime that the role-page migration can use without
changing Flask authentication, authorization, data access, or business rules.
Flask remains the server boundary for protected page responses. The first
consumer is the Super Admin portal.

This module adds the reusable host, shared API client, and React role-shell
foundation. It does not add a catch-all page fallback: only explicitly approved,
exact Super Admin Flask view functions serve the React document. It also records
the approved React/Vite migration boundary and shared Lucide icon family in the
project design contract.

The separately approved [`SPEC-announcements.md`](SPEC-announcements.md) adds a
narrow, feature-specific exception for the protected
`/super_admin/announcements` and `/announcements` documents and their listed
APIs. That exception does not create a general SPA fallback or relax the
authorization boundary for other routes.

The separately approved
[`SPEC-superadmin-messages-core.md`](SPEC-superadmin-messages-core.md) adds the
protected `/super_admin/messages` document and its listed APIs. It is also an
exact, feature-specific exception and does not create a general SPA fallback.

## Tech Stack

- Flask remains the application server and security boundary.
- React 19 and Vite 8 remain the frontend runtime and build system.
- Use JavaScript, JSX, and regular CSS.
- Use `lucide-react` for the shared React role-shell icon family. Migrated role
  sidebars use the same icon family; unconverted Jinja sidebars remain unchanged
  until their module is migrated.
- Use Recharts in the Super Admin module for its existing sample-only charts;
  the current project has no chart library.

## Commands

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm --prefix frontend run build
npm --prefix frontend run lint
```

Focused checks during implementation:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_authorization.py"
node --test frontend/src/lib/api.test.js
```

Development servers:

```powershell
.\.venv\Scripts\python.exe tests\ui_preview.py
npm --prefix frontend run dev -- --host 127.0.0.1
```

The Vite proxy target is configurable for the Flask process. Its default is
`http://127.0.0.1:5000`; the local fixture preview uses
`http://127.0.0.1:8765`.

## Project Structure

- `frontend/src/`: React application, shared role shell, API client, and
  JavaScript tests.
- `frontend/dist/`: generated production bundle; do not commit build output.
- `frontend/vite.config.js`: Vite build base and development proxy.
- `app.py`: protected React document responses and public built-asset serving
  route.
- `auth.py`: existing route authorization matrix, extended only for the exact
  React-backed page views, approved Admin Accounts API, and built-asset route.
- `tests/`: Flask route/API tests and the existing local-only fixture preview.
- `DESIGN.md`: visual tokens, the approved React/Vite migration boundary, and
  the shared Lucide icon-family decision.

## Code Style

Use the current JavaScript module style, named functions, explicit response
checks, and colocated tests. Keep network access in the shared API client rather
than in presentation components.

```js
export async function requestJson(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    credentials: "same-origin",
    headers: {
      Accept: "application/json",
      ...options.headers,
    },
  });

  const body = await response.json();
  if (!response.ok) {
    throw new Error(body.error || "The request could not be completed.");
  }

  return body;
}
```

The API client must not log credentials, session tokens, or response data.

## Hosting and Route Contract

- Production HTML is served only by approved Flask view functions
  after the existing request authorization hook. The built `index.html` remains
  outside the public asset route.
- Vite production assets are served from
  `GET /frontend-assets/assets/<path:filename>`. This route serves built assets
  only and contains no user data or secrets. It must not serve `index.html`,
  source files, or paths outside the build asset directory.
- React documents are returned only from explicitly approved exact Flask page
  routes. Separately approved feature specs may add exact routes, including
  `/super_admin/messages`; none creates a wildcard or SPA fallback. All other
  existing page routes retain their current handlers and responses.
- `GET /api/superadmin/admins` is a separate protected API route, classified as
  SuperAdmin-only. The API contract is specified in
  `SPEC-superadmin-portal.md`.
- The React document routes do not match `/api/`, `/superadmin/api/`, `/login`,
  or `/logout`, and do not handle write methods. Existing deferred-write
  handlers retain their current `503` responses.
- In development, Vite proxies Super Admin page paths, API requests, login/logout,
  and static assets to the configured Flask origin. Flask returns an HTML shell
  that loads the React modules and HMR client from the configured Vite
  development origin. The browser continues to send the Flask session cookie
  through the proxy.
- Flask's development Content Security Policy allows only the configured Vite
  development origin and HMR connection. Production Content Security Policy
  remains restricted to the production application's own origins.
- Shared React sidebars preserve existing labels, routes, active states,
  keyboard behavior, and dimensions from `DESIGN.md`. Lucide icons replace the
  icon family only as each role shell is migrated. The iCare palette, type,
  spacing, and motion direction do not change.

## Testing Strategy

- Add Flask tests proving the three document routes redirect anonymous users,
  reject wrong roles, and leave exact routes outside the approved slice
  unchanged.
- Verify `/api/`, `/superadmin/api/`, `/login`, `/logout`, and deferred writes
  are not captured or changed by the React host.
- Verify the asset endpoint serves built assets but not `index.html`, source
  files, traversal paths, or application data.
- Add Node's built-in test-runner coverage for API client success and error
  handling; do not add a test-runner dependency.
- Run the existing Python suite, Vite build, and ESLint.
- Browser-check the authenticated React page shell, Vite proxy/session and HMR behavior,
  console, network responses, keyboard access, and 320, 768, 1024, and 1440 CSS
  pixel widths before integrating the Super Admin pages.

## Boundaries

### Always

- Keep Flask authoritative for sessions, CSRF, route authorization, and all
  protected reads.
- Keep production fixture data out of the frontend bundle and server responses.
- Preserve all existing paths, role names, login/logout behavior, and public
  learning-game routes.
- Keep React document responses limited to the exact approved Super Admin page
  routes and `GET`.
- Keep the React role shell consistent with `DESIGN.md`, including a shared
  Lucide icon family across converted roles.

### Ask first

- Adding any role data API besides the approved Admin Accounts list.
- Enabling account, upload, attendance, report, archive, restore, or game-score
  writes.
- Changing authentication, role permissions, database behavior, schema,
  redirects, or existing public routes.
- Changing content, navigation destinations, or the visual system beyond the
  approved Lucide icon-family update.

### Never

- Expose Supabase secrets, bearer/refresh tokens, or private profile data in
  browser assets.
- Use service-role credentials for role reads.
- Let the SPA fallback shadow API/auth endpoints or weaken route authorization.
- Show fixture data as live production data or report a deferred write as
  successful.

## Success Criteria

- The React/Vite production build is served by Flask with protected page HTML
  and public static assets.
- Vite development requests reach Flask through a configurable proxy without
  changing the login route, POST form contract, session cookie, or CSRF checks.
- Only explicitly approved exact page routes return the React document. API,
  login/logout, deferred-write, and other existing page routes retain their
  handlers and authorization behavior.
- The shared React role shell uses Lucide icons while preserving the approved
  navigation and visual contract.
- `DESIGN.md` records React/Vite as the approved frontend migration exception
  and Lucide as the icon family for all migrated role sidebars.
- Python tests, the frontend build, lint, and browser checks pass.

## Out of Scope (Deferred)

- Migrating Super Admin page content and implementing the Admin Accounts API;
  these belong to `superadmin-portal`.
- Migrating login, Admin, Teacher, Student, or learning-game content.
- Restoring unapproved role reads, changing database/RLS behavior, or enabling
  deferred writes.
- Applying hosted Supabase changes or adding production fixture records.

## Open Questions

- None for this module. The exact Admin Accounts JSON response body belongs to
  `SPEC-superadmin-portal.md` and remains subject to that module's review.
