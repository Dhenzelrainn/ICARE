# iCare Frontend Migration — Task List

Plan: [`tasks/plan.md`](plan.md)  
Status: Frontend F01-F04 and the fixture-preview prerequisite are complete.
The React auth UI, host, Teachers slice, and Students route/page/fixture
implementation are in place. Teachers browser checks were completed manually
in Edge DevTools at 320, 768, 1024, and 1440 CSS pixels. Students browser
checks were completed at those widths; the Students list sent no Fetch/XHR
requests, and no console errors were observed. Chrome DevTools MCP is
configured.
AUTH-01, AUTH-02, and AUTH-04 through AUTH-11 are complete. AUTH-03's approved
schema and read-scope criteria are verified locally; empty-state acceptance
remains open outside the approved read slices. AUTH-12's automated local
matrix, authenticated browser checks, and setup documentation are complete.
Fixture-preview checks are separate evidence and do not prove authenticated
database reads. AUTH-06 route and RLS scope are verified locally.
Keep the existing daycare relationship as an internal scope key and provision
one daycare only; no hosted Supabase changes were made.

## Confirmed Product Scope and Next Sequence

- iCare serves one public standalone daycare in the user's barangay.
- Municipal staff use Admin for routine daycare operations; Teachers work with
  assigned students/batches; Students use their own area and learning games.
- Super Admin is the technical owner's role, not the municipality's routine
  operator. Admin Accounts was the only live read in the initial Super Admin
  slice; the separately approved Teacher records exception is tracked under
  SALT-01 through SALT-06. Other operational reads remain unavailable unless
  separately approved.
- Do not build multi-daycare onboarding, tenant switching, or cross-daycare
  management.
- The all-role fixture preview prerequisite and Super Admin preview slices
  (SPP-04 through SPP-12) are complete. Keep preview fixtures loopback-only and
  preview writes unavailable.
- AUTH-12's live browser matrix used isolated local role accounts and approved,
  existing-schema reads. Keep Flask authoritative for authentication and
  authorization; do not reset the local database or touch hosted/production
  Supabase.
- **AUTH-07 through AUTH-09 are verified locally.** Remaining AUTH work stays in
  dependency order using local Supabase/Redis only.
- The separately approved Teacher, Section, and Batch UI/API workflows remain
  planned under TB-03 through TB-07 after the frontend work; their local RLS
  scope is verified.

This task list tracks the broader UI migration and the approved Supabase
access milestone. Preserve all existing unchecked UI tasks. React/Vite page
migration does not expand data permissions; unrelated reads, write workflows,
and game-score persistence remain deferred.

## Shared Definition of Done

- [ ] Preserve Flask routes, authentication, authorization, redirects, and
  form contracts. Unmigrated Jinja pages retain their template data contracts;
  migrated React pages use only approved JSON APIs.
- [ ] Use test-only fixtures; never simulate production persistence or successful writes.
- [ ] Verify layouts at 320, 768, 1024, and 1440 widths.
- [ ] Check WCAG 2.1 AA basics: keyboard operation, visible focus, labels, semantics, and contrast.
- [ ] Run the focused/full fixture-render checks for each task slice.
- [ ] Test authenticated and unauthorized access for every role-protected route.
- [ ] Keep Supabase secrets out of source, browser assets, logs, and test fixtures.

## Current restoration, preview, and Login redesign checkpoint

- [x] Restored the existing tracked templates without restoring the reduced `app.py`.
- [x] Added shared and compatibility stylesheet links to the existing role shells.
- [x] Added responsive Student and Admin styling without replacing their layouts.
- [x] Rebuild Login to match the supplied reference using `static/icare_logo2.png`.
- [x] Added a loopback-only fixture preview at `http://127.0.0.1:8765/`; select
  a fixture dashboard with `/login?preview_role=Student`, `/login?preview_role=Admin`,
  `/login?preview_role=Teacher`, or `/login?preview_role=SuperAdmin`. Form writes
  remain unavailable.
- [x] Verified the relevant fixture-render suite and browser layouts at 320, 768, 1024, and 1440 CSS pixels.
- Database-backed application behavior still returns `503`; it is now tracked in the Supabase tasks below.

### Frontend entry prerequisite

- [x] Make the loopback-only fixture preview render the Student, Teacher,
  Admin, and existing Super Admin page families without a database.
- [x] Keep any preview identity or guard accommodation confined to the
  preview/test process; do not weaken production authorization, and keep
  preview writes unavailable.

### Approved React migration: initial Super Admin slice

- [x] Update `DESIGN.md`, `tasks/plan.md`, and this task list to record the
  approved React/Vite exception and keep existing task statuses.
- [ ] Add and test the protected Flask host, Vite development proxy, public
  built-asset route, and shared API client.
- [ ] Migrate only the Super Admin dashboard, Admin Accounts, and registration
  preview; leave other Super Admin routes unchanged.
- [ ] Keep dashboard examples in the loopback fixture preview only.
- [ ] Add the Admin Accounts API with only `id`, `username`, `role`, `status`,
  and `created_at`, 100-character search, and 100-row pagination.
- [ ] Keep registration client-only: do not create accounts or transmit
  passwords or selected files.
- [ ] Update README and verify Python tests, frontend tests/build/lint, browser
  network/console behavior, keyboard use, and 320/768/1024/1440 layouts.

### Approved follow-up: Super Admin fixture-only pages

Spec: [`SPEC-superadmin-preview-pages.md`](../docs/SPEC-superadmin-preview-pages.md).
The Teachers pages are the first implementation slice. Preserve all unrelated
unchecked tasks.

#### Teachers: first implementation slice

- [x] SPP-01: Serve the three exact Teachers GET routes through Flask's React
  host; verify authorization and unchanged write responses.
  - Acceptance: no wildcard fallback; anonymous and wrong-role requests remain
    denied; authorized GETs receive the host; archive/restore/delete remain
    unavailable.
  - Verify: focused `test_authorization.py` suite.
  - Files: `app.py`, `tests/test_authorization.py`,
    `tests/test_superadmin_admin_accounts.py`.
- [x] SPP-02: Add the React Teachers list, archived list, and detail views.
  - Acceptance: exact routes map to the React pages; local search/navigation
    works; loading, empty, and unavailable states are clear; no write controls
    or data requests are present.
  - Verify: `npm --prefix frontend test`, lint, and build.
  - Files: `frontend/src/routes.js`, `frontend/src/App.jsx`,
    `frontend/src/pages/SuperAdminTeachers.jsx`, `frontend/src/App.css`,
    `frontend/src/routes.test.js`, `frontend/vite.config.js`,
    `frontend/src/viteConfig.test.js`, `frontend/src/App.css.test.js`.
- [x] SPP-03: Supply Teachers fixtures in the loopback preview only.
  - Acceptance: populated and empty fixtures render; production responses and
    assets contain no fixture data; no API or write request is sent.
  - Verify: fixture-preview tests pass; production assets were checked for
    fixture values; manual browser checks confirmed populated pages, search and
    empty-search behavior, no Fetch/XHR on the active list, and responsive
    layout at all four required widths.
  - Files: `tests/ui_preview.py`, `tests/test_ui_preview.py`,
    `tests/test_superadmin_admin_accounts.py`.

### Checkpoint: Teachers

- [x] Three exact routes pass authorization tests; writes remain unavailable.
- [x] Fixture and no-fixture states work; browser checks pass at all four widths.

#### Students

- [x] SPP-04: Serve the three exact Students GET routes through Flask's React
  host and test authorization; leave writes unchanged.
  - Acceptance: only the approved GET paths return the React host; all writes
    retain their existing response.
  - Verify: focused `test_authorization.py` suite.
  - Files: `app.py`, `tests/test_authorization.py`.
- [x] SPP-05: Add React Students list, archived list, and detail views.
  - Acceptance: exact routes; fixture, empty, and unavailable states; no data
    requests or write controls.
  - Verify: frontend tests, lint, and build.
  - Files: `frontend/src/routes.js`, `frontend/src/App.jsx`,
    `frontend/src/pages/SuperAdminStudents.jsx`,
    `frontend/src/components/SuperAdminStudentRecords.jsx`,
    `frontend/src/components/SuperAdminStudentFilters.jsx`,
    `frontend/src/features/superadminStudents.js`,
    `frontend/src/features/superadminStudents.test.js`,
    `frontend/src/App.css`, `frontend/src/routes.test.js`,
    `frontend/src/App.css.test.js`, `frontend/src/components/SuperAdminShell.jsx`.
- [x] SPP-06: Add loopback-only Students fixtures and integration coverage.
  - Acceptance: fixtures stay local; production has no fixture details; reads
    and writes remain unavailable.
  - Verify: the full Python suite passes; production assets were checked for
    fixture values; Edge DevTools confirmed local filtering, the archived empty
    state, read-only details, and layouts at 320/768/1024/1440 CSS pixels. The
    Console showed no visible errors, and the Students list sent no Fetch/XHR
    requests.
  - Files: `tests/ui_preview.py`, `tests/test_ui_preview.py`,
    `tests/test_superadmin_admin_accounts.py`.

### Checkpoint: Students

- [x] Three exact routes pass authorization tests; no student fixture reaches
  production.
- [x] Archived empty state, unavailable writes, and responsive browser checks pass.

#### Admins

- [x] SPP-07: Serve the Admin archived-list and detail GET routes through
  Flask's React host and test authorization; leave writes unchanged.
  - Acceptance: only the approved GET paths return the React host; all writes
    retain their existing response.
  - Verify: focused authorization and React-host tests pass; the full Python
    suite passes (136 tests). Coverage confirms exact paths, SuperAdmin-only
    access, and unchanged unavailable writes.
  - Files: `app.py`, `tests/test_authorization.py`,
    `tests/test_superadmin_admin_accounts.py`.
- [x] SPP-08: Add React Admin archived-list and detail views.
  - Acceptance: exact routes; fixture, empty, and unavailable states; read-only
    navigation; no data requests or write controls.
  - Verify: 42 frontend tests pass; ESLint and the Vite production build pass.
    Built assets contain no fixture records. Headless Chrome verified fixture
    and unavailable views, detail navigation, mouse and keyboard return links,
    keyboard table scrolling, desktop sidebar collapse/expand, mobile navigation
    open/close, no page Fetch/XHR calls or console issues, and no page overflow
    at 320/768/1024/1440px. The fixture was injected only into the temporary
    browser session; loopback fixture-server isolation remains SPP-09.
  - Files: `frontend/src/routes.js`, `frontend/src/App.jsx`,
    `frontend/src/pages/SuperAdminAdminRecords.jsx`,
    `frontend/src/pages/SuperAdminAdminRecords.test.js`, `frontend/src/App.css`,
    `frontend/src/App.css.test.js`, `frontend/src/routes.test.js`.
- [x] SPP-09: Add loopback-only Admin fixtures and integration coverage.
  - Acceptance: fixtures stay local; production has no fixture details; writes
    remain unavailable.
  - Verify: 140 Python tests pass, including four Admin preview checks for the
    field allowlist, original-handler isolation, authorization, unchanged write
    responses, and loopback binding. Headless Chrome used the actual preview
    server to verify archived and detail fixtures, navigation, no write controls,
    no page Fetch/XHR or console issues, and no overflow at 320/768/1024/1440px.
    Built assets contain no Admin fixture strings.
  - Files: `tests/ui_preview.py`, `tests/test_superadmin_preview_pages.py`.

### Checkpoint: Admins

- [x] Both exact routes pass authorization tests; writes remain unavailable.
- [x] Preview isolation and responsive browser checks pass.

#### Gamified

- [x] SPP-10: Serve the exact Gamified GET route through Flask's React host;
  verify authorization and unchanged write behavior.
  - Acceptance: only the approved GET route returns the React host; writes
    retain their existing response.
  - Verify: all 13 `test_authorization.py` tests and all 18
    `test_superadmin_admin_accounts.py` tests pass. Checks cover exact route
    matching, SuperAdmin-only access, React-host CSP, and the unchanged 503
    response for the Gamified update write.
  - Files: `app.py`, `tests/test_authorization.py`,
    `tests/test_superadmin_admin_accounts.py`.
- [x] SPP-11: Add the React Gamified page.
  - Acceptance: exact route; preview-only, empty, and unavailable states; no
    data requests or write controls.
  - Verify: all 48 frontend tests pass; lint and build pass. Server-rendered
    checks cover populated, empty, and unavailable states. Headless Edge on the
    authorized local preview route confirmed the unavailable state, active
    Gamified navigation, no page overflow at 320/768/1024/1440px, no Fetch/XHR
    requests, and no console errors. Fixture-server wiring remains SPP-12.
  - Files: `frontend/src/routes.js`, `frontend/src/App.jsx`,
    `frontend/src/pages/SuperAdminGamified.jsx`, `frontend/src/App.css`,
    `frontend/src/routes.test.js`.
- [x] SPP-12: Add loopback-only Gamified fixtures and integration coverage.
  - Acceptance: fixtures stay local; production has no fixture values; writes
    remain unavailable.
  - Verify: all 144 Python tests, 50 frontend tests, lint, and build pass.
    Focused preview tests verify the field allowlist, production-host isolation,
    authorization, and unchanged 503 write response. Built assets contain no
    fixture activity name. Headless Edge on the loopback preview rendered the
    fixture with no Fetch/XHR requests or console issues and no page overflow at
    320/768/1024/1440px.
  - Files: `tests/ui_preview.py`, `tests/test_superadmin_preview_pages.py`.

### Checkpoint: Gamified

- [x] Exact route passes authorization tests; preview isolation and responsive
  browser checks pass.

### Checkpoint: Super Admin fixture-only pages

- [x] Each approved exact GET route is protected by Flask and resolves only to
  its intended React page.
- [x] Fixtures appear only in the local preview; no new live read or write is
  enabled.
- [x] Frontend tests, lint, build, Python tests, and browser checks pass.
- [x] All Jinja templates and unlisted routes remain unchanged.

### Checkpoint: Auth UI

- [x] `/` and `/login` render the React Login host with Flask-provided CSRF and
  safely serialized flash messages; the native `/login` POST contract and
  Flask authentication behavior remain unchanged.
- [x] All 187 Python tests and 57 frontend tests pass; frontend lint and
  production build pass.
- [x] Brand text contrast regression test proves at least 5.20:1 against the
  brightest possible mesh blend.
- [x] Browser verification at 320, 768, 1024, and 1440 CSS pixels found no
  horizontal overflow. Keyboard order, password visibility state, and native
  required-field validation work. No console errors or warnings, and no
  Fetch/XHR requests were observed.

### Approved React migration: Admin portal initial slice

Spec: [`SPEC-admin-portal.md`](../docs/SPEC-admin-portal.md). The route/API scope,
field allowlists, no-write boundary, and page/API status split were approved on
2026-11-27, along with the implementation plan in `tasks/plan.md`. ADM-01
through ADM-05 are implemented. ADM-04 makes the migrated Super Admin shell the
shared styling reference without changing Super Admin page-specific styles.
The design contract is recorded in `DESIGN.md`.

- [x] ADM-01: Add the three protected, field-limited Admin JSON reads. Focused
  API and authorization coverage passes.
- [x] ADM-02: Serve only the exact approved Admin React document routes.
  Focused tests cover exact paths, preserved statuses, development/production
  body classes, API exclusion, and unchanged unlisted routes. The full Python
  suite ran 199 tests: 198 passed, with the same unrelated Login stylesheet
  assertion failure noted above.
- [x] ADM-03: Share React sidebar behavior between Admin and Super Admin.
  All 62 frontend tests, lint, and build pass; browser checks confirm the
  preserved Super Admin navigation and the Admin shell's collapse, keyboard,
  and mobile drawer behavior.
- [x] ADM-04: Align shell styling without changing Super Admin page styling.
  All 63 frontend tests, lint, and build pass. Targeted Python stylesheet and
  host-class tests pass; the host tests used signed-cookie sessions because
  local Redis is unavailable. Browser checks covered the Admin shell fixture
  and Super Admin preview at 320, 768, 1024, and 1440 CSS pixels, with no
  horizontal overflow. Collapse and mobile drawer behavior, Escape, and focus
  return were verified. DevTools screenshot capture timed out, so checks used
  the accessibility tree and computed styles. The full `test_templates.py`
  run still has one unrelated Login stylesheet assertion failure;
  `test_authorization.py` fails its session-backed cases because Redis refuses
  the local connection.
- [x] ADM-05: Map only the approved Admin routes and render the dashboard
  unavailable and activities empty states. All 68 frontend tests, lint, and
  build pass. Browser checks confirmed both page titles, active navigation,
  messages, and no API request from activities. At 320, 768, 1024, and 1440
  CSS pixels, neither page had horizontal overflow. Mobile navigation opened
  and closed with Escape, returning focus to its trigger. No backend files
  changed.
- [x] ADM-06: Render the limited Admin self-profile through its protected API.
  The page reads only the existing profile endpoint and renders the approved
  username, role, and status fields without an edit action. All 80 frontend
  tests, changed-file ESLint, the production build, all 38 role-read tests, and
  five focused authorization and route tests pass. Browser checks confirmed the
  route and removed sidebar shortcut, with no horizontal overflow at 320, 768,
  1024, and 1440 CSS pixels. The mobile drawer opened and Escape closed it,
  returning focus to its trigger. The isolated browser had no signed-in
  session, so the API returned its expected 401. Full frontend lint still
  reports 15 errors in untouched shared UI and hook files. The full Python
  suite ran 200 tests, with one unrelated Login stylesheet assertion failure.
- [x] ADM-07: Render the approved student list and detail through protected
  APIs, with no write controls. The directory reads only the existing scoped
  student endpoint, preserves trimmed `search` URL state and browser history,
  and supports both protected detail routes. List and detail show only the
  approved four fields; no write control or backend change was added. All 92
  frontend tests, changed-file ESLint, the production build, and all 38
  role-read tests pass. Browser checks exercised search submission, URL
  trimming, Back navigation, the detail route and return link, and the
  unavailable state for the isolated browser's expected 401. The directory had
  no horizontal overflow at 320, 768, 1024, and 1440 CSS pixels. Full Python
  discovery ran 200 tests, with 199 passing and the same unrelated Login
  stylesheet assertion failure recorded under ADM-06. The authenticated
  populated state, compatibility route browser click-through, and Clear search
  click-through were not verified in the isolated browser session.
- [x] ADM-08: Verify loopback fixture isolation, routes, APIs, UI behavior,
  accessibility, responsive layouts, frontend checks, and Python tests.
  - Five focused preview tests, seven preview-page tests, all 38 Admin
    role-read tests, all 92 frontend tests, changed-file ESLint, and the
    production build pass. The fixture ID and name are absent from built
    assets. Full Python discovery ran 205 tests: 204 passed, with one unrelated
    Login stylesheet assertion failure.
  - Browser checks used the authenticated loopback fixture preview. Search,
    clear, populated/no-match list states, canonical and compatibility detail
    routes, missing-record state, and Back navigation worked. Both pages had no
    document-level overflow at 320/768/1024/1440px; keyboard table scrolling
    and mobile drawer Escape/focus return worked. Console errors and warnings
  were absent. See the ADM-08 verification record in
  [`SPEC-admin-portal.md`](../docs/SPEC-admin-portal.md).

### Approved React migration: Admin teacher records

Spec: [`SPEC-admin-teacher-records.md`](../docs/SPEC-admin-teacher-records.md),
approved 2026-11-28. The Admin active teacher list, archived list, and
read-only detail view use local loopback fixtures only. Flask remains the
authorization boundary. No teacher API, live read, or write is authorized.
The implementation plan is in `tasks/plan.md`; the Vite proxy must continue
through Flask rather than bypassing that boundary.

- [x] ADM-T01: Add exact React route records and the Admin Teachers unavailable
  state. Route tests cover approved and unknown paths. All 97 frontend tests,
  changed-file ESLint, and production build pass. Vite-only browser checks
  confirm the archived and detail states at 320/768/1024/1440px without
  horizontal overflow or API/XHR requests. Flask host and proxy verification
  remain for ADM-T02/T03. Full lint still reports 15 errors in untouched shared
  UI and hook files; the build has the existing runtime Flask stylesheet-path
  warnings.
- [x] ADM-T02: Serve the exact three document routes through Flask with status
  200 after authorization. All 18 authorization tests, 38 role-read tests, and
  4 auth UI tests pass. Coverage includes anonymous/wrong-role denial, exact
  paths and statuses, no teacher data reads, retained Jinja-preview CSP,
  production body classes, and unchanged API/write responses. Direct Flask-host
  browser checks cover all three views at 320/768/1024/1440px with no overflow,
  Fetch/XHR requests, or page console errors/warnings. APIs, reads, writes, and
  unrelated routes remain unchanged.
- [x] Checkpoint: Protected route hosts and denied-role behavior pass; no new
  fixture, data, or write behavior exists yet. Vite proxy browser checks confirm
  authorized hosts return 200, anonymous users reach Login, and a Student
  receives Flask's 403 without a React root.
- [x] ADM-T03: Keep the three document paths behind the Flask Vite proxy in
  development; test the configured origin. The custom-origin proxy test and all
  98 frontend tests pass; changed-file ESLint and production build pass. The
  build retains five existing Flask stylesheet paths for runtime resolution.
  Browser requests through Vite render all three hosts with no Fetch/XHR or page
  console errors.
- [x] ADM-T04: Replace the Admin teacher list Jinja fixture overrides with
  React hosts and route-specific, field-limited preview-data payloads. Active
  and archived React tables show only their approved fields; explicit empty
  states and the local-preview notice are present. Focused preview (10),
  authorization (18), and frontend (101) tests pass, as do changed-JavaScript
  ESLint and the production build. Authenticated browser checks covered both
  lists at 320/768/1024/1440px with no page overflow, Fetch/XHR, or page console
  issues; keyboard table scrolling and both route links work.
- [x] Checkpoint: Fixture lists are loopback-only, contain no credentials, and
  leave Jinja templates and write endpoints unchanged. Non-preview host tests
  confirm there is no preview data block or fixture data.
- [x] ADM-T05: Add local name search, URL/history behavior, empty/no-match
  states, and responsive table treatment. Only displayed names are searched;
  archived records remain unchanged. The search field, submit, and Clear stay
  within iCare tokens and use the documented keyboard focus outline. Browser
  checks confirmed trimmed Enter submission, name-only filtering, no-match,
  Clear, Back/Forward, and no Fetch/XHR or page console issues. Active layouts
  passed at 320/768/1024/1440px without page overflow; at 320px the form stacks
  and its visible controls are 44px high. All 106 frontend tests, changed-file
  ESLint, and the production build pass. The build retains five existing
  runtime-resolved Flask stylesheet paths.
- [x] ADM-T06: Add the exact read-only detail route, allowlisted fields,
  missing-fixture state, and working list/detail navigation. All 8 page tests,
  11 fixture-preview tests, 18 authorization tests, and 38 role-read tests pass;
  all frontend tests, changed-file ESLint, and the production build pass.
  Authenticated browser checks verified active and archived fixtures, unknown
  IDs, list/detail navigation with keyboard Enter, no page overflow at
  320/768/1024/1440px, and no Fetch/XHR or console issues.
- [x] Checkpoint: Focused tests and authenticated browser checks cover route
  authorization, fixture isolation, all interactions, keyboard access, and
  target widths.
- [x] ADM-T07: Run and record integrated Python, frontend, lint, build, and
  browser/network verification. All 108 frontend tests and changed-slice ESLint
  pass; the production build succeeds. The full Python suite ran 208 tests,
  with 207 passing and the previously recorded unrelated Login stylesheet
  assertion failing in isolation as well. Full frontend lint reports 15 errors
  in existing shared UI/hook files outside this slice. No checks were weakened.
  Production HTML/assets contain no teacher fixture values. Authenticated
  browser checks cover search/history, active and archived lists/details,
  unknown ID, keyboard return navigation, the four target widths, no
  Fetch/XHR, and no console issues.

### Approved React migration: Admin unavailable views

Spec: [`SPEC-admin-unavailable-pages.md`](../docs/SPEC-admin-unavailable-pages.md).
This UI-only slice keeps the existing Admin authorization, HTTP `503` responses,
unavailable messages, and all read/write boundaries.

- [x] Migrate the exact Student Accounts, Enrollment list/detail, and Reports
  GET routes to the React host. Focused route, proxy, page, and authorization
  tests pass. Authenticated browser checks verified HTTP 503, route-specific
  messages, active navigation, no Fetch/XHR or page controls, and no horizontal
  overflow at 320/768/1024/1440px. The return link is 44px high; mobile
  navigation opens/closes, and Tab then Enter follows the return link. The
  target console showed the expected 503 document response plus Vite/React
  development messages. DevTools screenshot capture timed out, so the rendered
  tree and computed styles were inspected instead.

## Phase 1: Foundation

- [x] F01 — Record the iCare UI design contract.
- [x] F02 — Add shared Jinja shell, partials, and design tokens.
- [x] F03 — Add test-only Jinja fixtures and render checks.

### Checkpoint: Foundation

- [x] Shared base renders; fixture tests work without database calls.
- [x] Design contract preserves iCare identity and records responsive/accessibility rules.

## Phase 2: Public and Student Pages

- [x] F04 — Rebuild Login to match the supplied screenshot reference.
- [ ] F05 — Rebuild student hub and profile.

> Note: the Login redesign uses `static/icare_logo2.png`. `static/logo.png` was
> removed; do not restore it, and update stale references in the relevant UI
> slices. The separate root `profile.html` is not connected to any Flask route,
> so it remains untouched pending confirmation; no route was added.

### Checkpoint: Public/Student

- [ ] Login, student hub, and profile render with fixtures and work at target widths.

## AUTH Sequence (resumes after the frontend rebuild)

The remaining AUTH implementation follows the frontend rebuild. See
[`tasks/plan.md`](plan.md) for acceptance criteria and the completed local
scope review.
AUTH-03 migrations through `20261127020000` are applied and pgTAP-verified
locally; the approved schema and RLS criteria are checked, while empty-state
acceptance remains open. AUTH-06 route and data-scope criteria are verified.
TB-02 remains a separate approved write scope and is tested against local
Supabase. No production project was changed.

- [x] AUTH-01 — Define the role-read data contract.
- [x] AUTH-02 — Create the Auth profile schema and RLS.
- [ ] AUTH-03 — Add the minimum domain schema for role reads.
- [x] AUTH-04 — Configure Supabase and application secrets safely.
- [x] AUTH-05 — Implement username-based Supabase Auth and Flask sessions.
- [x] AUTH-06 — Enforce the route authorization matrix.
- [x] AUTH-07 — Provision the first SuperAdmin manually.
  - Setup procedure: [`docs/supabase-setup.md`](../docs/supabase-setup.md).
    The owner-created local identity and sign-in were verified on 2026-11-27;
    no credentials were shared or added to source.
- [x] AUTH-08 — Restore SuperAdmin read pages.
  - Only the field-limited Admin Accounts read is enabled. The empty state,
    populated test response, role denial, and deferred writes were verified
    locally; no hosted Supabase changes were made.
- [x] AUTH-09 — Restore Admin read pages.
  - Existing-schema Admin student/profile reads are restored; unsupported
    pages, including dashboard counts, remain explicit 503 states.
  - Verification: all 9 focused role-read tests and the full 158-test Python
    suite pass; frontend tests (50), lint, and build pass. Automated tests cover
    populated, empty, and error states, detail isolation, and scoped fields.
    On 2026-11-27, the owner signed in as local Admin1; the Students page showed
    its empty state, and the dashboard showed the documented unavailable state.
    No student data was shared, no database reset was performed, and no hosted
    Supabase changes were made.
- [x] AUTH-10 — Restore Teacher read pages.
  - Dashboard, assigned roster/detail, and attendance GET views use
    authenticated Teacher-scoped reads. Learning progress and report history
    remain explicitly unavailable because the approved schema has no score or
    report-history data; attendance, report, and score writes remain blocked.
  - Verification: all 23 focused role-read tests and all 172 Python tests pass.
    Local attendance RLS pgTAP passed all 44 checks. The loopback fixture
    preview was browser-checked at 320/768/1024/1440px for dashboard, roster
    search/detail, calendar/date, and unavailable states. There was no page
    overflow; keyboard sidebar toggles and calendar date navigation worked.
    The unsupported routes intentionally return 503; those document failures
    appear as browser network errors, with no JavaScript errors on successful
    views. No hosted Supabase changes were made.
- [x] AUTH-11 — Restore Student read pages.
  - `/Dashboard` reads only `first_name,last_name` through the signed-in
    Student's user-scoped Supabase client, filtered by authenticated
    `profile_id` and daycare. Unsupported family/demographic fields remain
    absent, and game-score writes remain unavailable.
  - Verification: 181 Python tests pass; the local Student RLS pgTAP suite
    passes all 37 assertions. Browser fixture checks at 320/768/1024/1440px
    and simulated 200% zoom show no horizontal overflow. Keyboard checks cover
    skip navigation, the mobile drawer, and the profile dialog. All sidebar
    controls and ten game links were clicked; game destinations returned 200.
    No hosted Supabase changes were made.
- [x] AUTH-12 — Verify and document the role-read milestone.
  - Verified: all 181 Python tests pass; local pgTAP passes all 226 assertions;
    the live Auth verifier passes against loopback Supabase and Redis, including
    the authenticated Teacher empty-roster state and own-vs-other profile RLS.
    The verifier removes only its fixtures and only Redis keys created during
    that run. `docs/supabase-setup.md` now covers environment variables,
    migrations, manual SuperAdmin provisioning, and local verification.
  - Still open: browser-check each role's live read pages, console, and network
    responses using isolated local Auth accounts. The browser fixture preview
    was checked but is not evidence of a live Supabase read.

AUTH-04 configuration is complete: environment-backed settings, production
validation, cookie defaults, response security headers, and the local disabled
self-sign-up setting are covered by tests.

AUTH-05 is complete and verified locally: Supabase-backed sign-in, server-side
Redis sessions, an opaque HttpOnly/SameSite cookie, login/logout CSRF, generic
failures, shared rate limits, and refresh-token revocation on logout.
`supabase/tests/verify_auth_login.py` reproduces the live checks against local
Supabase and Redis and removes its own fixtures. No hosted project was changed.

AUTH-06's route matrix is enforced and verified: a profile-backed policy in
`auth.py` replaces the session-role decorators and the inline Teacher calendar
check, and games stay public. Super Admin is denied Admin, Teacher, and Student
routes; only the field-limited Admin Accounts RPC is approved for data reads.
Local RLS scopes role data to the provisioned daycare, linked Student profiles,
and Teacher batch assignments, including historical assignment periods.
Deferred writes remain unavailable except for the separately approved TB-02
operations. AUTH-08 through AUTH-11 restore approved reads; unsupported views
remain unavailable.
Unsupported data routes continue returning explicit unavailable responses.

### Checkpoint: Supabase foundation

- [ ] AUTH-01 through AUTH-03 complete; migrations apply to a non-production project and anonymous access is denied.
- [ ] No production records or accounts are seeded by tests.

### Checkpoint: Auth and SuperAdmin bootstrap

- [x] AUTH-04 through AUTH-07 complete; role checks pass and the owner-created SuperAdmin can sign in.

### Checkpoint: Role read access

- [ ] AUTH-08 through AUTH-11 complete; each role sees permitted data or a useful empty state.
- [ ] Other write workflows and data migration remain deferred until separately approved.

## Approved Feature: Teacher, Section, and Batch Management

This is a feature-specific exception for scoped Admin management and Teacher
attendance. The full acceptance criteria and verification steps are in
[`tasks/plan.md`](plan.md). Keep all migrations local-first; do not reset or
change production. Preserve the existing unchecked tasks above and below.

- [ ] TB-01: Confirm canonical identity/history mappings, lifecycle rules, schedule paths, attendance grain/corrections, and assignment-history access. Archive behavior is now recorded; legacy application/enrollment reconciliation and import remain deferred. Activity writes remain out of scope.
- [x] TB-02: Add additive local schema, constraints, and narrowly scoped RLS, including attendance correction history and daycare-local assignment checks.
- [ ] TB-03: Add Admin school-year, section, and batch management.
- [ ] TB-04: Add Admin teacher assignment with atomic schedule-conflict enforcement.
- [ ] TB-05: Add Admin student-to-batch placement with history and duplicate protection.
- [ ] TB-06: Add assigned-batch Teacher roster and authorized attendance writes.
- [ ] TB-07: Verify local role matrix, database invariants, regression, responsive UI, and accessibility.

### Checkpoint: Teacher, Section, and Batch

- [x] Product scope is one public daycare; municipal staff are Admin, and Super
  Admin is reserved for the technical owner. Retain `daycares` and
  `profiles.daycare_id` as internal scope references and provision one daycare
  only; no tenant onboarding or selection is in scope.
- [x] Attendance duplicate grain is confirmed as one record per student-batch placement per calendar date.
- [x] Attendance uses existing `Present`/`Absent` statuses; current assigned Teachers can correct with prior/new status, actor, and timestamp audit history.
- [x] Batch schedules are weekly recurring slots in local daycare time, bounded by the school year.
- [x] Ended Teacher-to-batch assignments grant read-only access to records from their active period; no post-assignment attendance writes.
- [x] A student record may predate login provisioning; its optional Student-profile link must be unique.
- [ ] Remaining TB-01 item: map legacy application/enrollment history separately from canonical student and batch-placement history. Legacy reconciliation and import remain deferred.
- [x] The daycare/timezone, school-structure, student, placement, attendance, and correction-history migrations are applied and tested against local Supabase.
- [x] Local pgTAP covers the profile, school-structure, student, placement, assignment, schedule, attendance, correction-history, and role-access invariants (226 assertions).
- [x] Student and placement DDL plus pgTAP coverage are applied and pass locally.
- [x] Teacher assignment and recurring schedule DDL plus RLS pgTAP coverage are applied and pass locally; `python supabase/tests/verify_timetable_concurrency.py` passes both conflict insert orders, an assignment/archive race, and reversed multi-table updates.
- [x] Attendance is unique per placement/date; only currently assigned Teachers can create or correct it, with immutable same-transaction correction history. Assignment authorization uses the required daycare timezone.
- [x] `python supabase/tests/verify_timetable_concurrency.py` also passes an assignment-ending race against attendance insertion.
- [ ] Admin and Teacher workflows pass local browser checks.
- [x] No production database, account, or existing record was changed.

## Phase 3: Role Portals

The initial Super Admin slice is tracked above. These original F17/F18 tasks
remain unchecked until their full React host and first-slice acceptance criteria
in `tasks/plan.md` are complete. F19-F21 remain outside the approved slice.

- [ ] F06 — Rebuild Admin shell.
- [ ] F07 — Admin dashboard and activities.
- [ ] F08 — Admin teacher management.
- [ ] F09 — Admin student lists.
- [ ] F10 — Admin student details and account editing.
- [ ] F11 — Admin enrollment workflow.
- [ ] F12 — Admin reports and profile.
- [ ] F13 — Rebuild Teacher shell.
- [ ] F14 — Teacher dashboard, roster, and student detail.
- [ ] F15 — Teacher attendance.
- [ ] F16 — Teacher progress and reports.
- [ ] F17 — Rebuild Super Admin shell.
- [ ] F18 — Super Admin dashboard and admin management.
- [ ] F19 — Super Admin teacher management.
- [ ] F20 — Super Admin student management.
- [ ] F21 — Super Admin gamified page.

> Super Admin pages remain in the visual inventory for the existing routes.
> Treat this role as technical-owner-only; do not infer routine municipal
> operations or approve operational data reads from the visual task list.

### Checkpoint: Role Portals

- [ ] All role pages render with fixture data and preserve route/context contracts.
- [ ] Forms, lists, filters, navigation, and unavailable states are keyboard-accessible and responsive.

## Phase 4: Learning Games

- [ ] F22 — Build shared game shell and presentation.

For each category, complete the selector slice first, then the four round slices. The selector slice covers the hub plus four difficulty pages (5 templates); each round slice covers 3 templates. See the shared game-slice contract and file mapping in `tasks/plan.md`.

### Animals

- [ ] G01-S — Animals hub and difficulty selectors.
- [ ] G01-E — Animals easy rounds.
- [ ] G01-M — Animals medium rounds.
- [ ] G01-H — Animals hard rounds.
- [ ] G01-X — Animals extreme rounds.

### Bodyparts

- [ ] G02-S — Bodyparts hub and difficulty selectors.
- [ ] G02-E — Bodyparts easy rounds.
- [ ] G02-M — Bodyparts medium rounds.
- [ ] G02-H — Bodyparts hard rounds.
- [ ] G02-X — Bodyparts extreme rounds.

### Colors

- [ ] G03-S — Colors hub and difficulty selectors.
- [ ] G03-E — Colors easy rounds.
- [ ] G03-M — Colors medium rounds.
- [ ] G03-H — Colors hard rounds.
- [ ] G03-X — Colors extreme rounds.

### Days & Months

- [ ] G04-S — Days & Months hub and difficulty selectors.
- [ ] G04-E — Days & Months easy rounds.
- [ ] G04-M — Days & Months medium rounds.
- [ ] G04-H — Days & Months hard rounds.
- [ ] G04-X — Days & Months extreme rounds.

### Fruits & Vegetables

- [ ] G05-S — Fruits & Vegetables hub and difficulty selectors.
- [ ] G05-E — Fruits & Vegetables easy rounds.
- [ ] G05-M — Fruits & Vegetables medium rounds.
- [ ] G05-H — Fruits & Vegetables hard rounds.
- [ ] G05-X — Fruits & Vegetables extreme rounds.

### Letters

- [ ] G06-S — Letters hub and difficulty selectors.
- [ ] G06-E — Letters easy rounds.
- [ ] G06-M — Letters medium rounds.
- [ ] G06-H — Letters hard rounds.
- [ ] G06-X — Letters extreme rounds.

### Numbers

- [ ] G07-S — Numbers hub and difficulty selectors.
- [ ] G07-E — Numbers easy rounds.
- [ ] G07-M — Numbers medium rounds.
- [ ] G07-H — Numbers hard rounds.
- [ ] G07-X — Numbers extreme rounds.

### Opposites

- [ ] G08-S — Opposites hub and difficulty selectors.
- [ ] G08-E — Opposites easy rounds.
- [ ] G08-M — Opposites medium rounds.
- [ ] G08-H — Opposites hard rounds.
- [ ] G08-X — Opposites extreme rounds.

### Shapes

- [ ] G09-S — Shapes hub and difficulty selectors.
- [ ] G09-E — Shapes easy rounds.
- [ ] G09-M — Shapes medium rounds.
- [ ] G09-H — Shapes hard rounds.
- [ ] G09-X — Shapes extreme rounds.

### Weather

- [ ] G10-S — Weather hub and difficulty selectors.
- [ ] G10-E — Weather easy rounds.
- [ ] G10-M — Weather medium rounds.
- [ ] G10-H — Weather hard rounds.
- [ ] G10-X — Weather extreme rounds.

### Checkpoint: Games

- [ ] All 10 categories use the shared game presentation.
- [ ] Existing game interactions/local progress remain intact; no fake database persistence is introduced.

## Phase 5: Verification and Handoff

- [ ] F23 — Run full UI regression and accessibility review.
- [ ] F24 — Document local UI verification in README.

### Checkpoint: Complete

- [ ] All 214 templates are covered and accepted.
- [ ] Responsive, accessibility, fixture, route, and browser checks are complete.
- [ ] Supabase read access is limited to approved role pages; the React/Vite
  migration preserves the Flask security and business-logic boundary.
- [ ] Write workflows and game-score persistence remain deferred; no fake success or production fixture data exists.

## Approved scope update: Super Admin Games & Activities catalog

Spec: [`SPEC-superadmin-games-activities.md`](../docs/SPEC-superadmin-games-activities.md).

- [x] SPP-13: Add the exact protected Flask GET host and Super Admin-only role
  entry. Test anonymous, all other roles, unapproved path variants, and method
  behavior. Files: `app.py`, `core/auth.py`, `tests/test_authorization.py`.
- [x] SPP-14: Extract and reuse the existing ten category records without
  changing Student Dashboard destinations or artwork. Verify all ten records
  and existing links. Files: `frontend/src/features/gameCategories.js`,
  `frontend/src/pages/StudentDashboard.jsx`,
  `frontend/src/pages/StudentDashboard.test.js`.
- [x] SPP-15: Add the exact React route and read-only catalog page, with render
  coverage for category labels, artwork, and absence of controls or data calls.
  Files: `frontend/src/routes.js`, `frontend/src/routes.test.js`,
  `frontend/src/App.jsx`, `frontend/src/pages/SuperAdminGamesActivities.jsx`,
  `frontend/src/pages/SuperAdminGamesActivities.test.js`.
- [x] SPP-16: Activate the Super Admin sidebar link, style the responsive
  image-and-label catalog, and verify keyboard focus, network/console behavior,
  and no overflow at 320/768/1024/1440 CSS pixels. Files:
  `frontend/src/components/roleNavigation.js`,
  `frontend/src/components/roleNavigation.test.js`,
  `frontend/src/components/RoleShell.jsx`,
  `frontend/src/components/RoleShell.test.js`, `frontend/src/App.css`.
- [x] Checkpoint: All 348 Python tests and 265 frontend tests pass. Changed-file
  ESLint and the production build pass; five existing Flask stylesheet paths
  remain runtime-resolved. Repository-wide ESLint still reports 47 existing
  errors in untouched files. Browser checks loaded the exact page and
  all ten artwork assets, with no console errors/warnings or horizontal page
  overflow at 320/768/1024/1440 CSS pixels. The catalog made no category-data
  requests; the shared shell made its existing unread-count requests. Keyboard
  focus showed a visible 3px outline. A breakpoint regression test and browser
  check confirm the mobile Menu trigger is hidden at 768px, while the mobile
  drawer still opens and Escape returns focus to its trigger. `/super_admin/gamified`,
  student game routes, and game mechanics remain unchanged.

## Approved follow-up: Super Admin live Teacher records

Spec: [`SPEC-superadmin-teacher-records.md`](../docs/SPEC-superadmin-teacher-records.md).  
Plan: [`tasks/plan.md`](plan.md), SALT-01 through SALT-06. The Teacher scope is
approved and the plan was approved on 2026-12-01. The user approved an
architecture amendment: use a dedicated, non-exposed `superadmin_private`
schema, leaving shared `private` access unchanged. SALT-01's implementation,
local tests, and review are complete. Student records and Admin details remain
separate specs. Preserve all existing unchecked tasks.

- [x] **SALT-01: Add and verify the read-only database functions**
  - Acceptance: `superadmin_private` functions return only the five approved
    Teacher fields, authorize active SuperAdmins before exposing rows or
    validation behavior, and support status scope, search, stable ordering,
    pagination, and UUID detail lookup. Anonymous execution is denied. Preserve
    the shared `private` schema's existing privileges; make no table, column,
    RLS policy, table grant, or unrelated role permission changes.
  - Verify: `supabase migration new superadmin_teacher_records`, local-only
    `supabase migration up`, and
    `supabase test db supabase/tests/superadmin_teacher_records_rls_test.sql`.
    Result: the initial migration was corrected to use `superadmin_private`
    from the outset; the follow-up converges the previously applied local
    state and restores shared `private` access. A cross-model review caught the
    intermediate migration-order issue and integer/bigint argument-conversion
    bypass; both are fixed, with numeric arguments validated before casts.
    Focused pgTAP passes 72/72; the full local database suite passes 570/570
    across 18 files; security advisors report no issues. The follow-up was
    replayed transactionally on local, with no remote migration or database
    reset. A post-fix review's suspected assertion-count mismatch was not
    reproducible: the file has 72 assertions and pgTAP reported `Tests=72`,
    `PASS`. Cross-model review was skipped per user choice.
  - Files: `supabase/migrations/20261201081357_superadmin_teacher_records.sql`,
    follow-up migration, `supabase/tests/superadmin_teacher_records_rls_test.sql`.

- [x] **SALT-02: Add protected Flask APIs**
  - Acceptance: exact list/detail envelopes and field allowlists; input and
    response validation; central SuperAdmin authorization; no provider call for
    denied requests; UUID page detail support; existing numeric fixture route
    and writes unchanged.
  - Verify: the focused Teacher API suite passes 13/13. The combined
    `.\.venv\Scripts\python.exe -m unittest tests.test_superadmin_teacher_records tests.test_authorization tests.test_superadmin_admin_accounts`
    run passes 54/54, covering role denials before scoped-provider calls, live
    UUID and legacy numeric detail routes, and existing authorization/write
    behavior.
  - Files: `app.py`, `core/auth.py`,
    `tests/test_superadmin_teacher_records.py`.

- [x] **SALT-03: Add frontend API contract and UUID route parsing**
  - Acceptance: reject malformed or expanded response shapes; accept exact
    numeric preview and UUID live detail paths only; encode search/page values.
  - Verify: `npm --prefix frontend test` passes 287/287, including allowlist,
    pagination metadata, exact routes, and encoded search/page values.
  - Files: `frontend/src/routes.js`, `frontend/src/routes.test.js`,
    `frontend/src/features/superadminTeachers.js`,
    `frontend/src/features/superadminTeachers.test.js`.

- [x] **SALT-04: Connect Teacher lists and details**
  - Acceptance: live API loading, empty, error, and not-found states; live
    search/pagination and archived selection; five-field live display; no total
    count or write requests; preview remains fixture-only with no API calls.
  - Verify: 287 frontend tests pass; changed-file ESLint and production build
    pass. Authenticated browser checks verified active/search/clear, archived
    empty state, UUID detail, 404, 400 error state, page-2/previous-page
    navigation, keyboard use, GET-only Teacher API calls, and
    320/768/1024/1440px layouts without page overflow. The local browser data
    has only two active rows, so the enabled next-page result is covered by
    frontend tests.
  - Files: `frontend/src/pages/SuperAdminTeachers.jsx`,
    `frontend/src/pages/SuperAdminTeachers.test.js`,
    `frontend/src/components/SuperAdminRecordsFooter.jsx`.

- [x] **SALT-05: Update source specifications after implementation**
  - Acceptance: update the capability map and existing Super Admin specs to
    distinguish this live Teacher exception from remaining fixture-only pages;
    mark the Teacher delta implemented without widening Students, Admin
    details, or other modules.
  - Verify: reviewed each changed spec against exact frontend/Flask routes, the
    API field allowlist, and final migration; Student/Admin-detail boundaries
    remain unchanged.
  - Files: `docs/CAPABILITY-MAP-frontend-react.md`,
    `docs/SPEC-superadmin-portal.md`,
    `docs/SPEC-superadmin-preview-pages.md`,
    `docs/SPEC-superadmin-teacher-records.md`,
    `docs/SPEC-superadmin-ui-refresh.md`.

- [x] **SALT-06: Complete local and browser verification**
  - Acceptance: full Python/frontend tests, changed-file lint, build, local
    pgTAP, authenticated browser route/network/console checks, keyboard
    interaction, and 320/768/1024/1440 CSS-pixel layouts. No remote migration,
    database reset, or unrelated worktree changes.
  - Verify: Python unittest discovery 383/383; frontend tests 287/287;
    changed-file ESLint passes; production build succeeds with five existing
    Flask CSS paths resolved at runtime; focused local pgTAP passes 72/72.
    Authenticated browser checks covered active/search/clear, archived empty,
    UUID detail, 404, 400 unavailable state, page-2/previous-page navigation,
    keyboard use, GET-only Teacher API requests, and all four required
    viewports without page overflow. The only browser console errors were the
    expected resource errors for deliberate HTTP 400/404 checks. Two active
    local rows meant a live populated next page was unavailable; frontend tests
    cover that path. Chrome offline emulation showed its own
    `ERR_INTERNET_DISCONNECTED` page, so transport-level offline behavior was
    not visually verified; component tests cover the unavailable state, and the
    browser confirmed it through the controlled HTTP 400 path. The verifier's
    temporary rows and Redis keys were cleaned and verified absent. No remote
    migration or database reset was performed.
  - Files: `tasks/plan.md`, `tasks/todo.md`.

### Checkpoint: Super Admin live Teacher records

- [x] All SALT-01 through SALT-06 criteria pass.
- [x] Access remains limited to active SuperAdmin readers and the five approved
  fields. All writes and other modules' reads remain unchanged.
