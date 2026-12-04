# Implementation Plan: iCare Frontend and Supabase Access Restoration

## Overview

Migrate the user-facing experience incrementally from Flask/Jinja to React/Vite, covering public and student pages, Admin, Teacher, Super Admin, and all 170 learning-game pages. Flask remains authoritative for authentication, sessions, authorization, data, and business rules. The product serves one public standalone daycare; municipal staff use Admin, and Super Admin is reserved for the technical owner. A separately approved Teacher, Section, and Batch feature adds only its explicitly scoped management and attendance writes; unrelated write workflows and game-score persistence remain deferred. Preserve existing routes and form contracts, and never claim that unavailable writes succeeded.

## Approved scope update: incremental React migration

On 2026-11-26, React/Vite was approved as an exception to the earlier Jinja-only
direction. The capability map and module specs define the detailed contracts:

- [`CAPABILITY-MAP-frontend-react.md`](../docs/CAPABILITY-MAP-frontend-react.md)
- [`SPEC-react-host.md`](../docs/SPEC-react-host.md)
- [`SPEC-superadmin-portal.md`](../docs/SPEC-superadmin-portal.md)
- [`SPEC-auth-ui.md`](../docs/SPEC-auth-ui.md)
- [`SPEC-admin-portal.md`](../docs/SPEC-admin-portal.md)
- [`SPEC-admin-teacher-records.md`](../docs/SPEC-admin-teacher-records.md)

The first user-facing slice is the Super Admin dashboard, Admin Accounts, and
registration preview. Admin Accounts is the only live read in that initial
slice, restricted to `id`, `username`, `role`, `status`, and `created_at`.
Dashboard sample data remains limited to the loopback fixture preview.
Registration remains a client-only preview: it must not create an account or
transmit a password or selected file. The approved follow-up scope for nine
other Super Admin pages is defined in
[`SPEC-superadmin-preview-pages.md`](../docs/SPEC-superadmin-preview-pages.md).
Their fixture-preview behavior remains local-only; the Teacher routes have a
separate, protected live-read exception in
[`SPEC-superadmin-teacher-records.md`](../docs/SPEC-superadmin-teacher-records.md).
All other reads and writes remain unavailable unless separately approved.

The approved build order is `react-host` → `superadmin-portal` → `auth-ui` →
`admin-portal` → `admin-teacher-records` → `admin-enrollment` →
`admin-reports` → `admin-student-lifecycle` → `admin-management-forms` →
`teacher-portal` → `student-portal` → `learning-games` →
`migration-verification`. The Admin teacher-records spec is approved; each
later Admin module still needs its own detailed approval before implementation.
Existing unchecked F05–F24 work remains in the inventory; this order does not
mark those tasks complete or authorize reads or writes outside the approved
modules.

### `auth-ui`: React login presentation

**Spec:** [`SPEC-auth-ui.md`](../docs/SPEC-auth-ui.md)

**Description:** Render the existing Login presentation in React while Flask
continues to own authentication, CSRF, session handling, rate limits, errors,
and role redirects. Preserve the existing `/` and `/login` page routes, native
same-origin POST, and `username`/`password` fields.

**Design rationale:** Keep the Login-only dark visual exception because it
separates the sign-in task from role portals while the existing wordmark carries
 ICARE identity. The established local Fredoka and Inter faces remain in use.

**Design Read:** A sign-in screen for daycare staff and students, using the
established ICARE dark Login treatment at ENERGY 2 / RHYTHM 2 / MOTION 1.

**Antislop override:** Keep the uppercase Login eyebrow at 0.14em letter
spacing as a one-case brand exception, confirmed by the user on 2026-11-27.

**Acceptance criteria:**

- [x] Existing `/` and `/login` GETs render the React Login page through Flask;
  no catch-all or new authentication endpoint is added.
- [x] The form submits `csrf_token`, `username`, and `password` to `/login`.
- [x] Flask credential validation, CSRF, rate limiting, session rotation,
  generic errors, role redirects, and logout behavior remain unchanged.
- [x] Flash messages reach React as safely encoded JSON and render with
  accessible status or alert semantics.
- [x] The password visibility control remains keyboard-operable, named, and
  stateful.

**Verification (2026-11-27):** All 187 Python tests and 57 frontend tests pass.
Frontend lint and production build pass. The build reports five existing
absolute CSS paths that remain runtime-resolved. The login contrast regression
test proves at least 5.20:1 for white brand text against the brightest possible
mesh blend. The local fixture browser verified `/login` at 320, 768, 1024, and
1440 CSS pixels with no horizontal overflow. Keyboard navigation reached
username, password, password toggle, and submit in order; Enter toggled
password visibility and exposed its state. Empty submission showed native
required-field validation. The page had no console errors or warnings and made
no Fetch/XHR requests.

### `admin-portal`: Initial React slice

**Spec:** [`SPEC-admin-portal.md`](../docs/SPEC-admin-portal.md)

**Status:** Scope and implementation plan approved on 2026-11-27.

**Description:** Migrate the Admin shell, dashboard-unavailable and activities
states, self-profile, and approved student directory/detail reads to React. Add
only the three protected JSON endpoints in the spec. Flask continues to own
authorization, daycare scope, database access, and all unavailable writes.
Unlisted Admin pages remain on their current handlers.

**Design rationale:** Use the common iCare sidebar and light-system tokens so
the Admin shell matches the other converted roles. Keep the student directory
table compact and readable; the Airtable reference informs table hierarchy and
dividers only, not ICARE branding. Dashboard counts stay unavailable rather
than being replaced with sample numbers.

**Design Read:** A daycare staff work portal for municipal Admin users, in
iCare's light soft SaaS style, at ENERGY 2 / RHYTHM 2 / MOTION 1.

**Acceptance criteria:**

- [ ] Only the exact routes listed in `docs/SPEC-admin-portal.md` return the React
  document; no catch-all is introduced.
- [ ] APIs return only the approved profile and four-field student
  allowlists, with Admin-only authorization and daycare scope derived from the
  authenticated user.
- [ ] Existing document routes, login/logout, data errors, and unsupported Admin
  pages retain the approved statuses and behavior recorded in the spec.
- [ ] Dashboard counts, student/family fields beyond the allowlist, and all
  deferred writes remain unavailable.
- [ ] The shared role sidebar has consistent desktop, collapsed, and mobile
  drawer behavior, preserving the existing Admin destinations.
- [ ] Loading, empty, no-match, not-found, and unavailable states are accessible
  and accurately describe the existing data boundary.

**Implementation tasks:**

#### ADM-01: Add the approved Admin JSON reads

Add `/api/admin/profile`, `/api/admin/students`, and
`/api/admin/students/<uuid:student_id>` with the exact success and error
contracts in the spec. Reuse `_load_admin_student_records`; keep its scoped
client, stable ordering, search semantics, all-record behavior, and four-field
select list.

**Verification:** Focused tests cover response envelopes and exact keys,
authentication and role denial, denied requests without scoped data-client calls,
scoped-client use, search, records beyond 500 rows, detail isolation, missing
records, and generic provider failures.

**Files likely touched:** `app.py`, `auth.py`, `tests/test_role_reads.py`,
`tests/test_authorization.py`  
**Estimated scope:** Medium

**Result:** Implemented. Admin API and authorization tests pass. The current
full-suite run has one unrelated failure in
`test_login_stylesheet_has_responsive_layout_and_accessible_focus`; the Login
stylesheet's blend-mode declaration does not match that test's expected string.
This was not changed as part of ADM-01.

#### ADM-02: Serve exact Admin React document routes

Convert only the initial exact document routes to the React host. Preserve the
dashboard's `503`; list, detail, profile, and activities host requests return
the host and consume data/error status from their approved JSON endpoints.
Inject the appropriate role body class in development and production.

**Verification:** Anonymous and wrong-role requests remain denied. Tests verify
exact routes, titles, body classes, dashboard status, API/auth exclusions, and
unchanged handlers outside this slice.

**Files likely touched:** `app.py`, `templates/react_host.html`,
`tests/test_auth_ui.py`, `tests/test_authorization.py`  
**Estimated scope:** Small

**Result:** Implemented. Focused route, authorization, host-class, and status-split
tests pass. The full Python suite ran 199 tests: 198 passed, with one unrelated
failure in `test_login_stylesheet_has_responsive_layout_and_accessible_focus`;
its expected Login blend-mode string does not match the existing stylesheet.
Login files were left unchanged. This checkpoint changes document hosting only;
the Admin React route records and page views remain in ADM-05 through ADM-07.

#### ADM-03: Share React role-shell behavior

Extract the responsive sidebar behavior into one role-shell component. Keep
Super Admin navigation unchanged and add the existing Admin destinations,
active route, profile link, and CSRF-protected Logout form through role
configuration.

**Verification:** Frontend tests cover the role navigation configuration;
production build and browser checks confirm Super Admin regression behavior and
Admin menu keyboard, collapse, and drawer behavior.

**Files likely touched:** `frontend/src/components/RoleShell.jsx`,
`frontend/src/components/SuperAdminShell.jsx`,
`frontend/src/components/AdminShell.jsx`,
`frontend/src/components/roleNavigation.js`,
`frontend/src/components/RoleShell.test.js`,
`frontend/src/components/roleNavigation.test.js`  
**Estimated scope:** Medium

**Result:** Implemented the shared role shell and role-specific navigation.
Super Admin destinations, grouping, brand, and active-page behavior are
preserved; Admin keeps its existing destinations and profile link. Both roles
use the existing CSRF-protected POST Logout form. All 62 frontend tests, lint,
and the production build pass. Browser checks confirmed the Super Admin
navigation and desktop collapse, plus Admin collapse and mobile drawer
keyboard behavior (Escape, focus return, backdrop close). Flask and
authorization behavior were not changed.

#### ADM-04: Apply the common shell styling to both roles

Move shared sidebar selectors to the common role-shell class while leaving
Super Admin page-specific styles scoped to Super Admin. Keep the existing
Super Admin body class and add the common role-shell class for both roles.

**Verification:** CSS tests check identical sidebar tokens and active/focus
states. The Super Admin pages retain their current layout; Admin pages use the
same width, colors, spacing, focus, and responsive drawer rules.

**Files likely touched:** `static/css/superadmin.css`, `frontend/src/App.css`,
`frontend/index.html`, `tests/test_templates.py`,
`frontend/src/App.css.test.js`  
**Estimated scope:** Small

**Result:** Implemented. Shared React shell styling targets `.role-shell` while
retaining `.superadmin-portal` for unmigrated Super Admin templates. Page-only
rules remain scoped to Super Admin. `DESIGN.md` records the migrated Super
Admin shell as the shared sidebar reference.

All 63 frontend tests, lint, and the production build pass. Targeted Python
stylesheet and host-class tests pass; the route-host tests used the signed-cookie
session interface because local Redis is unavailable. Browser checks covered
the Admin shell fixture and Super Admin preview at 320, 768, 1024, and 1440 CSS
pixels, with no horizontal overflow. Computed styles confirmed the shared
sidebar width, surface, border, active state, desktop collapse, and mobile
drawer. Admin mobile navigation opened and closed with Escape, returning focus
to its trigger. DevTools screenshot capture timed out, so visual checks used the
accessibility tree and computed styles.

#### ADM-05: Add Admin route mapping and static states

Map only the dashboard, activities, profile, student-list, and existing student
detail aliases to React route records. Add the dashboard unavailable and
activities empty-state presentations. Keep both detail aliases exact; add no
wildcard.

**Verification:** Node tests cover exact routes and unknown paths. Frontend
tests and the browser verify the dashboard message, activities empty state,
shell navigation, title, and no fabricated content.

**Files likely touched:** `frontend/src/routes.js`,
`frontend/src/routes.test.js`, `frontend/src/App.jsx`,
`frontend/src/pages/AdminDashboard.jsx`,
`frontend/src/pages/AdminActivities.jsx`, `frontend/src/App.css`,
`frontend/src/App.css.test.js`,
`frontend/src/pages/AdminStaticPages.test.js`  
**Estimated scope:** Small

**Result:** Implemented. The exact approved Admin routes resolve to explicit
records, including both UUID student-detail aliases. Unlisted Admin paths and
trailing-slash variants remain outside the React route map. Dashboard and
activities render static unavailable and empty states without fabricated data
or API requests. The Admin shell sets the correct role body class and shares
the page-loading treatment. Existing heading, empty-state, and token styles
keep these views within the shared ICARE hierarchy; omitting metrics, icons,
and actions avoids implying unapproved data or workflows.

All 68 frontend tests, lint, and the production build pass. Browser checks
visited both pages and confirmed their titles, active navigation, state
messages, and no activity API request. At 320, 768, 1024, and 1440 CSS pixels,
neither page had horizontal overflow. The mobile navigation opened, closed
with Escape, and returned focus to its trigger. No console errors remained
after the fixture preview server was available. No backend files changed.

#### ADM-06: Add the Admin self-profile view

Load and render only username, role, and the existing Active status label.
Preserve loading and unavailable states; do not add edit controls.

**Verification:** Tests reject unexpected response keys and verify loading,
available, and unavailable presentation.

**Files likely touched:** `frontend/src/features/adminProfile.js`,
`frontend/src/features/adminProfile.test.js`,
`frontend/src/pages/AdminProfile.jsx`,
`frontend/src/pages/AdminProfile.test.js`, `frontend/src/App.jsx`  
**Estimated scope:** Small

#### ADM-07: Add the Admin student directory and detail

Load the scoped list and detail through the shared API client. Preserve search,
clear-search, row ordering, existing detail links, and loading, empty,
no-match, not-found, and unavailable states. Keep all writes out of the page.

**Verification:** Tests cover URL search state, exact response fields, list and
detail states, aliases, back navigation, and no write requests.

**Files likely touched:** `frontend/src/features/adminStudents.js`,
`frontend/src/features/adminStudents.test.js`,
`frontend/src/pages/AdminStudents.jsx`,
`frontend/src/pages/AdminStudents.test.js`, `frontend/src/App.jsx`  
**Estimated scope:** Medium

#### ADM-08: Integrate the loopback preview and complete verification

Provide isolated fixture responses only in the loopback preview. Verify fixture
values never reach production output; exercise every Admin control and link,
then run the required test, lint, build, and responsive browser checks.

**Verification:** Full Python and frontend suites, lint, production build,
route/API matrix, click-through, console/network inspection, keyboard use, and
320/768/1024/1440 CSS pixel layouts.

**Files likely touched:** `tests/ui_preview.py`, `tests/test_ui_preview.py`,
`tasks/plan.md`, `tasks/todo.md`  
**Estimated scope:** Medium

**Status:** Plan approved. ADM-01 through ADM-05 are complete; ADM-06 through
ADM-08 remain pending.

### `admin-teacher-records`: Admin teacher lists and details

**Spec:** [`SPEC-admin-teacher-records.md`](../docs/SPEC-admin-teacher-records.md)

**Status:** Scope and implementation plan approved on 2026-11-28.

**Description:** Migrate the Admin active and archived teacher lists and
read-only teacher detail page to React. Serve only the three exact existing GET
routes through the protected Flask host. Use allowlisted fixed fixtures only in
the loopback preview; all teacher data remains unavailable outside that
preview. Do not add APIs, database reads, writes, or form pages.

**Design rationale:** Keep the shared iCare Admin shell and design tokens.
Design the compact staff-record tables around the fields the existing Admin
views already show. The awesome-design-md Airtable reference informs table
hierarchy and dividers only; do not copy its branding, colors, typography, or
overall layout.

**Design Read:** An information-dense daycare staff-record workflow in iCare's
Light Soft SaaS style, at ENERGY 2 / RHYTHM 2 / MOTION 1.

**Architecture decisions:**

- Keep all three document requests behind Flask authorization in development
  and production. The Vite proxy is part of this boundary, not a legacy-page
  selector; the loopback fixture override is what currently renders the Jinja
  page and will be replaced with the React host.
- Return status `200` for only the three approved React document routes.
  Outside preview, React shows an unavailable state and makes no teacher-data
  request.
- Leave the Admin role authorization matrix, database access, API surface,
  write endpoints, navigation destinations, and Jinja templates unchanged.
- Do not show Add, Edit, Archive, Restore, or Delete controls. The active list
  may navigate to the approved read-only detail route.

**Acceptance criteria:**

- [ ] Only `/admin_teachers`, `/admin/archived_teachers`, and
  `/view_teacher/<int:id>` serve the React host; each remains Admin-only and
  exact, with no wildcard or Vite authorization bypass.
- [ ] In loopback preview, the active list, archived list, search, detail,
  empty, no-match, and not-found states use fixed fixtures passed through the
  preview-data block. The payload contains only the spec's allowlisted fields,
  never `plain_password`.
- [ ] Outside preview, all three React pages show an honest unavailable state,
  make no teacher API/data request, and contain no fixture values.
- [ ] Lists and details contain only the fields permitted by the spec. No
  teacher mutation control or request is added; existing write responses,
  routes, Jinja templates, and unrelated Admin pages remain unchanged.
- [x] Search trims and case-folds the displayed teacher name, updates the
  `search` URL state, and follows browser Back/Forward. The active table has
  bounded keyboard-accessible horizontal scrolling where needed.
- [ ] The shared Admin shell, visible focus, semantic table structure, keyboard
  operation, and 320, 768, 1024, and 1440 CSS-pixel responsive checks pass.

#### ADM-T01: Register the exact React routes and unavailable states

Add exact React route records for the active list, archived list, and integer
teacher-detail path. Add the Admin Teachers page component and an honest
unavailable state. Keep unknown paths outside the React route map and make no
requests from this page.

**Verification:** Frontend route and page tests cover the exact paths, titles,
Admin shell configuration, unknown/trailing-slash paths, and unavailable
message without Fetch/XHR.

**Files likely touched:** `frontend/src/routes.js`,
`frontend/src/routes.test.js`, `frontend/src/App.jsx`,
`frontend/src/pages/AdminTeachers.jsx`,
`frontend/src/pages/AdminTeachers.test.js`  
**Estimated scope:** Medium

**Result (2026-11-28):** The exact active, archived, and integer-detail React
routes resolve to the Admin Teachers page; unknown and trailing-slash paths
remain outside the route map. The page renders accessible unavailable states
without a data request or mutation controls. All 97 frontend tests, changed-file
ESLint, and the production build pass. Full lint still reports 15 errors in
untouched shared UI and hook files. The production build reports the existing
Flask stylesheet paths as runtime-resolved. A Vite-only browser smoke test
confirmed the archived and detail views at 320, 768, 1024, and 1440 CSS pixels
with no horizontal overflow; the page made no API/XHR requests and the browser
had no console errors or warnings. Flask-host authorization and proxy
integration remain in ADM-T02 and ADM-T03.

#### ADM-T02: Serve the exact teacher routes through Flask

Change only the three approved GET handlers to render the React host with the
Admin body classes and `200` status. Keep the existing authorization gate and
do not add a data preflight or API.

**Verification:** Flask tests cover Admin success, anonymous and wrong-role
denial, exact titles/body classes/statuses, non-matching paths, and unchanged
APIs and write responses. Confirm the routes do not call a teacher data client.

**Files likely touched:** `app.py`, `tests/test_authorization.py`,
`tests/test_role_reads.py`  
**Estimated scope:** Medium

**Result (2026-11-28):** The three exact GET handlers serve the React host with
the approved titles, Admin body classes, and `200` status after authorization.
All 18 authorization tests, 38 role-read tests, and 4 auth UI tests pass. The
route matrix covers anonymous and wrong-role denial; exact and malformed paths;
GET-only behavior; development CSP; production body classes; and unchanged
student API and teacher-write responses. A scoped-client assertion confirms
none of the three page handlers reads teacher data. React CSP is marked by the
host response itself so the existing Jinja fixture-preview overrides retain
their current CSP until their later migration tasks. A direct Flask-host browser
smoke test rendered all three unavailable views at 320, 768, 1024, and 1440 CSS
pixels without horizontal overflow, Fetch/XHR requests, or console errors and
warnings.

### Checkpoint: Protected teacher route hosts

- [x] The active and archived list routes show their React unavailable states
  outside preview after Flask authorization.
- [x] The Vite development requests still pass through Flask; denied identities
  cannot reach a React-hosted Admin teacher page.
- [x] No fixture preview, API, database-read, or write behavior has been
  introduced yet.

#### ADM-T03: Preserve the Flask gate in the Vite development proxy

Keep `/admin_teachers` proxied to Flask and add Flask proxy entries for the
archived-list and teacher-detail paths. Update proxy tests to distinguish
migrated protected routes from other legacy Admin navigation pages.

**Verification:** Vite configuration tests prove every migrated teacher
document route reaches the configured Flask origin, while existing login,
logout, API, and unrelated proxy behavior remains intact.

**Files likely touched:** `frontend/vite.config.js`,
`frontend/src/viteConfig.test.js`  
**Estimated scope:** Small

**Result (2026-11-28):** Vite proxies `/admin_teachers`,
`/admin/archived_teachers`, and `/view_teacher/` to the configured Flask origin.
The proxy test passes with `ICARE_FLASK_ORIGIN` set to a non-default loopback
origin; all 98 frontend tests, changed-file ESLint, and the production build
pass. The build retains five existing Flask stylesheet paths for runtime
resolution. A live browser run through Vite rendered all three React hosts with
status `200`. An anonymous request ended at the Flask-hosted Login page; a
Student session received `403` from Flask without a React root. The authorized
pages had no console errors or warnings and made no Fetch/XHR requests.

#### ADM-T04: Switch the loopback list preview to safe React fixtures

Replace only the active and archived Admin teacher fixture-preview overrides
that currently render Jinja with React-host responses. Pass fixed records
through `preview_data`, selecting only the allowlisted list fields. Render the
active and archived tables from those records; keep the detail preview on its
existing handler until its React detail view is ready.

**Verification:** Preview tests cover the active and archived paths, titles,
data isolation, exact fixture keys, and the absence of fixture IDs, names, and
credential values from non-preview host output.

**Files likely touched:** `tests/ui_preview.py`, `tests/test_ui_preview.py`,
`frontend/src/App.jsx`, `frontend/src/pages/AdminTeachers.jsx`,
`frontend/src/pages/AdminTeachers.test.js`  
**Estimated scope:** Medium

**Result (2026-11-28):** The loopback Admin preview now serves React for the
active and archived teacher lists. Each response contains only its own
allowlisted fixture projection: active gets ID, first name, surname, position,
and status; archived gets ID, first name, surname, and position. React reads
only the matching `admin-teachers` payload, labels it as local preview data,
and renders the corresponding semantic table or explicit empty state. Existing
Jinja templates and teacher detail preview remain unchanged. Tests confirm
non-preview hosts contain no preview block or fixture names/credentials.

The new table uses the existing iCare neutral surfaces, readable heading
contrast, and thin token-colored row dividers to keep each record easy to scan;
the Airtable reference informed hierarchy/dividers only, not its brand.
Authenticated browser checks through Vite covered both lists at 320, 768, 1024,
and 1440 CSS pixels. The page stayed within each viewport, while the narrow
table remained keyboard-scrollable. The active/archived links both navigated to
the matching React route. No Fetch/XHR requests or page console errors/warnings
were observed. The focused preview tests (10), authorization tests (18), all
frontend tests (101), changed-JavaScript ESLint, and production build pass. The
build retains the same five Flask stylesheet paths for runtime resolution.

### Checkpoint: React fixture lists

- [x] Active and archived lists render only from their route-specific local
  preview data block.
- [x] The active view contains ID, first/last name, position, and status; the
  archived view contains ID, name, and position.
- [x] Existing forms, write routes, and Jinja templates are untouched.

#### ADM-T05: Add local name search and responsive list states

Implement trimmed, case-insensitive name search for the active fixture list,
including `search` URL state, history navigation, and clear behavior. Add
explicit empty and no-match messages and table styles that use the existing
Admin tokens. Keep the archived list read-only and do not add unsupported
actions.

**Verification:** Feature and page tests cover filtering, whitespace,
case-folding, URL updates, Back/Forward, clear, empty/no-match states, and
absence of network requests. Check visible keyboard focus and bounded table
scrolling.

**Files likely touched:** `frontend/src/features/adminTeachers.js`,
`frontend/src/features/adminTeachers.test.js`,
`frontend/src/pages/AdminTeachers.jsx`,
`frontend/src/pages/AdminTeachers.test.js`,
`frontend/src/pages/AdminTeachers.css`  
**Estimated scope:** Medium

**Result (2026-11-28):** Active-list search filters only the displayed first and
last name fields from the local fixture, trimming and case-folding the query.
Submitting writes the trimmed `search` parameter through the History API while
preserving other URL state; Clear removes the filter, and `popstate` restores
both the input and the visible rows. The archived list has no search controls.
Empty-list and no-match messages remain distinct, with the single Clear action
kept beside the search field.

The search controls use the existing iCare spacing, button, input, and focus
tokens. A keyboard focus check caught Bootstrap's default focus shadow overriding
the shared outline, so the new controls explicitly use the documented
`--color-focus` outline. Browser checks confirmed trimmed search by Enter,
name-only matching, no-match, Clear, and Back/Forward. At 320, 768, 1024, and
1440 CSS pixels, the active page stayed within the viewport; the 320px form
stacked and all visible search controls measured at least 44px tall. The
archived route remained search-free and its table stayed inside its scroll
region. No Fetch/XHR requests or page console errors/warnings were observed.
All 106 frontend tests pass, along with changed-file ESLint and the production
build. The build retains the same five runtime-resolved Flask stylesheet paths.

### Checkpoint: Active teacher search

- [x] Name search trims and case-folds the displayed name only; non-name
  fields are not searched.
- [x] Search submission, Clear, and browser Back/Forward keep the field and
  filtered rows in sync with `search` URL state.
- [x] Empty and no-match states are distinct, the archived list has no search
  controls, and no teacher data request is sent.
- [x] Focus, touch target, and responsive checks pass at the specified widths.

#### ADM-T06: Add the read-only teacher detail view

Render the exact `/view_teacher/<int:id>` route from the shared Admin Teachers
page. Resolve the ID from the local active/archived preview fixtures, show only
the detail fields in the spec, and provide a working return link. Add a detail
link from the active list. Unknown fixture IDs show an explicit not-found
state. Replace the local detail Jinja preview override with the React host.

**Verification:** Route and page tests cover integer IDs, invalid paths,
known/missing fixture records, the detail field allowlist, absence of password
material and mutation controls, and a working return destination.

**Files likely touched:** `tests/ui_preview.py`, `tests/test_ui_preview.py`,
`frontend/src/pages/AdminTeachers.jsx`,
`frontend/src/pages/AdminTeachers.test.js`,
`frontend/src/pages/AdminTeachers.css`  
**Estimated scope:** Medium

**Design rationale:** Keep the existing Admin shell and tokens. Group approved
profile fields by personal, contact, and address details, using labeled rows and
dividers to support scanning; collapse the groups to one column on narrow
screens.

**Result (2026-11-28):** Active teacher rows link to the read-only React detail
route. Detail previews resolve only the selected active or archived fixture and
pass the approved detail allowlist; unmatched IDs receive a null record and an
explicit not-found state. The page shows no credential material or mutation
controls, and its return link navigates to the active list. The Jinja detail
template, production route behavior, and write behavior remain unchanged.

All 8 Admin Teachers page tests and 11 fixture-preview tests pass, along with
all frontend tests, 18 authorization tests, and 38 role-read tests. Changed-file
ESLint and the Vite production build pass; the build retains five existing Flask
stylesheet paths for runtime resolution. Authenticated browser checks through
Vite verified active and archived fixtures, the unmatched-ID state, and
keyboard navigation from the list to the profile and back using Tab and Enter.
The profile has no horizontal overflow at 320, 768, 1024, or 1440 CSS pixels;
the return target is at least 44px high. No Fetch/XHR requests or console
errors/warnings were observed.

### Checkpoint: Admin teacher records complete

- [x] All three exact routes, data states, navigation, and no-write boundaries
  pass focused tests.
- [x] Loopback browser checks cover search, Back/Forward, detail/return,
  unavailable and missing-record states, keyboard use, console/network output,
  and 320/768/1024/1440 CSS-pixel layouts.

#### ADM-T07: Run integrated migration verification

Run the focused route/authorization and fixture tests, all frontend tests,
frontend lint, production build, and the full Python suite. Browser-check each
route and control through the authenticated loopback preview; record any known
unrelated baseline failures separately without suppressing or weakening checks.

**Verification:** Confirm the complete acceptance criteria above, no fixture
values in production HTML or build output, no teacher API/data request, and
unchanged unavailable write responses. Record exact browser click-through and
test results in this plan/spec.

**Files likely touched:** `docs/SPEC-admin-teacher-records.md`,
`tasks/plan.md`, `tasks/todo.md`  
**Estimated scope:** Small

**Result (2026-11-28):** Integrated verification is recorded. All 108 frontend
tests pass, and ESLint passes for the Admin teacher feature and page files. The
full Python suite ran 208 tests: 207 passed, with one previously recorded,
out-of-scope failure in
`test_login_stylesheet_has_responsive_layout_and_accessible_focus`. Its expected
blend-mode sequence does not match the existing Login stylesheet; the isolated
test reproduces the same failure. Full frontend lint reports 15 errors in
existing shared UI and hook files outside this slice. Neither baseline issue was
modified or suppressed. The production build succeeds and retains five existing
Flask stylesheet paths for runtime resolution.

The production asset directory contains no matches for the teacher fixture names,
usernames, emails, or credential markers. An authenticated production-host check
for `/view_teacher/7` returned the React document without a preview-data block or
fixture values. Authorization tests in the full suite continue to cover denied
roles, exact routes, and unchanged write responses.

Authenticated loopback browser checks covered the Admin teacher list, archived
list, active and archived details, and unknown ID `999`. Search, no-match, Clear,
browser Back/Forward, list/detail links, and the keyboard return link worked.
The active list and detail view had no page overflow at 320, 768, 1024, and 1440
CSS pixels; prior archived-list checks cover those widths as well. The browser
reported no Fetch/XHR requests or console errors/warnings.

### Approved follow-up: Admin unavailable views

**Spec:** [`SPEC-admin-unavailable-pages.md`](../docs/SPEC-admin-unavailable-pages.md)

**Status:** React-only route-host and unavailable-view migration approved on
2026-11-28. Existing reads, data models, and writes remain outside scope.

**Implementation:** Add exact React route records and unavailable presentations
for Student Accounts, Enrollment list/detail, and Reports. Flask continues to
enforce Admin authorization and return HTTP `503`; each page retains its
existing message and return-to-students link. Proxy every document path through
Flask in development.

**Verification:** Focused Flask authorization/host tests, exact frontend route
and message tests, Vite proxy tests, production build, and authenticated
loopback-browser checks at 320, 768, 1024, and 1440 CSS pixels.

## Scope update: Teacher, Section, and Batch feature

The AUTH read-access milestone below remains read-only. The user has separately
approved the scoped Teacher, Section, and Batch workflows described later in
this plan, including attendance writes. This exception does not authorize
unrelated account, application-enrollment, report, activity, or game-score
writes, and it does not authorize production changes, database resets, or
destructive migrations. The supplied feature text ends mid-sentence and the
user has confirmed it is complete for this iteration. Do not infer activity
permissions from the unfinished wording; activity mutations remain out of
scope.

Implementation progress is tracked in [`tasks/todo.md`](todo.md); this document
remains the scope and acceptance-criteria reference.

## Confirmed Product Scope and Delivery Flow

- Serve one public standalone daycare in the user's barangay. The Municipality
  uses the Admin role for routine daycare operations; Teachers and Students use
  their existing role areas. Super Admin is reserved for the technical owner,
  not routine municipal operations.
- Do not build multi-daycare onboarding, tenant switching, or cross-daycare
  management.
- Complete the approved frontend migration before resuming the remaining AUTH
  implementation. Keep fixture previews local-only and preserve routes,
  authentication, authorization, existing Jinja contracts for unmigrated
  pages, and current workflows. The first Super Admin slice adds only the
  approved Admin Accounts read API; it does not change authentication, database
  behavior, or business rules.
- The local schema and role-read scope were reviewed on 2026-11-27. Retain
  `daycares` and `profiles.daycare_id` as an internal scope relationship, but
  provision only one daycare; do not add daycare onboarding or tenant
  selection. Apply and verify schema changes against local Supabase only. Do
  not reset or destructively alter local data, and do not change hosted
  Supabase.
- AUTH-06 denies Super Admin access to Admin, Teacher, and Student routes.
  The only approved Super Admin data read is the field-limited Admin Accounts
  RPC; do not restore other cross-role reads, especially for child or family
  data.
- The separately approved Teacher, Section, and Batch workflows remain tracked
  under TB-03 through TB-07 after the frontend work. Their local schema and RLS
  scope have been reviewed; the UI and API workflows remain future work.
- Migrate all 214 existing page experiences incrementally: 3 root-level pages,
  20 Admin, 9 Teacher, 12 Super Admin, and 170 game pages. Pages not yet
  migrated retain their Flask/Jinja implementation.
- Migrate role portals before the games.
- Preserve the iCare logo and blue identity while improving consistency and usability.
- Make responsive behavior and WCAG 2.1 AA acceptance criteria.
- Use sample data only in tests/previews. Do not create production demo data or fake successful writes.
- Use Supabase for authentication and approved role-page reads. The hosted
  project remains untouched; the local project already has schema migrations
  applied, but no hosted tables or accounts were created.
- Supabase is the canonical target for future records. Legacy data import is a
  separate, unapproved task.
- Preserve the login route, POST method, and `username`/`password` form fields. Use Supabase Auth for password verification and a server-side profile lookup for username and role.
- Use controlled manual provisioning for role accounts during the first read-only milestone; disable public self-sign-up while preserving sign-in for provisioned accounts.
- Restrict the AUTH read milestone to authenticated read views. Keep unrelated
  create/update/archive/delete workflows and game-score writes deferred.
- Keep credentials out of source control; enforce both route-level authorization and Supabase Row Level Security (RLS).
- The feature-specific management and attendance writes below are a separate, narrowly scoped follow-up to the read-only AUTH milestone. Other writes remain deferred.
- The product serves one daycare. Keep the current daycare record and profile
  relationship as an internal scope key, and provision one daycare only. The
  schema can structurally represent more than one daycare, but no onboarding,
  tenant selection, or cross-daycare product workflow is in scope.

## Repository Findings

- `app.py` serves the existing Flask/Jinja pages and remains the authentication
  and authorization boundary. `frontend/` contains the approved React/Vite
  application, package manifest, and build pipeline.
- 193 templates contain embedded `<style>` blocks. The Admin, Teacher, and Super Admin shells are separate; most games are standalone templates.
- Static assets include the iCare logo and game/category artwork; shared and
  page-specific legacy styles live under `static/css`. The approved React/Vite
  build pipeline lives under `frontend/`.
- Test-only UI fixtures, AUTH tests, and route-authorization tests exist under
  `tests/`; Supabase-backed role-read query tests remain pending while most read
  handlers return `503`. The approved Super Admin Admin Accounts read is the
  sole exception.
- The root `templates/profile.html` is a short standalone placeholder and is not referenced by a Flask route. The student profile currently lives in the dashboard modal; do not add a route without approval.
- AUTH-05 login and AUTH-06 route authorization are implemented and locally
  verified. Most database-backed role reads still return `503` until the
  remaining AUTH read tasks are completed.
- Local Supabase already has profile, daycare, school-structure,
  student/placement, teacher-assignment/schedule, and attendance migrations.
  The local schema is reviewed against the one-daycare scope and RLS-tested.
  The hosted project remains untouched; do not reset local data as part of UI
  work.
- Existing Alembic migrations use MySQL dialects; review them only as schema-discovery references and do not apply them to Supabase as-is.
- Earlier tracked code contains Supabase configuration and an unsafe default-account/password fallback. Treat that code as a schema/route discovery source only; do not restore it verbatim. Identify and rotate any exposed privileged key before reconnecting.
- Preserve existing worktree changes, including the database-removal work.
  Supabase feature changes remain additive and local-first; unrelated
  application/UI work is out of scope.

## Design Reference and Contract

References consulted:

- `C:/Users/Emman/Downloads/awesome-design-md/design-md/notion/DESIGN.md` — useful for clear type hierarchy, restrained neutral surfaces, hairline dividers, consistent spacing, and purposeful card tints.
- `C:/Users/Emman/Downloads/awesome-design-md/design-md/airtable/DESIGN.md`: useful for readable data hierarchy, restrained table dividers, consistent form controls, and responsive data layouts. Use these structural ideas only; ICARE `DESIGN.md` remains the visual source of truth.
- `C:/Users/Emman/Downloads/awesome-design-md/design-md/playstation/DESIGN.md` — useful for image-led game tiles and responsive game-art rails.

Use these as structural references only. Do not copy Notion, Airtable, or PlayStation branding. Preserve ICARE's logo, brand colors, and component patterns as documented in the project-root `DESIGN.md`.

Design contract:

- Create shared CSS tokens for brand/semantic colors, typography, spacing, borders, radii, and focus states; use neutral surfaces and subtle dividers to make data-heavy screens easier to scan.
- Give student-facing and game pages a more playful, image-led hierarchy while keeping Admin/Teacher/Super Admin screens calm and information-dense.
- Use a consistent heading scale, visible labels, explicit empty/error/loading states, visible keyboard focus, and semantic controls.
- Design and verify at 320, 768, 1024, and 1440 CSS pixels. Game art should retain useful aspect ratios and reflow rather than overflow.

## Architecture Decisions

1. Keep the existing shared stylesheet and Jinja base/partial pattern for
   unmigrated pages; add a React/Vite host for approved migrated modules.
2. Migrate presentation in small page-family slices. Preserve URL rules,
   authentication, role checks, redirects, and form contracts. Migrated pages
   use only their approved JSON API contracts; Jinja context keys remain in
   place for unmigrated pages.
3. Keep game-specific JavaScript and rules intact during visual migration. Consolidate presentation first; do not rewrite game mechanics as part of the redesign.
4. Use Python's standard `unittest` for Flask/API and existing Jinja fixture
   checks, plus Node's built-in test runner for the React API client. Fixtures
   remain confined to tests and the loopback preview process.
5. Keep test fixtures isolated from production. Role read routes return real rows or clear empty/error states. Only the feature-specific writes listed below may be enabled, and they must never claim success unless the operation commits.

## Acceptance Criteria

- All 214 existing page experiences use the shared iCare design system,
  including the 10 game categories.
- Existing Flask routes and form contracts remain intact. Unmigrated pages keep
  their template data contracts.
- Flask continues to gate protected React HTML and API responses. The React
  host cannot intercept API, authentication, write, or unapproved page routes.
- Production bundles and responses contain no fixture data; the Admin Accounts
  API returns only its five approved fields.
- Each page renders with representative test fixtures; fixture data cannot be served as production data.
- The Supabase project has versioned schema/RLS for the scoped role read views; no passwords are stored in application tables.
- SuperAdmin, Admin, Teacher, and Student access is checked on every protected
  route; anonymous and unapproved cross-role reads are denied.
- Scoped role read pages return real data or useful empty states. Deferred writes remain unavailable without fake success.
- Supabase credentials are environment-only, and no privileged key is exposed to templates or client code.
- Layouts work at 320, 768, 1024, and 1440 widths without horizontal overflow.
- WCAG 2.1 AA checks cover keyboard operation, focus visibility, labels, semantic structure, and text/control contrast.
- Shared navigation, forms, tables, cards, messages, and game tiles have consistent states and behavior.

## Task Definitions

Each user-facing task is independently verifiable and should touch no more
than five files. Larger infrastructure modules are split into thin verified
increments. Every page-migration task preserves its existing route and
authorization contract and passes the applicable fixture or API check.

### Phase 1: Foundation

#### F01 — Record the iCare UI design contract

**Description:** Turn the confirmed brand, hierarchy, component, responsive, and accessibility decisions into a short implementation reference.

**Acceptance criteria:**
- [x] The contract defines iCare color roles, typography/spacing scales, common components, and game-page treatment.
- [x] It defines the visual scope and excludes rebranding. React/Vite was
  excluded in the original contract and is now separately approved as described
  above.
- [x] It records ages 3–5 as the target student range and does not assume a specific reading level.

**Verification:** Review the contract against this plan and the existing logo/blue identity.

**Dependencies:** None  
**Files likely touched:** `docs/ui-design-contract.md`  
**Estimated scope:** Small

#### F02 — Add shared Jinja shell and design tokens

**Description:** Establish the reusable page frame, common partials, and shared CSS foundation.

**Acceptance criteria:**
- [x] New pages can use a shared base and common navigation/message partials.
- [x] Tokens preserve iCare identity and cover focus, disabled, error, and success states.

**Verification:** Render a minimal fixture page; inspect keyboard focus and responsive shell behavior.

**Dependencies:** F01  
**Files likely touched:** `templates/base.html`, `templates/partials/_primary-nav.html`, `templates/partials/_flash-messages.html`, `static/css/app.css`  
**Estimated scope:** Medium

#### F03 — Add test-only Jinja fixtures and render checks

**Description:** Add a standard-library test harness that renders templates without calling database routes.

**Acceptance criteria:**
- [x] Representative role and game templates render from test-only fixture contexts.
- [x] Tests do not expose fixtures through production routes or fake successful writes.

**Verification:** Run the focused `unittest` command and confirm a missing required fixture causes a test failure.

**Dependencies:** F02  
**Files likely touched:** `tests/ui_fixtures.py`, `tests/test_templates.py`  
**Estimated scope:** Small

### Phase 2: Public and Student Pages

#### F04 — Rebuild login

**Description:** Rebuild `Login.html` to closely match the user-provided screenshot: balanced desktop columns, centered iCARE branding and color stripe, a wider white login card, soft corner shapes, and a stacked mobile layout. Use the latest explicitly requested violet Login button.

**Implementation notes:**
- Use solid violet `#9653B0` for the Login action, matching the iCARE accent palette.
- Keep the approved rose shapes unchanged; strengthen the lavender, mint, blue, and yellow side fills and opacity, plus the login-card lavender fills and login-field borders for clearer separation.
- Do not add a multicolor card border.
- `static/icare_logo2.png` is the uploaded Login wordmark. `static/logo.png` has
  been removed; do not restore it. Update stale references in the relevant UI
  slices.
- Use a dedicated `static/css/login.css` so the existing compatibility overrides for other pages do not leak into the new login design.

**Acceptance criteria:**
- [x] Match the reference's desktop two-column hierarchy and pastel decoration; stack the brand and form cleanly on mobile with no horizontal overflow.
- [x] Use clearly visible reference-matched pink, lavender, mint, blue, and yellow corner fills.
- [x] Use the uploaded `static/icare_logo2.png` as the Login wordmark.
- [x] Do not restore or reference the removed `static/logo.png`; update stale
  references in the relevant UI slices.
- [x] Username/password labels remain visible; password visibility is a keyboard-operable button with an accessible name and state.
- [x] Render flashed messages as accessible status/error messages when present.
- [x] Preserve the existing login route, POST method, and `username`/`password` field names.

**Verification:** Run the focused Jinja tests; compare a 1680×945 browser
screenshot to the reference; check the password toggle and focus order; verify
320/768/1024/1440 layouts and contrast; confirm form POST still targets the
existing login route and retains its `username`/`password` contract.

**Dependencies:** F02, F03  
**Files likely touched:** `templates/Login.html`, `static/css/login.css`, `tests/test_templates.py`, `tasks/plan.md`, `tasks/todo.md`  
**Estimated scope:** Medium

#### F05 — Rebuild the student hub and profile

**Description:** Migrate the learning-category hub and embedded student profile interaction to the shared system.

**Implementation note:** The root `templates/profile.html` is not rendered by any registered route and contains only placeholder links. Keep it untouched until its intended use is confirmed; do not add a route in this task.

**Acceptance criteria:**
- [ ] Learning categories and profile actions remain discoverable on mobile and desktop.
- [ ] Game artwork and local progress remain usable without database-backed score saving.

**Verification:** Render both templates with fixtures; check links, focus, and 320/768/1024/1440 layouts.

**Dependencies:** F02, F03  
**Files likely touched:** `templates/Dashboard.html`, `templates/profile.html`  
**Estimated scope:** Small

**Sequence note:** The approved React migration starts with the F17/F18
implementation slices below, then follows the module order recorded in the
capability map. Continue the remaining F05–F24 work as each module is approved;
the remaining AUTH sequence follows the frontend migration and is not a gate
before it.

### AUTH Sequence (resumes after the frontend rebuild)

The remaining AUTH implementation follows the frontend rebuild. The local
single-daycare scope and Super Admin permissions were reviewed on 2026-11-27.
AUTH read work restores approved reads only; unrelated write workflows and
game-score persistence remain deferred. Use local Supabase for verification,
never production.

#### AUTH-01 — Define the role-read data contract

**Description:** Inventory the existing SuperAdmin, Admin, Teacher, and Student read pages and document the minimum data and relationships each page needs.

**Acceptance criteria:**
- [x] Map each scoped GET route and template to the minimum required fields, tables, relationships, and role permissions; flag personal data and exclude unnecessary fields/logging.
- [x] Record existing role names and route/form contracts; distinguish read views from deferred write actions.
- [x] Review legacy MySQL migrations only for schema discovery; mark uncertain details for confirmation instead of copying or applying them blindly.

**Verification:** [x] Compared current routes, Jinja bindings, and both legacy Alembic revisions; no live Supabase changes were made.

**Dependencies:** None  
**Files likely touched:** `docs/supabase-role-read-contract.md`, `tasks/plan.md`, `tasks/todo.md`  
**Estimated scope:** Small

#### AUTH-02 — Create the Auth profile schema and RLS

**Description:** Add the profile table that links Supabase Auth identities to unique usernames and the four application roles.

**Acceptance criteria:**
- [x] Profile identity references `auth.users`; username is unique; role values are constrained to `SuperAdmin`, `Admin`, `Teacher`, and `Student`.
- [x] No password is stored in the profile table, and users cannot assign or change their own role.
- [x] Account state is explicitly one of `active`, `inactive`, or `archived`, separate from role; do not model legacy `InactiveAdmin` as a fifth role.
- [x] RLS denies anonymous profile access and permits only the explicitly required identity/role reads.

**Verification:** [x] Applied the migration to local Supabase. The current
profile/daycare RLS suite passes all 50 assertions, including anonymous access,
owner reads, field grants, username and role/status constraints, and role-change
attempts. The full Python suite passes all 147 tests. No hosted project was
targeted.

**Dependencies:** AUTH-01  
**Files likely touched:** `supabase/migrations/<version>_profiles.sql`, `supabase/tests/profiles_rls_test.sql`, `tests/test_supabase_schema.py`  
**Estimated scope:** Small

#### AUTH-03 — Add the minimum domain schema for role reads

**Description:** Create versioned migrations for the domain tables and relationships needed by the scoped read pages, based on AUTH-01.

**Acceptance criteria:**
- [x] Tables, keys, constraints, and indexes cover the approved, resolved domain fields and relationships. Unresolved legacy, enrollment, and family fields remain deferred rather than being added speculatively.
- [x] AUTH-03 read policies enforce the approved role scope. The separately approved TB-02 writes remain a distinct feature scope and are not treated as AUTH-03 permissions.
- [ ] A new empty project renders explicit empty states; no production demo records are seeded.

**Verification:** All migrations through `20261127020000` are applied to local Supabase. The local pgTAP suite passes all 226 assertions, including assigned, ended, unassigned, inactive, and cross-daycare access; static schema tests pass. No hosted project was targeted. Empty-state acceptance remains open for views outside the approved role-read slices; those unsupported handlers remain unavailable, while AUTH-08 through AUTH-11 cover their approved pages.

**Scope note:** The product has one provisioned daycare. `daycares` and
`profiles.daycare_id` remain an internal scope relationship; RLS still enforces
daycare isolation as defense in depth. TB-02's approved Admin management and
Teacher attendance writes are tracked separately below.

**Dependencies:** AUTH-01, AUTH-02  
**Files likely touched:** `supabase/migrations/<version>_role_read_schema.sql`, `tests/test_supabase_schema.py`  
**Estimated scope:** Medium

#### AUTH-04 — Configure Supabase and app security settings safely

**Description:** Add server-side configuration for the new project and remove reliance on hard-coded Flask/Supabase credentials.

**Acceptance criteria:**
- [x] Read the Supabase URL, publishable/secret keys, and Flask session secret from environment configuration; keep `.env.example` values as placeholders.
- [x] Keep the elevated Supabase secret out of Flask config and rendered templates/static assets. Do not create an elevated client before AUTH-05 implements the username-to-Auth identity lookup.
- [x] Disable public Auth self-sign-up in the local project configuration for the first milestone.
- [x] Verify the current Supabase Python Auth API against official documentation. Auth client wiring is part of AUTH-05.
- [x] Fail closed on missing production config; validate remote Supabase HTTPS and production trusted hosts; set HttpOnly, SameSite, and production Secure cookie defaults; add response security headers.

**Verification:** Test missing/invalid configuration and inspect rendered login HTML plus templates/static assets to confirm no server key is exposed. The prior committed `.env.example` held only a placeholder key value; no rotation was indicated by that file.

**Implementation note:** AUTH-04 provides environment-backed configuration.
AUTH-05 implements sign-in and logout with server-side token storage, RLS-aware
identity validation, and login/logout CSRF. The local `.env` must still be
configured with local Supabase and Redis values before live development
verification; hosted credentials must not be used.

The current CSP allows inline scripts/styles for existing templates and
`cdn.jsdelivr.net` for Bootstrap assets. Replacing inline allowances with
nonces or external assets remains a later template-hardening task.

**Dependencies:** AUTH-01  
**Files likely touched:** `app.py`, `.env.example`, `requirements.txt`, `tests/test_auth.py`  
**Estimated scope:** Medium

#### AUTH-05 — Implement username-based Supabase Auth and Flask sessions

**Description:** Authenticate passwords through Supabase Auth while resolving the existing username field through the private profile mapping.

**Acceptance criteria:**
- [x] Preserve `/login`, POST, and the `username`/`password` form contract; store no application-managed plaintext password.
- [x] Establish/rotate and clear a secure Flask session on login/logout; keep Supabase bearer/refresh tokens in server-side storage, revoke/invalidate that state on logout, and re-check active identity, role, and the profile's daycare scope server-side. The elevated secret-key lookup is limited to username-to-Auth identity mapping.
- [x] Expose only an opaque HttpOnly, SameSite cookie (Secure in production), and require CSRF validation for login/logout.
- [x] Use the signed-in user's Supabase credentials for role data queries so RLS applies; never use the elevated secret key for role reads.
- [x] Validate login input, use generic failures, and rate-limit attempts without revealing whether a username exists; use shared rate-limit storage if deployment is multi-process.

**Verification:** Test valid/invalid login, logout, session renewal, CSRF rejection, missing/inactive profiles, username enumeration resistance, and rate-limit behavior without production credentials.

**Implementation note:** The route and provider layers are covered by offline tests with a fake Supabase provider. Live verification also passed against the local Supabase stack and a local Redis via `supabase/tests/verify_auth_login.py`: CSRF rejection, valid login to the role home, an opaque cookie with tokens held server-side, per-request identity revalidation, RLS-scoped profile reads, identical generic failures for a wrong password and an unknown username, inactive-profile rejection and session clearing, per-address and cross-process rate limits, and logout with refresh-token revocation. That script creates and removes its own local fixtures and refuses non-local Supabase URLs. Sign-in stays disabled when Supabase is not configured; no hosted project was contacted.

**Dependencies:** AUTH-02, AUTH-04  
**Files likely touched:** `app.py`, `auth.py`, `app_config.py`, `templates/Login.html`, role base templates, `tests/test_auth.py`, `tests/test_auth_service.py`, `supabase/tests/verify_auth_login.py`  
**Estimated scope:** Medium

#### AUTH-06 — Enforce the route authorization matrix

**Description:** Apply consistent authentication and role checks to all scoped read routes and fail closed on deferred write routes.

**Acceptance criteria:**
- [x] Anonymous requests cannot read protected role pages; wrong-role requests are denied; each role can reach only its allowed read routes.
- [x] Authorization uses the trusted profile role on the server, not a role value supplied by the browser.
- [x] Admin, Teacher, and Student data scope is limited to the sole provisioned daycare;
  Teacher student/attendance access additionally derives from batch
  assignments. SuperAdmin read access must be explicitly reapproved for the
  technical-owner role.
- [x] Deferred write endpoints remain unavailable and cannot mutate data until their follow-up tasks are approved and implemented.

**Verification:** The Flask route-matrix tests pass for anonymous access and all four roles, including API endpoints. Local pgTAP verifies daycare and linked-profile isolation, Teacher roster/section/attendance assignment scope, and the approved Super Admin Admin Accounts-only exception.

**Implementation note:** `auth.py` holds the route matrix (`READ_ROLES`, `DEFERRED_WRITE_ENDPOINTS`, `MIXED_WRITE_ENDPOINTS`, `PUBLIC_ENDPOINTS`, `PUBLIC_GAME_RULES`) and `authorize_request()`, enforced by a single `app.before_request` hook. Roles come from `current_user`, whose identity AUTH-05 revalidates on every request. The session-role decorators and inline Teacher calendar role check were removed. Unclassified endpoints fail closed with 503, and `tests/test_authorization.py` asserts every URL-map endpoint is classified exactly once. Static game pages stay public. Super Admin is denied Admin, Teacher, and Student routes; only the approved, field-limited Admin Accounts RPC returns data. Deferred writes return 503 to anonymous and every role, including legacy GET-based mutations.

RLS scopes Admin and Student reads to their daycare/profile, and Teacher roster
and attendance reads to assigned batches and overlapping assignment periods.
The `daycares` table exposes only `id` and `timezone_name` to active Admins and
Teachers; Students and Super Admins cannot read its rows. The database retains
the internal daycare relationship but only one daycare is provisioned. AUTH-08
through AUTH-11 restore approved role reads; unsupported views and deferred
writes continue returning 503.

**Dependencies:** AUTH-05  
**Files likely touched:** `app.py`, `auth.py`, `tests/test_authorization.py`  
**Estimated scope:** Medium

#### AUTH-07 — Provision the first SuperAdmin manually

**Description:** Document and perform the owner-controlled, one-time creation of the technical owner's SuperAdmin identity in the local development project. This role is not the municipality's routine Admin role.

**Acceptance criteria:**
- [x] The owner creates the identity through Supabase Auth and explicitly assigns its profile role through a controlled setup step.
- [x] No default password, seeded privileged account, permanent bypass, or secret is added to source control.
- [x] The role assignment cannot be performed by an ordinary user.

**Verification:** Using the development project, confirm the designated account can sign in and a non-SuperAdmin cannot access SuperAdmin routes. The owner performs the account creation; credentials are not shared in chat.

**Dependencies:** AUTH-02, AUTH-04, AUTH-05, AUTH-06  
**Files likely touched:** `docs/supabase-setup.md`  
**Estimated scope:** Small

**Scope gate:** Completed on 2026-11-27. The technical-owner SuperAdmin remains
limited to the field-limited Admin Accounts read. The earlier global-read
approval is not reaffirmed; do not expose other operational, child, or family
records without a separate approval.

#### AUTH-08 — Restore approved SuperAdmin read pages

**Description:** After the post-UI scope gate, restore Supabase-backed GET data
only for existing SuperAdmin pages that remain approved for the technical-owner
role. Do not assume that operational dashboards, staff lists, or child/family
details are part of its future access.

**Acceptance criteria:**
- [x] Only SuperAdmin pages approved at the scope gate render operational rows;
  other existing pages remain unavailable or are documented as out of scope.
- [x] Every route is protected by AUTH-06; write actions remain unavailable.
- [x] Queries return only fields needed by the page and never expose password or secret fields.

**Verification:** Exercise the SuperAdmin views with isolated test records and an empty database; verify wrong-role access is denied.

**Dependencies:** AUTH-03, AUTH-06, AUTH-07  
**Files likely touched:** `app.py`, `tests/test_role_reads.py`  
**Estimated scope:** Medium

#### AUTH-09 — Restore approved Admin read pages

**Description:** Restore authenticated Supabase reads only for Admin views
supported by the approved, existing schema. Keep unsupported legacy views
explicitly unavailable rather than inferring fields, data, or permissions.

**Acceptance criteria:**
- [ ] The canonical student directory and details render approved fields or
  useful empty/error states; the self-profile shows only available account
  fields. Unsupported Admin views, including dashboard counts, stay explicitly
  unavailable with a reason. Existing routes and supported template contracts
  remain intact.
- [ ] Only Admin identities can access Admin pages. SuperAdmin remains denied
  by AUTH-06, with no additional Admin-page access.
- [ ] Create/update/archive/delete actions remain unavailable in this task.

**Verification:** Test Admin and denied-role access, populated and empty
student-directory reads, detail isolation, and unavailable/error states using
the local development configuration. Do not provision an Admin identity
without owner approval.

**Dependencies:** AUTH-08  
**Files likely touched:** `app.py`, `tests/test_role_reads.py`  
**Estimated scope:** Medium

#### AUTH-10 — Restore Teacher read pages

**Description:** Restore authenticated reads for the Teacher dashboard, roster, attendance views, and progress. The current Teacher Reports templates are submission forms, not report-history views.

**Acceptance criteria:**
- [x] Dashboard, assigned roster/detail, and attendance GET views return only
  data permitted for the signed-in Teacher, with clear empty/error states.
  Learning progress and report history remain explicitly unavailable because
  the approved schema has no score or report-history data.
- [x] Attendance writes, report submission, and score writes remain
  unavailable; no unsupported Teacher report-history view is shown.
- [x] Existing paths and template context keys remain intact.

**Verification:** All 23 focused role-read tests and all 172 Python tests pass.
Coverage includes Teacher scope/isolation, empty/error/invalid states, read-only
attendance, and deferred writes. The local attendance RLS pgTAP suite passed all
44 checks. The loopback fixture preview was browser-checked at 320/768/1024/1440
CSS pixels for dashboard, roster search/detail, attendance calendar/date, and
unavailable progress/report views. No page overflow was observed; sidebar
keyboard open/close, calendar month/day navigation, and roster search/detail
navigation worked. Unsupported views return the intended 503 response, which
Chrome reports as a document network error; successful views had no JavaScript
console errors. Dashboard, calendar, and date views sent no Fetch/XHR requests.
Hosted Supabase was not changed.

**Dependencies:** AUTH-09  
**Files likely touched:** `app.py`, `tests/test_role_reads.py`  
**Estimated scope:** Medium

#### AUTH-11 — Restore Student read pages

**Description:** Restore authenticated Student dashboard/profile reads using the signed-in student's profile relationship.

**Acceptance criteria:**
- [x] Student views show only that student's permitted data or an explicit empty state.
- [x] A student cannot read another student's records by changing a URL or identifier.
- [x] Game-score writes and unrelated game persistence remain deferred.

**Verification:** All 181 Python tests pass. Student request tests verify the user-scoped query filters by the authenticated profile and daycare, selects only the approved name fields, treats a missing database result as an error, renders empty/error states, and leaves score writes unavailable. The local `student_placements_rls_test.sql` suite passes all 37 pgTAP assertions. The loopback fixture preview was checked at 320, 768, 1024, and 1440 CSS pixels, plus a 160px viewport representing 200% zoom at 320px; no horizontal overflow was observed. The skip link is 48px high, and keyboard checks covered skip navigation, the mobile drawer, and profile dialog. The sidebar toggle, backdrop, brand link, Dashboard link, Logout form, profile dialog, and all ten game links were clicked; Logout returned to Login, and each game destination returned 200. No console messages appeared during the final click-through. A prior `/colors` check observed Chrome's separate automatic `/favicon.ico` 404. The dashboard header artwork has explicit dimensions and high fetch priority. The dashboard is server-rendered, so the browser handles document loading while the read completes; no client-side loading state was added. Browser data came from the loopback fixture preview, not a provisioned Student account. No local data was reset and hosted Supabase was not contacted.

**Dependencies:** AUTH-10  
**Files likely touched:** `app.py`, `tests/test_role_reads.py`, `templates/Dashboard.html`  
**Estimated scope:** Medium

#### AUTH-12 — Verify and document the role-read milestone

**Description:** Run the complete auth/RLS/role-read matrix against a non-production Supabase project and document setup.

**Acceptance criteria:**
- [x] All four roles pass allowed reads; anonymous and cross-role/cross-student reads are denied.
- [x] Scoped GET pages return real records or explicit empty states; deferred writes do not claim success.
- [x] Setup documentation covers environment variables, migrations, manual first-SuperAdmin provisioning, and local verification without including secrets.
- [x] Authenticated browser checks confirm role-specific live records, response status, and clean consoles.

**Verification:** The local `unittest` suite passes all 182 tests, the local
pgTAP suite passes all 226 assertions, and both live verifiers pass against
loopback Supabase and Redis. `verify_auth_login.py` checks Teacher sign-in,
session/logout behavior, and profile RLS. `verify_role_read_matrix.py` checks
all four roles against disposable local profiles and roster rows, including
cross-role/cross-student denial, explicit unavailable states, deferred writes,
and cleanup.

Authenticated browser checks used four isolated local role sessions. The
SuperAdmin Admin Accounts page and API returned 200 with the approved fields;
an initial duplicate API request was aborted, then the retry returned 200 and
rendered the rows. Admin student list and detail, Teacher roster and detail,
and the attendance calendar and daily record returned 200. Teacher views
contained only the assigned student, with the daily record explicitly showing
"Not recorded." The Student dashboard returned 200 when the URL requested the
other fixture's ID, but displayed only the signed-in student's record. The
final pages had no console errors; their page and API requests returned
successful responses. The browser cleanup endpoint removed the temporary local
rows and run-created Redis keys, and independent counts returned to zero.
Fixture-preview checks remain separate evidence and do not prove authenticated
Supabase reads. No database reset, hosted Supabase access, or `anon` grant was
used.

**Dependencies:** AUTH-02 through AUTH-11  
**Files likely touched:** `tests/test_auth.py`, `tests/test_authorization.py`, `tests/test_role_reads.py`, `docs/supabase-setup.md`  
**Estimated scope:** Medium

### Checkpoint: Supabase foundation

- [ ] AUTH-01 through AUTH-03 complete; migrations apply cleanly to a non-production project and RLS denies anonymous access.
- [ ] No production records or accounts are seeded by tests.

### Checkpoint: Auth and SuperAdmin bootstrap

- [ ] AUTH-04 through AUTH-07 complete; login/session and role matrix pass, and the owner-controlled SuperAdmin can sign in.

### Checkpoint: Role read access

- [ ] AUTH-08 through AUTH-11 complete; all four roles see only permitted data or useful empty states.
- [ ] Other write workflows and data import remain deferred pending separate approval.

### Approved Feature: Teacher, Section, and Batch Management

This feature is a scoped exception to the read-only milestone, not a general
authorization for other writes. It covers Admin management of school-year
sections, batches, teacher assignments, and student-to-batch placement, plus
Teacher access to assigned batches and attendance. Do not expose these writes to
  other roles unless the supplied specification explicitly authorizes them.

#### Confirmed requirements and boundaries

- A teacher may cover batches across multiple sections through batch
  assignments; a batch may have multiple teachers; a section may contain
  multiple batches.
- Keep one canonical student record; its link to a Student login is optional
  until an account exists and unique when present. Do not create competing
  `students` and `admin_student` copies. Keep application/enrollment history
  separate only when it represents a distinct application lifecycle; batch
  placement history is a relationship, not a second student profile.
- Retain school-year, archived section/batch, student-to-batch placement, and
  attendance history. Do not hard-delete records that own historical data.
- Archiving a school year, section, or batch preserves existing relationships
  and authorized historical reads while blocking new operations on that item.
  Restoring it permits future operations without rewriting prior history.
- Prevent duplicate active student-batch placements, duplicate attendance per
  placement/date, and overlapping active schedules for a teacher.
- Attendance grain is one record per student-batch placement per calendar date.
  A student with multiple placements may have one attendance record for each
  placement on that date.
- Keep the canonical attendance row at one per placement/date. Current assigned
  Teachers may correct `Present`/`Absent`; each correction records the prior
  and new status, authenticated Teacher, and timestamp. Ended assignments
  cannot create or correct attendance.
- Batch schedules use one or more weekly recurring time slots in the sole
  daycare's local time, within the school year. Teacher conflicts occur when
  assigned batches have overlapping slots on the same weekday during
  overlapping dates.
- The sole daycare has an explicit, validated timezone. Attendance write access
  checks the assignment against both the attendance date and the current local
  calendar date in that timezone.
- Use `profiles` for Teacher account
  identity, define one canonical student entity and one new attendance entity
  for this app, and keep legacy import separate. Do not create parallel copies.
- Teacher authorization is batch-based: a Teacher's access to batches,
  students, and attendance must derive from that Teacher's batch assignments.
  Section membership, sole-daycare membership, or a submitted ID alone does not grant
  access. Ended assignments grant read-only access to batch, roster, and
  attendance records from the period when that assignment was active; they
  grant no attendance writes.
- Activity records may be reused only as required by an approved existing read
  view. Activity create/update/archive/delete operations remain deferred until
  the complete specification and explicit permissions are available.
- Preserve existing ICARE routes, role boundaries, interface conventions, and
  design tokens. Follow the approved React/Vite module order for frontend
  implementation; any new route or navigation item must be part of an approved
  workflow and point to a real page.
- Apply migrations and tests locally only. Do not link to or change production.

#### Logical data boundaries

These are relationship requirements, not final SQL names or columns. Confirm
the unresolved lifecycle and attendance details before writing those parts of
the domain schema. The new project is the canonical target for new records;
legacy import remains separate.

- The product has one public daycare. Its school years, sections, and batches
  form the operational hierarchy. Keep the already-applied `daycares` row and
  profile foreign keys as internal scope references; provision one daycare and
  do not build tenant onboarding or selection.
- Municipality Admin, Teacher, and Student records belong to this sole daycare.
  Super Admin is the technical-owner role; its operational data access is not
  established by the new product scope.
- School year owns sections; each section owns its batches.
- Teacher-to-batch assignment is many-to-many and must retain the dates/status
  needed to check active schedules and preserve assignment history. Ended
  assignments authorize only read access to records dated within that
  assignment's active period.
- `profiles` remains the canonical login identity. Define at most one canonical
  student entity and one attendance entity in the new project when their
  relationships and grain are approved. Do not create duplicate student or
  teacher account models; activity mutations remain deferred.
- A canonical student may exist before login provisioning. Its optional
  `profile_id` link is unique so one Student profile cannot produce multiple
  competing student records. Any legacy duplicate links remain a separate
  non-destructive reconciliation task.
- Student-to-batch placement is a historical relationship to the canonical
  student and batch. Enforce uniqueness for an active student-batch pair; do
  not silently impose a one-active-batch-per-student rule.
- Existing application/enrollment history remains distinct when it represents
  a real application lifecycle; batch placement must not replace or collapse
  it.
- Weekly recurring schedule slots belong to batches and are bounded by their
  school year. Schedule conflict checks cover both slot changes and teacher
  assignment changes.
- Every attendance record is anchored to exactly one student-batch placement,
  directly or through a meeting/session that unambiguously belongs to that
  placement's batch. The database prevents mismatched student, placement,
  batch, or session identities.
- Attendance uniqueness is one record per placement per calendar date and is
  enforced atomically by a database constraint or equivalent serialized
  transaction, not by a route-level pre-check alone.
- Attendance corrections update that canonical row and append an immutable
  history event in the same transaction; do not create a second current
  attendance row for a correction.
- Keep schedule-conflict enforcement safe under concurrent writes. A
  client-side or route-only pre-check is not sufficient.
- RLS and Flask route authorization both enforce role and record scope. A
  submitted student, teacher, section, batch, or daycare ID is never proof of
  authorization.

#### Implementation tasks

##### TB-01: Finalize the feature data and permission contract

**Description:** Reconcile the confirmed relationship requirements with the
profile/daycare relationship, legacy references, existing routes/templates, and
the supplied specification before adding the remaining domain schema.

**Acceptance criteria:**
- [x] Document canonical Student and Teacher identity links without
  duplicating student, teacher, attendance, or activity entities.
- [x] Define archive/restore behavior for school years, sections, and batches,
  including effects on student placement history and historical visibility.
- [x] Confirm attendance uniqueness grain: one row per student-batch placement
  per calendar date. The attendance row will reference that placement.
- [x] Confirm the existing `Present`/`Absent` statuses. A current assigned
  Teacher may correct a saved value; each correction retains prior/new values,
  actor, and timestamp. Former assignments cannot write.
- [x] Confirm batch schedules are weekly recurring slots, expressed in local
  daycare time and bounded by the school year. A teacher conflict means
  overlapping weekday/time slots during overlapping dates.
- [x] Define school-year, section, and batch archive behavior, including effects
  on child records, edits, restoration, and historical visibility.
- [x] Confirm Teacher access derives from batch assignments. Current assignments
  authorize scoped reads and attendance writes; ended assignments authorize
  read-only access to batch, roster, and attendance records from the assignment
  period.
- [ ] Map existing application/enrollment history separately from batch
  placement, including legacy duplicate identity reconciliation without
  deleting records.
- [x] Confirm a canonical student may exist before login provisioning. The
  optional link to a Student profile must be unique when present.
- [x] Confirm Supabase as the canonical target for future records. The local
  project already has migrations applied and no production/legacy data; the
  hosted project remains untouched. Legacy data import and source
  reconciliation remain separate and unapproved.
- [x] Confirm that no existing attendance rows are in the new target. Any
  legacy attendance import must first receive a non-destructive reconciliation
  plan for rows that cannot be linked to placements.
- [x] Record the confirmed Admin, Student, Super Admin, and Teacher data scope:
  one daycare, municipal Admin, Teacher access by batch assignment, Student
  access by linked profile, and Super Admin reserved for technical ownership.
  Retain the local daycare relationship as an internal scope key; Super Admin
  remains limited to the approved Admin Accounts read.
- [x] Treat the supplied text as the complete specification for this
  iteration. Keep activity mutations deferred because no explicit activity
  permission or operation is defined.

**Verification:** Reviewed the contract against the actual routes, templates,
profile migration, daycare migration, school-structure migration, and legacy
schema clues. The daycare/year/section/batch, canonical student/placement, and
Teacher assignment/schedule and attendance/correction-history migrations are
applied and tested against local Supabase. All 226 pgTAP assertions pass;
two-session checks reject timetable conflicts, block assignments racing with
archive, and prevent attendance writes racing with an assignment ending. Legacy
application/enrollment reconciliation remains separate and deferred. These
checks verify the retained internal daycare relationship and role scope; the
product still provisions one daycare only.

**Dependencies:** AUTH-01, AUTH-02  
**Files likely touched:** `docs/supabase-role-read-contract.md`, `tasks/plan.md`, `tasks/todo.md`  
**Estimated scope:** Small

##### TB-02: Add the local-first section, batch, and history schema

**Description:** Add only the relationships and constraints needed for school
years, sections, batches, teacher assignments, student placement history, and
attendance, integrating with the canonical domain entities established by
AUTH-03.

**Acceptance criteria:**
- [x] Migrations are additive and preserve existing records; no table reset,
  destructive migration, or duplicate student/teacher/attendance/activity
  model is introduced.
- [x] `profiles` remains the canonical login identity. Add no competing
  teacher/student account models; activity mutations remain deferred.
- [x] The canonical target mapping for each new school, student, teacher
  assignment, placement, and attendance entity is documented before its
  migration is written. Legacy import remains separate.
- [x] The new target has no attendance rows. Any future legacy attendance import
  remains separate and must reconcile unlinked rows before import.
- [x] Database constraints prevent duplicate active student-batch placements
  and duplicate attendance per placement/date, including concurrent requests.
- [x] Constraints or an equivalent atomic database operation prevent an
  attendance row from combining a student, placement, batch, or session that
  do not belong together.
- [x] A `Present`/`Absent` correction updates the canonical attendance row and
  appends immutable prior/new status, actor, and timestamp history atomically.
- [x] The canonical student-to-login relationship cannot create duplicate
  student records for one Student profile, while permitting a student record
  before login provisioning. Legacy conflicts remain outside this migration.
- [x] Teacher schedule overlaps are prevented atomically, including concurrent
  assignment or schedule changes through every approved write path.
- [x] RLS permits only the explicitly approved Admin management and assigned
  Teacher access derived from teacher-to-batch assignments; section or sole-
  daycare membership alone does not grant Teacher access. No unrelated write
  policy is added.
- [x] No production or demo records are seeded.

**Verification:** All profile, daycare/timezone, school-structure,
student/placement, Teacher assignment/schedule, and attendance/correction-history
migrations are applied locally. All 226 pgTAP assertions pass. `python
supabase/tests/verify_timetable_concurrency.py` passes both timetable conflict
orders, an archive race, reversed multi-table updates, and an assignment-ending
race against attendance insertion at `READ COMMITTED`. The local implementation
uses a single global guard. Multi-daycare write parallelism is not a product
requirement because only one daycare is provisioned. No hosted Supabase project
was changed.

**Dependencies:** AUTH-03, AUTH-06, TB-01  
**Files likely touched:** `supabase/migrations/`, `supabase/tests/`, `tests/test_supabase_schema.py`  
**Estimated scope:** Medium

##### TB-03: Manage school years, sections, and batches as Admin

**Description:** Add the authorized Admin workflow to create and maintain
school years, their sections, and their batches, including the approved
archive behavior.

**Acceptance criteria:**
- [ ] Admins can perform only the management operations recorded in TB-01;
  archiving school years, sections, or batches preserves records and historical
  relationships.
- [ ] Archive and restoration behavior follows TB-01 without hiding authorized
  historical records.
- [ ] Historical school years remain available for authorized lookup and cannot
  be hard-deleted through this workflow.
- [ ] Invalid or out-of-scope IDs are rejected server-side, and unsuccessful
  writes show an honest error rather than a success message.
- [ ] The interface follows project `DESIGN.md`, remains keyboard-usable, and
  reflows at the project breakpoints.

**Verification:** Exercise allowed and denied roles; school-year
create/archive and section/batch create/edit/archive behavior; validation,
empty/error states, and the local database result.

**Dependencies:** AUTH-04 through AUTH-06, TB-02  
**Files likely touched:** `app.py`, `templates/ADMIN/`, `tests/test_authorization.py`, `tests/test_section_batch_routes.py`  
**Estimated scope:** Medium

##### TB-04: Assign teachers and enforce schedule conflicts

**Description:** Add the Admin workflow for assigning multiple teachers to
batches and a teacher to multiple batches, with schedule conflict handling.

**Acceptance criteria:**
- [ ] Assignment history is retained and active membership is scoped to the
  authorized Admin.
- [ ] Current and former assignment visibility follows the history/access
  rules recorded in TB-01.
- [ ] A teacher can be assigned to batches in multiple sections without
  introducing a duplicate teacher-section or teacher account entity.
- [ ] Conflicting teacher schedules are rejected atomically for both
  assignment changes and every approved schedule create/update path, not only
  by browser validation.
- [ ] The conflict response identifies the action that needs correction
  without exposing records outside the sole daycare or the action's authorized
  scope.

**Verification:** Test non-overlapping and overlapping schedules, every
overlap-producing operation in the TB-01 inventory (including recurrence,
bulk, or restore operations if present), concurrent attempts, archived
assignments, and cross-Admin/Teacher denial locally.

**Dependencies:** TB-01, TB-02, TB-03  
**Files likely touched:** `app.py`, `templates/ADMIN/`, `tests/test_section_batch_routes.py`, `tests/test_authorization.py`  
**Estimated scope:** Medium

##### TB-05: Assign students to batches with history

**Description:** Add the approved Admin workflow for placing canonical student
records into batches while preserving prior placements and attendance.

**Acceptance criteria:**
- [ ] A duplicate active student-batch placement is rejected by a database
  constraint, including concurrent requests.
- [ ] Ending or changing a placement retains the old placement and attendance;
  it does not copy, delete, or rewrite the canonical student.
- [ ] Batch placement does not replace or collapse distinct application or
  enrollment history.
- [ ] The workflow does not assume that a student can have only one active
  batch unless TB-01 records that rule.

**Verification:** Test first placement, duplicate placement, history-preserving
change, archived batch, and unauthorized student/daycare identifiers.

**Dependencies:** TB-01 through TB-03  
**Files likely touched:** `app.py`, `templates/ADMIN/`, `tests/test_section_batch_routes.py`, `tests/test_authorization.py`  
**Estimated scope:** Medium

##### TB-06: Show assigned Teacher batches and record attendance

**Description:** Connect the existing Teacher roster and date-based attendance
views to authorized batch assignments and enable only the attendance writes
defined in TB-01.

**Acceptance criteria:**
- [ ] A Teacher can read only assigned batches and records dated within the
  assignment period, including read-only history after the assignment ends;
  only a current assignment permits attendance writes. Submitted identifiers
  never grant access.
- [ ] Attendance writes are attributable to the authenticated Teacher and one
  authorized student-batch placement. The server derives or validates related
  student, batch, and session identities rather than trusting independent
  submitted IDs.
- [ ] Duplicate attendance is prevented atomically at the grain approved in
  TB-01, including concurrent requests.
- [ ] Attendance remains readable after placement, batch, or section archival;
  no success is shown when a write fails.

**Verification:** Test assigned and unassigned batches, duplicate and
concurrent submissions, mismatched student/placement/batch/session IDs,
date/session boundaries, attendance history, and cross-Teacher access using
local identities and data.

**Dependencies:** AUTH-04 through AUTH-06, TB-02, TB-05  
**Files likely touched:** `app.py`, `templates/TEACHER/teacher_Students.html`, `templates/TEACHER/teacher_attendance_date.html`, `tests/test_attendance_routes.py`, `tests/test_authorization.py`  
**Estimated scope:** Medium

##### TB-07: Run feature regression and local security checks

**Description:** Verify the complete Admin and Teacher flows, constraints, and
role matrix against local Supabase without affecting production data.

**Acceptance criteria:**
- [ ] All feature invariants pass against empty and populated local fixtures.
- [ ] Concurrent duplicate attendance attempts leave exactly one record at the
  approved attendance grain.
- [ ] Anonymous, wrong-role, cross-Teacher, and other out-of-scope record access
  is denied.
- [ ] Existing student identity, attendance, activity, and route contracts
  outside this feature are unchanged.
- [ ] The supported interface works at 320, 768, 1024, and 1440 CSS pixels;
  keyboard focus and WCAG AA basics are checked.

**Verification:** Run Python tests and `supabase test db`; use a local browser
pass for Admin and Teacher interactions when the app/auth stack is available.
Record any unavailable runtime check rather than claiming it passed.

**Dependencies:** TB-02 through TB-06  
**Files likely touched:** `tests/`, `supabase/tests/`, `tasks/plan.md`, `tasks/todo.md`  
**Estimated scope:** Medium

### Feature checkpoint: Teacher, Section, and Batch

- [ ] TB-01 decisions are documented before schema implementation.
- [ ] Local migrations preserve canonical records and enforce uniqueness,
  schedule, authorization, and history invariants.
- [ ] Admin and Teacher flows pass the local role matrix and browser checks.
- [ ] No production database, production account, or existing record was reset
  or changed.

### Phase 3: Role Portals

#### F06 — Rebuild the Admin shell

**Description:** Make the Admin shell extend the shared base and use consistent responsive navigation.

**Acceptance criteria:**
- [x] Navigation remains available by keyboard and on narrow screens.
- [x] Active-page state is conveyed by more than color alone.

**Verification:** [x] Rendered endpoint fixtures; verified keyboard focus, active-page state, and responsive navigation at 320/768/1024/1440.

**Dependencies:** F02, F03  
**Files likely touched:** `templates/ADMIN/admin_base.html`  
**Estimated scope:** Small

#### F07 — Admin dashboard and activities

**Acceptance criteria:**
- [x] Summary values and quick actions use consistent hierarchy and clear unavailable/empty states.
- [x] Existing links and template variables remain intact.

**Verification:** [x] Rendered both pages with fixtures; checked route targets, empty messaging, and responsive layout at 320/768/1024/1440.

**Dependencies:** F06  
**Files likely touched:** `templates/ADMIN/admin_dashboard.html`, `templates/ADMIN/admin_activities.html`  
**Estimated scope:** Small

#### F08 — Admin teacher management

**Acceptance criteria:**
- [x] Teacher lists, archived state, add/edit forms, and details use shared patterns.
- [x] Form labels, native validation cues, and destructive-action affordances are clear.

**Verification:** [x] Rendered populated/empty list and detail/form fixtures; checked keyboard order/focus, field labels, responsive layouts at 320/768/1024/1440, and the teacher-save 503 state.

**Dependencies:** F06  
**Files likely touched:** `templates/ADMIN/admin_teachers.html`, `admin_archived_teachers.html`, `add_teacher_admin.html`, `view_teacher.html`, `edit_teacher.html`  
**Estimated scope:** Medium

#### F09 — Admin student lists

**Acceptance criteria:**
- [ ] Active, archived, and account lists share table/search/filter patterns.
- [ ] Tables reflow or provide an accessible narrow-screen alternative.

**Verification:** Render populated and empty fixtures; check table navigation and mobile overflow.

**Dependencies:** F06  
**Files likely touched:** `templates/ADMIN/admin_students.html`, `admin_students_accounts.html`, `admin_archived_students.html`  
**Estimated scope:** Small

#### F10 — Admin student details and account editing

**Acceptance criteria:**
- [ ] Student details and edit actions use consistent page headers, form controls, and status messaging.
- [ ] Existing field names and route targets remain unchanged.

**Verification:** Render detail/edit fixtures and test labels, focus order, and error states.

**Dependencies:** F06, F09  
**Files likely touched:** `templates/ADMIN/view_student.html`, `view_admin_student.html`, `edit_student_account.html`  
**Estimated scope:** Small

#### F11 — Admin enrollment workflow

**Acceptance criteria:**
- [ ] Enrollment list, add form, and detail view share a clear status/action hierarchy.
- [ ] Required, invalid, and unavailable states are understandable and accessible.

**Verification:** Render pending/approved/empty fixtures and validate form semantics.

**Dependencies:** F06  
**Files likely touched:** `templates/ADMIN/admin_enrollment.html`, `admin_add_enrollment.html`, `admin_view_enrollment.html`  
**Estimated scope:** Small

#### F12 — Admin reports and profile

**Acceptance criteria:**
- [ ] Report and profile pages use shared cards/forms and do not hide errors or empty states.
- [ ] Existing route and data bindings remain intact.

**Verification:** Render report/profile fixtures; keyboard-check profile controls.

**Dependencies:** F06  
**Files likely touched:** `templates/ADMIN/admin_reports.html`, `admin_profile.html`, `admin_edit_profile.html`  
**Estimated scope:** Small

#### F13 — Rebuild the Teacher shell

**Acceptance criteria:**
- [ ] The shell shares global tokens and presents responsive, keyboard-accessible navigation.

**Verification:** Render a teacher page at all four target widths.

**Dependencies:** F02, F03  
**Files likely touched:** `templates/TEACHER/teacher_Base.html`  
**Estimated scope:** Small

#### F14 — Teacher dashboard, roster, and student detail

**Acceptance criteria:**
- [ ] Dashboard summaries, roster, and student detail use consistent information hierarchy.
- [ ] Missing student data has a useful empty/error state.

**Verification:** Render populated and empty fixtures; check links, focus, and overflow.

**Dependencies:** F13  
**Files likely touched:** `templates/TEACHER/teacherdashboard.html`, `teacher_Students.html`, `teacher_view_student.html`  
**Estimated scope:** Small

#### F15 — Teacher attendance

**Acceptance criteria:**
- [ ] Calendar/date views remain operable by keyboard and usable on mobile.
- [ ] Existing date navigation and attendance controls remain intact.

**Verification:** Render calendar and date fixtures; test keyboard navigation and narrow widths.

**Dependencies:** F13  
**Files likely touched:** `templates/TEACHER/teacher_attendance_calendar.html`, `teacher_attendance_date.html`  
**Estimated scope:** Small

#### F16 — Teacher progress and reports

**Acceptance criteria:**
- [ ] Progress, reports, and report submission share table/form/message patterns.
- [ ] No UI claims that report submission succeeded when the backend returns `503`.

**Verification:** Render fixture states and exercise the unavailable response state.

**Dependencies:** F13  
**Files likely touched:** `templates/TEACHER/teacher_Progress.html`, `teacher_Reports.html`, `submit_report.html`  
**Estimated scope:** Small

#### F17 — Rebuild the Super Admin shell

**Scope update:** This is now the React host and shared React role-shell
foundation for the approved migration. Existing Jinja shells remain in place
for routes not yet migrated.

**Acceptance criteria:**
- [ ] React/Vite serves the three approved Super Admin routes through Flask's
  existing authorization gate. Do not register a wildcard page fallback.
- [ ] The development proxy reaches Flask without bypassing session, CSRF, or
  route authorization; production HTML is protected and built assets expose no
  application data.
- [ ] The shared API client has success/error coverage and does not log
  credentials or response data.
- [ ] Migrated role sidebars use Lucide icons and keep labels, destinations,
  dimensions, and states from `DESIGN.md`; unconverted Jinja sidebars remain
  unchanged.

**Verification:** Test anonymous, wrong-role, and allowed requests, exact-route
precedence, asset boundaries, development proxy/session behavior, build, lint,
and browser behavior at the project breakpoints.

**Dependencies:** F02, F03  
**Files likely touched:** `app.py`, `auth.py`, `frontend/`, `tests/`  
**Estimated scope:** Medium

#### F18 — Super Admin dashboard and admin management

**Scope update:** The initial React slice is limited to the dashboard,
read-only Admin Accounts, and registration preview. The nine page routes in
[`SPEC-superadmin-preview-pages.md`](../docs/SPEC-superadmin-preview-pages.md) are
handled by the approved follow-up tasks below. No other routes gain new reads.

**Acceptance criteria:**
- [ ] Dashboard examples appear only in the loopback fixture preview; production
  shows the existing unavailable-data state without sample values.
- [ ] The only live Super Admin read returns non-archived Admin rows with exactly
  `id`, `username`, `role`, `status`, and `created_at`, with the existing
  100-character search limit and 100-row pagination.
- [ ] Registration is a client-only preview. It does not create an account or
  transmit password or file data. Existing registration writes remain `503`.
- [ ] Other Super Admin reads and writes retain their existing behavior, except
  for the exact fixture-only page routes handled by the follow-up spec.

**Verification:** Test the JSON contract, search boundaries, pagination,
authorization, fixture isolation, no-submit registration behavior, keyboard
access, and 320/768/1024/1440 layouts.

**Dependencies:** F17  
**Files likely touched:** `app.py`, `tests/`, `frontend/src/`, `docs/SPEC-superadmin-portal.md`  
**Estimated scope:** Medium

#### F19 — Super Admin teacher management

**Scope update:** Approved as the first fixture-only follow-up in
[`SPEC-superadmin-preview-pages.md`](../docs/SPEC-superadmin-preview-pages.md).
Migrate the exact Teachers list, archived list, and detail GET routes to React.
Do not add teacher data reads or enable archive, restore, or delete actions.

**Acceptance criteria:**
- [ ] The active list, archived list, and detail routes render through the React
  host after Flask authorization.
- [ ] The active list search and navigation use only local preview fixtures;
  unavailable-data and empty states are clear.
- [ ] The pages expose no write controls, send no data requests, and keep the
  existing write handlers unavailable.

**Verification:** See SPP-01 through SPP-03 in `tasks/todo.md`; browser-check
the routes, keyboard interactions, console/network, and 320/768/1024/1440 layouts.

**Dependencies:** F17, F18  
**Files likely touched:** `app.py`, `frontend/src/`, `tests/`  
**Estimated scope:** Medium

#### F20 — Super Admin student management

**Scope update:** Approved as a later fixture-only follow-up in
[`SPEC-superadmin-preview-pages.md`](../docs/SPEC-superadmin-preview-pages.md).
Migrate the exact Students list, archived list, and detail GET routes to React.
Do not add student or family data reads.

**Acceptance criteria:**
- [ ] The three existing routes render through the React host after Flask
  authorization, using local preview fixtures only.
- [ ] Production shows unavailable-data states without student or family
  fixture details; no write controls or data requests are added.
- [ ] Existing Jinja templates and all student write handlers remain unchanged.

**Verification:** Verify exact routes, role authorization, fixture isolation,
unchanged writes, keyboard access, and 320/768/1024/1440 layouts.

**Dependencies:** F17, F19  
**Files likely touched:** `app.py`, `frontend/src/`, `tests/`  
**Estimated scope:** Medium

#### F20a — Super Admin archived Admins and details

**Scope update:** The archived Admin list and Admin detail are included in the
approved fixture-only follow-up spec, after the Teachers and Students slices.

**Acceptance criteria:**
- [ ] Both exact GET routes render through React after Flask authorization.
- [ ] Local fixtures are clearly labeled; production shows unavailable-data
  states without Admin fixture details.
- [ ] No data request or write control is added; existing Jinja templates and
  write handlers remain unchanged.

**Verification:** See SPP-07 through SPP-09 in `tasks/todo.md`; test exact
routes, authorization, fixture isolation, keyboard access, and all breakpoints.

**Dependencies:** F17, F19, F20  
**Files likely touched:** `app.py`, `frontend/src/`, `tests/`  
**Estimated scope:** Medium

#### F21 — Super Admin gamified page

**Scope update:** Approved as a later fixture-only follow-up in
[`SPEC-superadmin-preview-pages.md`](../docs/SPEC-superadmin-preview-pages.md).
Migrate the existing Gamified GET route to React without operational data reads
or writes.

**Acceptance criteria:**
- [ ] The exact existing route renders through the React host after Flask
  authorization and uses local preview data only.
- [ ] Production shows an honest unavailable state; no data request, write
  control, or Jinja template removal is introduced.

**Verification:** Test route authorization, fixture isolation, no API/write
requests, empty/unavailable states, and all project breakpoints.

**Dependencies:** F17, F20a  
**Files likely touched:** `app.py`, `frontend/src/`, `tests/`  
**Estimated scope:** Medium

### Approved implementation sequence: Super Admin fixture-only pages

Architecture:

- Keep each page on its existing exact Flask GET route and use the existing
  `READ_ROLES` authorization entries; no auth matrix change or wildcard route.
- Use `_react_page_response` for the approved page document. Only
  `tests/ui_preview.py` injects fixed fixture data; production pages render
  unavailable-data states and make no API requests.
- Keep preview-only search and in-page links client-side. Omit write controls;
  existing write handlers remain unchanged.
- Reuse the React shell, iCare tokens, and bounded keyboard-scrollable tables.
  Keep all Jinja templates untouched.

Task list: SPP-01 through SPP-12 in `tasks/todo.md`, ordered as Teachers,
Students, Admins, then Gamified. Each route, UI, and fixture increment is
verified before moving to the next.

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Fixture data leaks into production responses or bundles | High | Inject only from the loopback preview process and test production output for fixture values. |
| Route expansion captures an API or write path | High | Register only the exact GET views and keep route/auth regression tests. |
| Dense tables overflow narrow screens | Medium | Use bounded table scrolling, keyboard instructions, and browser checks at all project widths. |
| Existing worktree changes are overwritten | High | Limit edits to the approved files, inspect the current worktree before each slice, and do not stage or commit. |

Open questions: None; this plan follows the approved delta spec.

### Phase 4: Learning Games

#### F22 — Shared game shell and presentation

**Description:** Create reusable game-page chrome and responsive tile/round styles without changing game rules.

**Acceptance criteria:**
- [ ] Game shell supports category pages, difficulty selectors, and round pages.
- [ ] Existing image assets and local game-progress behavior remain intact.
- [ ] No database-backed score action is presented as successful.

**Verification:** Render a representative category, selector, and round from fixtures; test keyboard and mobile layout.

**Dependencies:** F02, F03  
**Files likely touched:** `templates/GAMES/game_base.html`, `static/css/games.css`, `tests/test_templates.py`  
**Estimated scope:** Small

#### Repeated game-slice contract

Each matrix cell below is one task. A selector slice covers exactly five templates (one category hub plus four difficulty selectors); a round slice covers exactly three templates for one difficulty. This keeps each task at or below five files.

**Acceptance criteria for every slice:**
- [ ] The page group extends/uses the shared game presentation and preserves existing route names and game-specific interactions.
- [ ] Round completion/local progress still works; there is no fake database persistence or success state.
- [ ] Test fixtures render all pages in the slice; no horizontal overflow at target breakpoints.

**Verification for every slice:** Run the focused fixture/render checks for the
page implementation; manually exercise one round interaction in a real browser
and check keyboard/focus/console behavior.

| Category | Hub + 4 difficulty selectors (5 templates) | Easy rounds (3) | Medium rounds (3) | Hard rounds (3) | Extreme rounds (3) |
|---|---|---|---|---|---|
| Animals | G01-S | G01-E | G01-M | G01-H | G01-X |
| Bodyparts | G02-S | G02-E | G02-M | G02-H | G02-X |
| Colors | G03-S | G03-E | G03-M | G03-H | G03-X |
| Days & Months | G04-S | G04-E | G04-M | G04-H | G04-X |
| Fruits & Vegetables | G05-S | G05-E | G05-M | G05-H | G05-X |
| Letters | G06-S | G06-E | G06-M | G06-H | G06-X |
| Numbers | G07-S | G07-E | G07-M | G07-H | G07-X |
| Opposites | G08-S | G08-E | G08-M | G08-H | G08-X |
| Shapes | G09-S | G09-E | G09-M | G09-H | G09-X |
| Weather | G10-S | G10-E | G10-M | G10-H | G10-X |

**Dependencies:** Every slice depends on F22. Each category's round slices also depend on that category's selector slice.  
**Files likely touched:** The listed category's five selector templates or three round templates under `templates/GAMES/<CATEGORY>/`.  
**Estimated scope:** Small per round slice; Medium per selector slice.

### Phase 5: Final Verification and Handoff

#### F23 — Full UI regression and accessibility review

**Acceptance criteria:**
- [ ] All 214 existing page experiences are covered by fixture, API, or browser
  checks, or a documented exception.
- [ ] Representative screens from every page family pass 320/768/1024/1440 layout checks and WCAG 2.1 AA review.
- [ ] Fixture previews render the intended public, Student, Teacher, Admin, and
  existing Super Admin page families; this is visual verification, not proof of
  live authentication, authorization, or RLS.
- [ ] Unavailable writes are presented honestly in the fixture preview; no
  successful persistence is simulated.

**Verification:** Run the full standard-library test suite, frontend lint/build,
and browser passes across migrated React pages, remaining Jinja page families,
and each game category.

**Dependencies:** F04–F22  
**Files likely touched:** `tests/test_templates.py`, `docs/ui-design-contract.md`  
**Estimated scope:** Small

#### F24 — Document local UI verification

**Acceptance criteria:**
- [ ] README explains how to run Flask, the React/Vite development server,
  fixture-render checks, frontend tests/build/lint, and browser review.
- [ ] Documentation states fixtures are test-only and that fixture-preview writes are unavailable. Supabase setup, migrations, Super Admin provisioning, and AUTH verification remain documented in the later AUTH tasks.

**Verification:** Follow the documented commands from a clean environment.

**Dependencies:** F03, F23  
**Files likely touched:** `README.md`  
**Estimated scope:** Small

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| The internal schema can represent multiple daycare IDs while product scope is one daycare | Future code could accidentally introduce tenant onboarding or selection | Provision only one daycare; RLS enforces record scope, and no onboarding or tenant-selection workflow is approved. Do not reset local data or touch hosted Supabase during UI work. |
| Super Admin is a technical-owner role and an earlier AUTH-06 version approved global reads | Future work could expose operational or sensitive records beyond the revised role purpose | The old operational policies are removed; retain only the field-limited Admin Accounts read unless more access is separately approved. |
| Legacy source contains hard-coded Supabase configuration and unsafe credential fallbacks | Reusing old auth could expose privileged access or accept weak credentials | Reconstruct schema/route needs only; verify key type and rotate exposed privileged keys; use Supabase Auth and environment configuration. |
| Username login must map to Supabase Auth identity | A public lookup could leak account identifiers | Keep mapping server-side, return generic errors, rate-limit login, and test enumeration attempts. |
| Existing role checks are inconsistent and some routes are unprotected | A user may reach another role's data or write endpoints | Test a route-by-role matrix and RLS; deferred writes fail closed. |
| 170 standalone game templates contain distinct interactions | Bulk styling or markup changes could break game behavior | Migrate one category/difficulty slice at a time; preserve scripts and test one interaction per slice. |
| Inline styles dominate the current templates | Shared tokens may be overridden by legacy rules | Remove/migrate conflicting styles as each page slice is adopted; avoid a global override-only redesign. |
| Specific student reading level is not established | Typography and instructions may miss the learners' needs | Use short, concrete instructions and image-led choices for the confirmed 3–5 age range; revisit copy complexity if a reading level is later specified. |
| Existing worktree contains pending user changes | An implementation pass could overwrite unrelated work | Inspect the worktree before each slice and preserve changes outside the approved React migration. |

## Open Questions

- Confirm the specific student reading level and any school-specific content constraints; the target age range is 3–5.
- The fixed internal `daycares`/`profiles.daycare_id` scope decision is resolved: retain it and provision one daycare only.
- Before AUTH-08, keep the technical-owner Super Admin limited to the approved
  Admin Accounts read unless a separate permission review approves more.
- If legacy data import is requested later, confirm its source and mapping first; no legacy import is approved now.
- Confirm the authorized operator and documented procedure for manually provisioning non-SuperAdmin accounts during the first milestone.
- Resolve remaining data-contract questions in [`docs/supabase-role-read-contract.md`](../docs/supabase-role-read-contract.md) before implementing their corresponding role reads or adding more schema, including account-to-record links, legacy student/progress meanings, report surfaces, `/api/students`, and the Teacher dashboard student-link parameter mismatch.
- Confirm retention/deletion and allowed readers for child/family data, attendance, reports, and attachments before storing production records.
- For TB-01, define school-year and section/batch lifecycle, schedule mutation paths, student login optionality, and attendance statuses/corrections. Weekly recurrence, attendance grain, and former-assignment read-only access are confirmed. The supplied specification is complete for this iteration; activity mutations remain deferred.
- The new Supabase target is canonical for future records and currently has no hosted tables or accounts. Legacy files are discovery clues, not a verified live schema; import remains unapproved.

## Approved scope update: Super Admin Games & Activities catalog

Source spec: [`SPEC-superadmin-games-activities.md`](../docs/SPEC-superadmin-games-activities.md)

Build the exact protected `/super_admin/games-activities` page for Super Admins.
Reuse the ten static category records and existing artwork already used by the
Student Dashboard. The page is informational only: it adds no catalog controls,
data reads, APIs, database access, score writes, or changes to student game
routes and mechanics. Keep `/super_admin/gamified` as Activity Records.

Design read: staff catalog for Super Admin, Light Soft SaaS with restrained
educational character, ENERGY 2 / RHYTHM 1 / MOTION 1. The artwork provides the
visual identity; a compact image-and-label grid suits ten equally weighted
categories without adding decorative chrome or interaction controls.

### Implementation sequence

1. Add failing Flask route and role-matrix tests, then register the exact GET
   route for Super Admin only.
2. Extract the Student Dashboard's existing category metadata into a shared
   module and verify all student destinations remain unchanged.
3. Add the exact React route, page, loading label, and render tests. Keep each
   category informational and use only existing static artwork.
4. Replace the Super Admin sidebar's disabled item with the active route link,
   add responsive page styling, and verify navigation, accessibility, network,
   console, and layout at 320, 768, 1024, and 1440 CSS pixels.

| Risk | Impact | Mitigation |
|---|---|---|
| Route or authorization changes expose a lookalike path or another role | High | Use an exact Flask GET route and test anonymous, all roles, and path variants. |
| Shared metadata extraction changes student game destinations | Medium | Preserve the current ten labels, paths, artwork, and image dimensions in focused tests. |
| Artwork causes narrow-screen overflow or layout shift | Medium | Use a reflowing grid, intrinsic image dimensions, and browser checks at every required width. |

Task list: SPP-13 through SPP-16 in `tasks/todo.md`. Existing task statuses and
unrelated worktree changes remain untouched.

### Result (2026-12-01)

Implemented the exact Super Admin-only Flask and React routes, shared the ten
existing category records with the Student Dashboard, and added the read-only
image catalog and active sidebar link. All 348 Python tests and 265 frontend
tests pass. ESLint passes on the changed frontend JavaScript files, and the
production Vite build passes with five existing Flask stylesheet paths left for
runtime resolution. Repository-wide ESLint still reports 47 existing errors in
untouched files.

The fixture-backed browser check returned 200 for the route, loaded all ten
artwork files, showed the expected headings and active navigation, and had no
console errors or warnings. The catalog made no category-data requests; the
shared Super Admin shell still made its existing unread-announcement count
requests. No horizontal page overflow appeared at 320, 768, 1024, or 1440 CSS
pixels. A 768px regression check confirmed the desktop sidebar hides the mobile
Menu trigger, avoiding overlap with the wordmark; the mobile drawer still opens
below the breakpoint and Escape returns focus to its trigger. Keyboard focus
reached the skip link with a visible 3px outline. Existing Activity Records
and student game routes remain unchanged.

## Approved scope update: Super Admin live Teacher records

**Spec:** [`SPEC-superadmin-teacher-records.md`](../docs/SPEC-superadmin-teacher-records.md)

**Status:** The capability scope, Teacher spec, and implementation plan were
approved on 2026-12-01. After local verification exposed a shared-schema
permission regression, the user approved amending SALT-01 to use a dedicated
non-exposed `superadmin_private` schema. Both Teacher migrations are applied
locally; no remote migration was applied. This plan covers only
`superadmin-teacher-records`; Student records and Admin details require their
own approved specs.

**Description:** Replace fixture-only live-app Teacher lists and details with
protected, read-only reads from `profiles`. Use only `id`, `username`, `role`,
`status`, and `created_at`. The isolated fixture preview remains fixture-only.
Do not add table changes, RLS policies, table grants, or writes.

**Design Read:** A staff-facing record-management screen in iCare's Light Soft
SaaS style, at ENERGY 2 / RHYTHM 2 / MOTION 1. Airtable informs table hierarchy
and restrained dividers only; `DESIGN.md` remains the visual source of truth.

### Architecture decisions

- Keep Flask's existing Super Admin route gate and use the signed-in user's
  scoped Supabase client for each RPC.
- Put `SECURITY DEFINER` query functions in a dedicated, non-exposed
  `superadmin_private` schema. Do not grant `authenticated` usage on the shared
  `private` schema, whose access is intentionally restricted for existing
  policy helpers.
- Use a fixed empty `search_path`; check for an active SuperAdmin through
  `auth.uid()` before list argument validation; return no rows to other callers
  and only the five approved fields. Public RPC wrappers remain
  `SECURITY INVOKER`, with execution explicitly limited to `authenticated`.
- Keep the existing integer detail route for numeric fixture IDs and add the
  matching UUID route for live profiles. Do not introduce a wildcard fallback.
- Keep fixture rendering as a separate branch. Live lists use the API's
  sentinel pagination and do not display a total-record count.
- Apply additive migrations and run database tests on local Supabase only.
  Do not reset local data, target a remote project, stage, or commit.

### Phase 1: Database boundary

#### SALT-01: Add and verify the read-only database functions

**Description:** Write pgTAP regression coverage first, then add the
list/detail `superadmin_private` functions and public invoker wrappers required
by the amended, user-approved API contract. Restore the shared `private` schema
to its pre-SALT-01 authenticated access boundary.

**Acceptance criteria:**

- [x] The functions return only Teacher `id`, `username`, `role`, `status`, and
  `created_at`, with active/inactive and archived list scopes, search, stable
  ordering, sentinel pagination, and UUID detail lookup.
- [x] A non-active or non-SuperAdmin caller receives no rows or validation
  details. Anonymous callers cannot execute the RPCs.
- [x] The migrations change no table, column, RLS policy, table grant, or
  unrelated private-schema access.

**Verification:** The first migration
(`20261201081357_superadmin_teacher_records.sql`) exposed the existing roster
helper by granting `authenticated` usage on shared schema `private`, and
validated list input before authorization. Cross-model review also found that
the first migration was not independently usable if rollout stopped before the
follow-up. The source migration now creates and uses `superadmin_private` from
the outset; the follow-up migration
(`20261201131300_superadmin_teacher_records_security_boundary.sql`) converges
the already-applied local state, authorizes before validation, and restores the
shared-schema boundary. A second review found that integer/bigint argument
conversion could fail before the authorization and validation checks; the list
RPCs now accept numeric arguments, reject fractional or out-of-contract values,
and cast only after validation. Regression coverage also verifies old overloads
are removed. The follow-up was rerun in a transaction against the local stack.
Focused pgTAP passes 72/72; the full local database suite passes 570/570 across
18 files; security advisors report no issues. A post-fix adversarial review
flagged a possible pgTAP plan mismatch; the test file contains 72 assertions
and the focused run reported `Tests=72` and `PASS`, so the finding was not
reproducible. No remote migration or database reset was used.

**Dependencies:** Approved Teacher spec  
**Files likely touched:** generated Teacher Records migrations,
`supabase/tests/superadmin_teacher_records_rls_test.sql`  
**Estimated scope:** Small

### Checkpoint: Database boundary

- [x] Local pgTAP proves field allowlists, function privileges, role checks,
  result scoping, search, ordering, and pagination.
- [x] The migration contains function definitions and required schema/function
  ACLs only; no tables, columns, RLS policies, table grants, or write paths.

### Phase 2: Protected Flask APIs

#### SALT-02: Add the list and detail APIs

**Description:** Add the SuperAdmin-only list and UUID detail JSON endpoints,
validate query parameters, call the functions with the signed-in scoped client,
and reject malformed or over-broad provider responses.

**Acceptance criteria:**

- [x] The APIs match the approved envelopes, exact five-field allowlist,
  100-row page size, stable page metadata, status scope, search limit, and
  generic provider errors.
- [x] Anonymous and wrong-role requests are denied before a provider call.
- [x] Existing numeric detail routes and write handlers retain their behavior;
  the new UUID detail document route remains behind the same Super Admin gate.

**Verification:** Run
`.\.venv\Scripts\python.exe -m unittest tests.test_superadmin_teacher_records tests.test_authorization`.

**Dependencies:** SALT-01  
**Files likely touched:** `app.py`, `core/auth.py`,
`tests/test_superadmin_teacher_records.py`  
**Estimated scope:** Medium

**Result:** Implemented the SuperAdmin-only live list and UUID detail APIs using
the signed-in user's scoped client. Query bounds, exact provider row shapes,
status scope, pagination, and generic failures are covered. Added the protected
UUID detail document route while retaining the numeric fixture route and all
write handlers. The focused Teacher API tests pass 13/13; the combined Teacher,
authorization, and Admin Accounts regression run passes 54/54.

### Checkpoint: Protected API

- [x] Focused Flask tests pass for success, invalid inputs, pagination,
  authorization, provider failure, wrong-role data isolation, and unchanged
  writes.

### Phase 3: React live records

#### SALT-03: Add the frontend contract and UUID route parsing

**Description:** Add a focused API helper that validates list/detail response
shapes and update exact route parsing to accept live UUIDs while preserving
numeric fixture detail IDs.

**Acceptance criteria:**

- [x] Frontend validation rejects unexpected fields, roles, statuses, and
  malformed pagination metadata.
- [x] Only the exact numeric fixture and UUID Teacher detail paths resolve.
- [x] Search and page values are encoded consistently with the API contract.

**Verification:** Run `npm --prefix frontend test`.

**Dependencies:** SALT-02  
**Files likely touched:** `frontend/src/routes.js`,
`frontend/src/routes.test.js`, `frontend/src/features/superadminTeachers.js`,
`frontend/src/features/superadminTeachers.test.js`  
**Estimated scope:** Medium

**Result:** Frontend contract and route tests cover exact allowlists, malformed
metadata, UUID live details, numeric fixture details, and encoded search/page
values. The full frontend suite passes 287/287.

#### SALT-04: Connect the Teacher list and detail screens

**Description:** Load active/archived records and UUID details in the regular
application. Preserve the fixture-preview path without network requests and
show only fields supported by the live schema.

**Acceptance criteria:**

- [x] Live list and detail screens provide loading, empty, error, and not-found
  states. Search, page navigation, and active/archived selection use the API.
- [x] The live table/detail show only approved fields and omit the unsupported
  personal, email, mobile, and address fields.
- [x] The live footer omits total-record counts; fixture preview keeps its
  existing local count and details.
- [x] No page adds a write control or request.

**Verification:** Run frontend tests, changed-file lint, and the production
build. Exercise populated, empty, unavailable, and not-found states.

**Dependencies:** SALT-03  
**Files likely touched:** `frontend/src/pages/SuperAdminTeachers.jsx`,
`frontend/src/pages/SuperAdminTeachers.test.js`,
`frontend/src/components/SuperAdminRecordsFooter.jsx`  
**Estimated scope:** Medium

**Result:** Component tests cover preview isolation, loading/empty/error/not-found
states, the five-field contract, pagination, and absence of writes. The
authenticated browser confirms populated active records, URL search and clear,
the archived empty state, UUID detail navigation, 404 handling, keyboard
navigation, and no page overflow at 320/768/1024/1440 CSS pixels. The local
browser dataset contains two active records, so the enabled next-page path is
covered by tests rather than a populated live second page.

### Checkpoint: React live records

- [x] Frontend tests prove preview isolation, live API requests, all data states,
  UUID detail navigation, URL search/history, and no write requests.
- [x] Production assets contain no fixture records.

### Phase 4: Documentation and integrated verification

#### SALT-05: Fold the shipped behavior into source documentation

**Description:** After implementation, update the existing Super Admin
specifications and capability map so the live Teacher exception replaces the
fixture-only description for these exact routes only. Keep all Student and
Admin-detail boundaries unchanged.

**Acceptance criteria:**

- [x] The capability map names `superadmin-teacher-records` and its dependency.
- [x] Existing Super Admin specs distinguish live Teacher records from the
  remaining fixture-only pages and unavailable reads.
- [x] The Teacher delta is marked implemented without widening Student/Admin
  scope.

**Verification:** Review all changed docs against the shipped routes, API
contract, fields, and database migration.

**Dependencies:** SALT-04  
**Files likely touched:** `docs/CAPABILITY-MAP-frontend-react.md`,
`docs/SPEC-superadmin-portal.md`, `docs/SPEC-superadmin-preview-pages.md`,
`docs/SPEC-superadmin-teacher-records.md`,
`docs/SPEC-superadmin-ui-refresh.md`  
**Estimated scope:** Medium

**Result:** Reviewed the route and response contracts against `frontend/src/routes.js`,
`app.py`, and the final dedicated-schema migration. The docs preserve the exact
Teacher exception, the five-field allowlist, numeric fixture preview, unchanged
writes, and unavailable Student/Admin details. No other module or data scope is
widened.

#### SALT-06: Run integrated local and browser verification

**Description:** Verify the approved slice end-to-end and record exact results.
Use the local Supabase stack and authenticated local browser session only.

**Acceptance criteria:**

- [x] Python and frontend suites, changed-file lint, production build, and the
  local pgTAP test pass. Existing unrelated failures are reported without
  weakening or skipping checks.
- [x] Browser checks and component tests cover list/detail navigation,
  active/archived selection, search, pagination, loading/empty/error/not-found
  states, keyboard use, console/network behavior, and
  320/768/1024/1440 CSS-pixel layouts.
- [x] No remote project is changed, no database reset is performed, and no
  unrelated worktree changes are modified.

**Verification:** Run the commands in the Teacher spec, the focused pgTAP
command in SALT-01, and the authenticated browser matrix. Record the exact
results in this plan and `tasks/todo.md`.

**Dependencies:** SALT-01 through SALT-05  
**Files likely touched:** `tasks/plan.md`, `tasks/todo.md`  
**Estimated scope:** Small

**Result:** Full Python unittest discovery passes 383 tests; the full frontend
suite passes 287/287; ESLint passes on the seven changed Teacher route/API/page
files; the production build succeeds. The build retains five existing Flask
`/static/css/...` references for runtime resolution. Local
`supabase test db supabase/tests/superadmin_teacher_records_rls_test.sql`
passes all 72 pgTAP tests against `127.0.0.1:54322`.

The authenticated role matrix passes live read scopes, empty/unavailable states,
cross-student isolation, anonymous/cross-role denials, and unchanged score-write
denials. In the Super Admin browser, active list/search/clear, archived empty
state, UUID detail, an unknown-UUID 404 state, page-2/previous-page navigation,
and a 400 error state from a deliberately overlong search were checked. Live
detail displays only the approved profile fields and has no write controls;
Teacher API calls were GET-only. The browser emitted only expected resource
errors for the deliberately exercised 400 and 404 responses; successful routes
had no console warnings/errors. Keyboard checks covered the skip link, visible
focus, Enter to open the mobile drawer, and Escape to close it and restore
focus. List and detail layouts at 320, 768, 1024, and 1440 CSS pixels had no
page-level horizontal overflow; at 320px, the table overflow stayed inside its
named scroll region. The local browser contained two active Teacher records, so
the enabled next-page result is covered by frontend tests; browser pagination
verified page 2 and returning to page 1. Temporary role-matrix rows and Redis
keys were removed and verified absent. No remote project or migration was
targeted, and no database reset was performed. Chrome offline emulation
navigated to its own `ERR_INTERNET_DISCONNECTED` page rather than the app, so
transport-level offline behavior was not visually verified; component tests
cover the unavailable state, and the browser confirmed that state through the
controlled HTTP 400 path.

### Checkpoint: Super Admin live Teacher records

- [x] All six tasks and the approved spec success criteria are complete.
- [x] Live reads remain limited to the five approved fields and active
  SuperAdmin access; all writes and other role/module reads remain unchanged.

### Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| A definer function bypasses table RLS | High | Keep it non-exposed, use fixed `search_path`, explicitly check active `auth.uid()`, minimize fields, restrict grants, and verify the role matrix with pgTAP. |
| UUID support changes fixture detail routing | Medium | Retain the existing integer route and add an exact UUID route; test both patterns and unknown paths. |
| Existing UI implies profile fields missing from `profiles` | Medium | Keep fixture detail rendering separate and show only the approved account fields in live mode. |
| Existing task files contain other unfinished work | Medium | Append this approved scope only; preserve all existing unchecked tasks and user changes. |

SALT-01 through SALT-06 are approved, implemented, and verified as recorded in
[`tasks/todo.md`](todo.md). Any scope beyond this Teacher read-only slice
requires separate approval.
