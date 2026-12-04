# Spec: Super Admin Settings Platform — V1

Status: approved in conversation on 2026-12-01  
Module id: `settings-platform`  
Capability map: [`CAPABILITY-MAP-superadmin-settings.md`](CAPABILITY-MAP-superadmin-settings.md)  
Depends on: [`SPEC-react-host.md`](SPEC-react-host.md), existing Flask
authentication/authorization/CSRF, and local Supabase Postgres.

This spec covers the protected Settings host and shared settings
persistence/validation boundary. Each Settings capability needs its own module
spec. The approved `settings-audit` child spec authorizes only the
Settings-audit retention control described there; it does not authorize
changing other retention policies, authentication policy, maintenance mode,
publishing a Privacy Notice, or performing a privacy request.

## Objective

Provide the exact Super Admin Settings entry point and a shared, durable
server-side contract for app-managed settings. Flask remains the security and
data boundary. Settings values survive process restarts and are shared across
workers; the browser never reads or writes Supabase directly.

The initial user is the active Super Admin, the technical owner of iCare. Existing
Admin, Teacher, Student, and public learning-game routes remain unchanged except
where a later approved module explicitly adds server-side maintenance
enforcement.

## Assumptions for review

1. Approved page route: `GET /super_admin/settings`. The existing Super Admin
   sidebar placeholder becomes a link to this exact route.
2. Local Supabase Postgres is the durable source for app-managed settings.
   Environment configuration remains the source for credentials and deployment
   secrets.
3. Each feature owns an allowlist and type/range validation for its setting
   keys. The shared layer will not expose arbitrary key/value updates.
4. All Settings module APIs use the project's existing JSON conventions and
   `snake_case` response fields.

## Route and authorization contract

- Serve the Settings React document only from the exact
  `GET /super_admin/settings` Flask view.
- Add the view and any Settings API views to the central Flask route-role
  matrix as `SuperAdmin`-only. Authorization uses the server-revalidated
  `current_user`; never trust a role, profile ID, or permission supplied by the
  browser.
- Add only the exact Settings page path to the React route allowlist. Do not add
  a wildcard SPA fallback or let the page route capture API, login, logout,
  static, or existing portal routes.
- Keep the existing `Settings` item in the Super Admin navigation and enable
  that placeholder for this destination. Do not add Settings navigation to
  other roles or change other destinations.
- Every state-changing module endpoint must use the existing CSRF validation
  and the explicit Flask write-role matrix. The shared settings service is
  internal server code, not a browser-callable bypass around those checks.
- Anonymous page requests follow the existing protected-page login behavior.
  Anonymous API requests return `401`; authenticated non-Super Admin API
  requests return `403`.

## Initial Settings page state

### Approved Phase 1 layout

The Settings page uses a six-section layout, in this order: General, Security
& Access, System Operations, Data Management, Integrations, and Notifications.
The page heading and short description sit above the section navigation and
content.

Data Management is the only active section in Phase 1. It contains the existing
Settings audit-retention controls and preserves their current API and behavior.
The other five categories remain visible and are labeled “Coming soon”. They
are non-interactive navigation labels, not links, buttons, empty destination
pages, or placeholder settings controls. This is the approved exception to the
initial empty-hub rule: only the category labels may represent future work.

Use existing project-owned shadcn/ui primitives, ICARE design tokens, and the
current Super Admin shell. Reflow the section navigation and content for narrow
screens, preserve keyboard access and visible focus, and avoid horizontal page
overflow. Do not add routes, API calls, setting behavior, data, or providers for
the future categories in this phase.

The existing Super Admin sidebar item continues to link to the exact Settings
route. Future categories become interactive only when their owning modules are
approved and implemented.

## Shared settings contract

- Store only app-managed, non-secret values. Never store or return Supabase
  credentials, Redis URLs, Flask secret keys, tokens, or other deployment
  secrets through this system.
- A setting key must be registered by an owning module. Reject unknown keys,
  unsupported fields, malformed values, and values outside that module's
  approved range at the Flask boundary.
- Defaults and validation rules are owned by their feature specs. A missing
  stored value uses that feature's documented initial default; do not fabricate
  defaults in the shared platform.
- Persist values in local Supabase Postgres so they remain consistent across
  Flask workers and process restarts. The browser must not query Supabase
  directly. A local additive migration is permitted for implementation after
  the relevant specs are approved.
- Protect the settings store from direct `anon` and `authenticated` database
  access. Apply RLS to any new table in the exposed `public` schema and grant
  only the minimum server-side access required by the chosen implementation.
- A failed or uncertain database write must not be reported as successful.
  The persistence boundary must use the single Postgres transaction required
  by `settings-audit`; a setting and its audit event commit together or neither
  does.
- Settings responses use `Cache-Control: no-store`. Do not log submitted
  values, database payloads, credentials, or tokens.

## API conventions

Each feature spec defines its exact routes and fields. The shared conventions
are:

- Success responses use `{ "data": ... }`.
- Failures use `{ "error": "..." }` with an appropriate HTTP status.
- Use `snake_case` for response fields, consistent with existing Flask APIs.
- Return a generic unavailable error when the settings store cannot safely
  serve a request; never expose SQL, provider messages, or stack traces.
- Do not create a generic endpoint that accepts arbitrary setting names or
  untyped JSON values.

Example error shape:

```json
{
  "error": "Settings are unavailable."
}
```

## Tech stack and project structure

- Flask owns the protected route, role check, CSRF, validation, and all
  persistence calls.
- React 19/Vite renders the page within the existing Super Admin shell and uses
  the shared API client. No browser-side Supabase client is added.
- Use the existing shadcn/ui components from `frontend/src/components/ui` for
  the Settings layout and controls. Match the six-category order and Phase 1
  active/Coming soon states above.
- Keep route authorization in `core/auth.py` and register the exact page/API
  views from `app.py`, following the project's existing feature-module pattern.
- Keep settings storage separate from page rendering. Add local schema changes
  only under `supabase/migrations/`, database tests under `supabase/tests/`,
  Flask tests under `tests/`, and React code/tests under `frontend/src/`.
- Use project-owned shadcn/ui components and the iCare system in `DESIGN.md`.
  Preserve the existing Super Admin shell, sidebar, content width, typography,
  spacing, focus, contrast, and responsive behavior. Settings is operational
  UI, not a new visual theme.

## Commands and verification

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
supabase test db
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Before database tests, confirm that the Supabase CLI targets the local stack.
Do not use `--remote`, `--linked`, a hosted project, or `supabase db reset`.
Browser verification must use local development data and include the exact
route, authorization failures, console/network output, keyboard access, and
320, 768, 1024, and 1440 CSS-pixel widths.

## Testing strategy

- Flask route tests: active Super Admin can load the exact page; anonymous and
  each non-Super Admin role cannot access Settings APIs; unknown routes and
  existing portal routes retain their current behavior.
- Authorization tests prove that denied requests do not call the settings
  store.
- CSRF tests cover every mutation introduced by a later Settings module.
- Store tests prove persistence across store instances, registered-key
  enforcement, safe handling of malformed stored values, and no success
  response after a failed/uncertain write.
- Local database tests verify that browser database roles cannot read or change
  settings and that server access is limited to the approved boundary.
- Frontend tests verify the exact route and that the existing Settings
  placeholder becomes a Super Admin-only link without altering other roles'
  navigation.
- Settings UI tests verify the six category labels, active Data Management
  section, non-interactive Coming soon labels, and continued rendering of the
  existing audit-retention states and controls.
- Browser checks verify responsive layout, keyboard operation, visible focus,
  readable loading/error states, and no horizontal page overflow.
- Audit atomicity and event-display tests belong to `settings-audit`; the
  platform tests must not claim coverage before that module is implemented.

## Boundaries

### Always

- Keep Flask authoritative for authentication, sessions, authorization, CSRF,
  validation, and database access.
- Persist only registered, non-secret app settings in local Postgres.
- Require explicit role checks on every page and API request.
- Keep route matching exact and preserve all unrelated workflows.
- Treat a failed or uncertain persistence result as unavailable, never as a
  successful update.

### Ask first

- Any hosted Supabase migration, hosted data read/write, or deployment.
- Changing authentication, role permissions, existing route behavior, or
  another role's navigation.
- Adding a new external service or dependency.
- Storing new categories of personal or sensitive data.

### Never

- Expose Supabase/Redis credentials, session tokens, or Flask secrets to the
  browser or audit UI.
- Trust client-supplied roles, actor IDs, or setting keys outside a module's
  registered allowlist.
- Make a successful response when persistence failed or its outcome is
  uncertain.
- Add a catch-all React route or let the browser access Supabase directly.

## Success criteria

- The Settings page presents the six approved categories in order; Data
  Management is active and contains the existing Audit Retention feature, while
  the other categories are visibly labeled “Coming soon” and have no behavior.
- The layout uses existing shadcn/ui components and ICARE tokens, and reflows
  without horizontal page overflow.
- Only an active authenticated Super Admin can load the exact Settings page or
  call its protected APIs.
- The existing Super Admin Settings navigation placeholder links to the page;
  no other role's navigation or destination changes.
- Settings use a durable local Postgres-backed server contract and remain
  consistent across process restarts and workers.
- Feature-owned validation rejects unregistered keys and invalid values before
  persistence.
- The shared platform never accepts or returns secrets and never claims a
  failed or uncertain write succeeded.
- No hosted database state is read or changed.
- Python tests, local database tests, frontend tests, lint, build, and the
  specified browser checks pass when this module is implemented.

## Out of scope (deferred)

- Security/session policy controls, maintenance enforcement, integration status,
  other retention policies, Privacy Notice lifecycle, and individual privacy
  requests. Each has its own module spec.
- Any change to password/MFA policy, role permissions, environment secrets,
  hosted Supabase state, or deployment.
- Any Settings UI or API for Admin, Teacher, Student, or anonymous users.

## Open questions

- The shared settings schema and single-transaction audit mechanism are defined
  by the approved `settings-audit` contract and its implementation plan. No
  setting write may bypass that boundary.
- Define store-unavailable behavior for each policy in its owning module spec;
  the shared platform returns an unavailable response and does not substitute
  an undocumented value.
