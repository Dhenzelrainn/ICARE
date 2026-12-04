# Super Admin Settings Platform — Task List

Plan: [`superadmin-settings-platform-plan.md`](superadmin-settings-platform-plan.md)  
Spec: [`../docs/SPEC-settings-platform.md`](../docs/SPEC-settings-platform.md)

Status: protected host and SPF-05 durable local settings store are complete;
SPF-06 integration verification remains.

## SPF-01: Define the initial hub state

**Description:** Decide what the approved Settings route shows before any child
Settings module is available, without introducing dead or pretend controls.

**Acceptance criteria:**
- [x] The page's initial state is explicit and truthful.
- [x] The approved `/super_admin/settings` route and Super Admin navigation
  destination remain unchanged.

**Verification:** Human review of the approved spec and plan; empty-state
behavior recorded in `docs/SPEC-settings-platform.md`.

**Dependencies:** None  
**Files likely touched:** `docs/SPEC-settings-platform.md`  
**Estimated scope:** Small

## SPF-02: Add the exact Flask Settings document route

**Description:** Test and register the exact GET document route through the
existing React host, with a central Super Admin role-matrix entry.

**Acceptance criteria:**
- [x] Active Super Admin receives the React host only at the exact approved path.
- [x] Anonymous and all non-Super Admin roles are denied using existing
  protected-page behavior.
- [x] Trailing-slash, suffix, other methods, API, login/logout, and unrelated
  portal routes retain their existing behavior.

**Verification:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_authorization.py"
```

**Dependencies:** SPF-01  
**Files likely touched:** `app.py`, `core/auth.py`,
`tests/test_authorization.py`  
**Estimated scope:** Medium

## SPF-03: Add the exact React route and page shell

**Description:** Map only the approved path to a Super Admin Settings page inside
the existing role shell. Keep the route exact and the page honest about which
functionality is available.

**Acceptance criteria:**
- [x] The exact approved path resolves to the Settings page and malformed or
  extended paths do not.
- [x] The page uses the existing Super Admin shell and design tokens, with
  keyboard-visible focus and responsive layout.
- [x] The page makes no direct Supabase request and exposes no unapproved
  Settings controls or writes.

**Verification:**

```powershell
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

**Dependencies:** SPF-01, SPF-02  
**Files likely touched:** `frontend/src/routes.js`,
`frontend/src/routes.test.js`, `frontend/src/App.jsx`,
`frontend/src/pages/SuperAdminSettings.jsx`,
`frontend/src/pages/SuperAdminSettings.test.js`  
**Estimated scope:** Medium

## SPF-04: Enable the existing Super Admin Settings navigation item

**Description:** Replace only the current `comingSoon` Settings placeholder with
the approved exact destination and active-page key.

**Acceptance criteria:**
- [x] Super Admin Settings navigation links to the approved page and shows the
  correct active state.
- [x] Admin, Teacher, and Student navigation and all other Super Admin entries
  remain unchanged.

**Verification:**

```powershell
npm --prefix frontend test
npm --prefix frontend run lint
```

**Dependencies:** SPF-01, SPF-03  
**Files likely touched:** `frontend/src/components/roleNavigation.js`,
`frontend/src/components/roleNavigation.test.js`  
**Estimated scope:** Small

### Checkpoint: Protected host

- [x] SPF-01 through SPF-04 pass their focused route, frontend, and navigation
  tests.
- [x] No unaudited setting mutation endpoint exists.
- [x] Browser checks confirm the Settings page, active navigation, keyboard
  operation, and no horizontal overflow at 320, 768, 1024, and 1440 CSS pixels.
  Flask route and role authorization are covered by the route tests.

## SPF-05: Add the durable local settings store

**Description:** Add the local Postgres schema and server-side persistence
adapter for the registered audit-retention setting, using the approved atomic
setting-plus-audit transaction. Do not ship an independent unaudited write path.

**Status:** Complete. The existing local Settings schema and narrow
setting-plus-audit RPC provide the approved persistence boundary; no additive
migration was needed.

**Acceptance criteria:**
- [x] Values persist across store instances and process restarts; keys and
  values are validated against feature-owned registrations.
- [x] Direct `anon` and `authenticated` database access is denied; RLS and
  minimum server-side grants are verified.
- [x] Any successful mutation is auditable atomically; database failure or
  uncertain outcome is never reported as success.

**Verification:**

```powershell
supabase test db
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_superadmin_settings_store.py"
```

Confirm the Supabase CLI points to the local stack before database tests. Do not
use `--remote`, `--linked`, or `supabase db reset`.

**Dependencies:** SPF-01; [`SPEC-settings-audit.md`](../docs/SPEC-settings-audit.md)  
**Files touched:** `roles/superadmin/settings/store.py`,
`roles/superadmin/settings/audit_retention.py`,
`tests/test_superadmin_settings_store.py`,
`tests/test_settings_audit_store.py`, `tests/test_settings_audit_api.py`,
`supabase/tests/superadmin_settings_test.sql`,
`supabase/tests/settings_audit_mutation_test.sql`  
**Estimated scope:** Medium

**Result (2026-12-02):**

- Existing local migrations already define the single registered setting,
  RLS/grants, and its narrow atomic RPCs; no schema migration was required.
- Focused store, audit-store, and API suites passed (12, 6, and 11 tests).
- Full Python suite passed: 396 tests. Existing Supabase-client deprecation
  warnings, socket `ResourceWarning`s, and expected test log messages remain
  non-failing.
- Full local Supabase database suite passed: 19 files, 584 tests, targeting
  `127.0.0.1:54322`. It verifies direct browser-role denial, minimum
  `service_role` RPC grants, persistence across RPC calls, and rollback when
  audit-event insertion fails.
- A full `git diff --check` reported existing trailing whitespace in
  `app.py:2611`, outside SPF-05; it was left untouched. No hosted database was
  accessed or changed.

## SPF-06: Complete integration verification

**Description:** Run the full applicable checks and authenticated local browser
verification; record results without changing unrelated baseline failures.

**Status:** Complete on 2026-12-02. Full frontend lint retains 47 unrelated
baseline errors; the Settings page and test pass targeted lint.

**Acceptance criteria:**
- [x] Python and local database suites pass; frontend tests, targeted Settings
  lint, and production build pass. The full frontend lint baseline is reported
  below.
- [x] Browser checks confirm route authorization, no browser-to-Supabase access,
  no console errors, keyboard operation, and the required responsive widths.
- [x] No hosted Supabase state or application routes were modified, and
  unrelated worktree changes were preserved. The Admin role probe used the
  fixture login's read-only dashboard redirect before checking Settings denial.

**Verification:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
supabase test db
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

**Dependencies:** SPF-02 through SPF-05  
**Files likely touched:** `tasks/superadmin-settings-platform-plan.md`,
`tasks/superadmin-settings-platform-todo.md`  
**Estimated scope:** Small

### Verification recorded 2026-12-01

- Python suite: 350 tests passed.
- Focused authorization suite: 23 tests passed. Python runs emitted non-failing
  Supabase client deprecation warnings and socket `ResourceWarning`s.
- Frontend suite: 269 tests passed.
- ESLint on the task's changed frontend files: passed.
- Full frontend lint: 47 existing errors remain in unrelated files, including
  unused React imports, Fast Refresh export rules, and the mobile hook's
  set-state-in-effect rule.
- `git diff --check` reports trailing whitespace at `app.py:2394`, outside the
  Settings route change; that line was left untouched.
- Production frontend build: passed. Vite reported that the five Flask-served
  `/static/css/...` files are resolved at runtime, as expected for this host.
- Browser: the empty state, active Settings link, and 44px mobile menu target
  were checked at 320, 768, 1024, and 1440 CSS pixels with no horizontal
  overflow. The mobile menu opened; Escape closed it and restored focus. No
  network requests to Settings APIs appeared. The mobile menu's focused trigger
  renders a 3px solid `#003366` outline, measured at 12.61:1 against white.
  The initial Vite-rendered page had no console errors or warnings; it showed
  Vite connection messages and React DevTools' informational message. The 1440px
  screenshot was reviewed; narrow-viewport screenshot capture timed out, so
  narrow layouts were verified through live DOM dimensions and interaction
  checks instead.
- Clicking the Settings link from the standalone Vite origin performs a full
  navigation to a path that Vite does not serve and returns 404. The production
  document route belongs to Flask; route and role access pass in Flask tests.
  An authenticated browser click through the Flask host was not verified.
- Impeccable's changed-worktree detector reported warnings in unrelated legacy
  templates and could not resolve Flask/Jinja stylesheet references. Those
  unrelated files were left untouched.
- At this checkpoint, local database tests were not run because SPF-05 had not
  been implemented. SPF-05 local database verification is recorded above; no
  hosted Supabase change was made.

### Verification recorded 2026-12-02

- Full Python suite: 396 tests passed. Full local database suite: 19 files,
  584 tests passed against the local stack at `127.0.0.1:54322`; these SPF-05
  runs were completed earlier on this date.
- Frontend suite: 291 tests passed. ESLint passed for
  `frontend/src/pages/SuperAdminSettings.jsx` and
  `frontend/src/pages/SuperAdminSettings.test.js`.
- Full frontend lint still exits with 47 errors and 0 warnings in unrelated
  shared UI files, `frontend/src/hooks/use-mobile.js`, and
  `frontend/src/lib/highlighter.jsx`. Findings include unused React imports,
  Fast Refresh export rules, and two `react-hooks/set-state-in-effect` errors.
- Production build passed. Vite reported that the five Flask-served
  `/static/css/...` files are resolved at runtime.
- Authenticated local browser: fixture Super Admin opened Settings from the
  sidebar at the exact Flask route (`GET /super_admin/settings`, 200). The
  retention policy loaded from the local backend (`GET
  /api/superadmin/settings/audit-retention`, 200; 365 days). The browser request
  list contained only loopback Flask and Vite origins, with no Supabase-host
  requests. Anonymous access redirected to `/login`; the authenticated Admin
  fixture received 403 on the Settings route. Its fixture login redirected
  through `/admin_dashboard` using GET only; that unrelated route was not
  modified.
- The Settings page had no console errors or warnings; only Vite connection
  debug messages and React DevTools informational output appeared. The Admin
  preview's legacy dashboard emitted CSP-blocked CDN errors, outside the
  Settings page check.
- Keyboard checks followed the page order through the retention field and
  Review change button. Focus rendered as a 3px solid `#003366` outline.
  Pressing Enter on the unchanged retention value showed the expected inline
  validation without issuing a mutation request. At 320px, Space opened the
  mobile navigation, Escape closed it, and focus returned to its trigger.
- Responsive checks at 320, 768, 1024, and 1440 CSS pixels found no horizontal
  overflow. The Data Management link, retention input, and Review change target
  were each at least 44px high at the tested widths.
- No database rows, schema, hosted Supabase state, or deployment settings were
  changed. The browser verification used local fixtures and read-only requests.

### Checkpoint: Settings platform complete

- [x] The exact route, Super Admin-only access, and Settings navigation pass.
- [x] SPF-05 durable settings persistence and local database security criteria
  pass.
- [x] SPF-05 mutations cannot bypass the approved atomic audit transaction.
- [x] SPF-06 frontend and authenticated browser verification is complete; no
  hosted database or deployment changes were made.

## SPF-07: Apply the approved Settings UI Phase 1 layout

**Description:** Reframe the existing audit-retention page using the approved
six-category Settings layout. This is a presentation change only.

**Acceptance criteria:**
- [x] The page shows General, Security & Access, System Operations, Data
  Management, Integrations, and Notifications in the approved order.
- [x] Data Management is the active section and contains the existing
  audit-retention controls and states without changing their behavior.
- [x] The other five categories are visible as non-interactive “Coming soon”
  labels. They do not navigate, reveal empty pages, or expose placeholder
  controls.
- [x] The layout uses existing shadcn/ui components and ICARE tokens, preserves
  the Super Admin shell, and reflows without page-level horizontal overflow.
- [x] No backend, route, API, database, authentication, or provider changes are
  made.

**Verification:**

```powershell
npm --prefix frontend test -- src/pages/SuperAdminSettings.test.js
Push-Location frontend
npx eslint src/pages/SuperAdminSettings.jsx src/pages/SuperAdminSettings.test.js
Pop-Location
npm --prefix frontend run build
```

Browser-check keyboard access, focus, visible Coming soon labels, and widths
320, 768, 1024, and 1440 CSS pixels.

**Dependencies:** Approved Phase 1 UI scope  
**Files likely touched:** `frontend/src/pages/SuperAdminSettings.jsx`,
`frontend/src/pages/SuperAdminSettings.css`,
`frontend/src/pages/SuperAdminSettings.test.js`  
**Estimated scope:** Small

**Result (2026-12-02):** The Settings layout and its existing audit-retention
behavior were left in place. The focused page suite passes all 7 tests,
including an assertion that the five Coming soon categories are not links or
buttons. Changed-file ESLint passes, and the production build passes. Vite
reports the existing Flask-served stylesheet paths as runtime-resolved.

**Design rationale:** The section rail keeps the active module easy to locate;
the retention policy and its supporting context sit together at desktop widths
and stack when the content column narrows.

- The authenticated loopback preview showed the six categories in order, with
  only Data Management linked and marked active.
- Browser checks at 320, 768, 1024, and 1440 CSS pixels showed no horizontal
  overflow. The layout uses a single-column mobile navigation, a two-column
  category list at 768px, and side navigation with content at desktop widths.
- Keyboard Tab reached the visible skip-link focus, then the Data Management
  link. The link had a 3px visible focus outline; Enter navigated to
  `#data-management`. Coming soon labels were not keyboard stops.
- The preview's fixed Super Admin identity received `400 invalid_input` from
  the audit-retention API, so that run displayed the existing unavailable
  state. A separate initial 1920px local browser view showed the ready
  retention form. No database writes or hosted requests were made.
