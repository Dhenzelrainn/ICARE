# Spec: Admin React Portal, Initial Slice

Status: Approved in conversation on 2026-11-27

Module id: `admin-portal`

Depends on: [`react-host`](SPEC-react-host.md)

Capability map: [`CAPABILITY-MAP-frontend-react.md`](CAPABILITY-MAP-frontend-react.md)

## Objective

Migrate the first approved Admin pages to React while Flask remains authoritative
for route authorization, Supabase access, daycare scoping, and all unavailable
operations. The React pages may use only the existing approved Admin reads
listed here. New JSON endpoints expose no fields beyond those reads.

This is an initial slice, not a migration of every Admin route. Unlisted Admin
routes and their current Jinja responses remain unchanged.

## Design direction

Reading this as: a daycare staff work portal for municipal Admin users, in
iCare's light soft SaaS style, at ENERGY 2 / RHYTHM 2 / MOTION 1.

- Follow the full sidebar, color, typography, density, spacing, state, and
  responsive contract in the project-root `DESIGN.md`.
- The Admin sidebar uses the same shell treatment as the other migrated roles
  and contains only its existing destinations. Place the account-profile link
  on the right side of the Admin Dashboard heading, matching the account
  placement in the Super Admin dashboard. Link it to `/admin/profile`; do not
  add it to the sidebar. Keep the profile route protected and exact, and
  preserve the Logout form. Existing destinations outside this slice remain
  real Flask pages.
- The profile view groups the three approved identity fields in a bounded
  definition list. Its existing surface separates those values from the page
  canvas without implying an edit workflow.
- Keep student records compact and scannable. Airtable's reference informs only
  table hierarchy, hairline dividers, and form-control consistency; do not copy
  its branding, colors, type, or page layout.
- Use the existing system font stack, design tokens, and Lucide role-navigation
  icons. Use no new imagery or decorative metrics.
- Keep motion to brief interaction feedback and honor reduced-motion settings.

## React document routes

Only these existing exact GET routes return the React document in this slice:

| Route | React view | Existing behavior represented |
| --- | --- | --- |
| `/admin_dashboard` | Dashboard unavailable state | Dashboard counts remain unavailable. Do not add sample metrics or quick actions that imply working data. |
| `/admin_activities` | Activity empty state | The existing page has no activity records and makes no data request. |
| `/admin/profile` | Self-profile | Show only the currently authenticated Admin's username, role, and existing Active status label. |
| `/admin_students` | Student directory | Use the approved daycare-scoped student read and preserve the existing `search` query behavior. |
| `/view_admin_student/<uuid:id>` | Student detail | Show the same approved canonical student fields as the existing detail view. |
| `/view_student/<uuid:id>` | Student detail compatibility route | Preserve this existing Admin route and render the same React detail view. |

Do not add a wildcard fallback. Other Admin pages, including teacher and student
account lists, archive pages, enrollment, reports, edit forms, and write forms,
remain on their current Flask/Jinja handlers. Do not change their status codes,
authorization, content, or writes in this slice.

## JSON API contracts

All endpoints are GET-only, classified individually in Flask's central
authorization matrix, and Admin-only. Use the signed-in user's scoped Supabase
client and access token. The server derives daycare scope from the
revalidated `current_user`; a request parameter never selects a daycare.

Successful responses use the existing `{ "data": ... }` envelope. Errors use
`{ "error": "..." }` and do not expose provider messages, credentials, or
unapproved profile or student fields.

### Admin self-profile

`GET /api/admin/profile`

Success, status `200`:

```json
{
  "data": {
    "username": "admin.one",
    "role": "Admin",
    "status": "Active"
  }
}
```

The values come from the authenticated identity. `status` preserves the current
profile page's label; it is not a new profile-table read. Do not return email,
contact details, birth date, address, profile image, or another user's data.

### Student directory

`GET /api/admin/students?search=<optional>`

Success, status `200`:

```json
{
  "data": [
    {
      "id": "uuid",
      "first_name": "Ava",
      "last_name": "Reyes",
      "created_at": "2026-10-01T08:30:00+00:00"
    }
  ],
  "search": "ava"
}
```

- Select only `id`, `first_name`, `last_name`, and `created_at` from the
  canonical `students` table, ordered by `last_name`, `first_name`, then `id`.
- Keep the existing daycare filter and user-scoped client.
- Trim `search` and preserve the existing case-insensitive substring match
  against the combined first and last name.
- Return all matching rows, as the current route does. Do not invent a count,
  pagination contract, active/graduated state, section, or archive state.
- Do not return `daycare_id`, `profile_id`, family information, or any fields
  outside the current select list.

### Student detail

`GET /api/admin/students/<uuid:student_id>`

Success, status `200`:

```json
{
  "data": {
    "id": "uuid",
    "first_name": "Ava",
    "last_name": "Reyes",
    "created_at": "2026-10-01T08:30:00+00:00"
  }
}
```

Use the same four-field allowlist and daycare scope as the directory. A missing
or out-of-daycare record returns `404`; do not reveal whether an out-of-scope
record exists.

### API errors

- `401`: `Authentication required.` from the authorization gate.
- `403`: `Unauthorized.` from the authorization gate.
- `404`: `Student record not found.` for a missing or out-of-daycare detail.
- `503`: generic unavailable message for a scoped-client, provider, or response
  shape failure. Never return the underlying provider message.

## Data states and interactions

- Student directory: accessible loading, populated, no-record, no-search-match,
  and unavailable states. The search field keeps its visible label and submits
  the query through the existing URL state. Clearing search returns to
  `/admin_students`.
- Student detail: loading, record, not-found, and unavailable states. The Back
  link returns to the existing student directory.
- Self-profile: loading and unavailable states, then only the three approved
  identity fields. Do not show an edit action because the current page has none.
- Dashboard: preserve the current unavailable message and do not display counts
  or fixture values.
- Activities: preserve the existing honest empty state. Do not add an API or
  fake activity row.
- Keep all existing writes deferred. No account, archive, restore, student,
  teacher, enrollment, report, upload, attendance, or score mutation is added.

## Route and response boundary

- Existing protected Admin document routes remain the Flask authorization
  boundary. New API endpoints use the same trusted Admin role and fail closed
  for anonymous and wrong-role users.
- Keep `/login`, `/logout`, all `/api/` routes outside the page host fallback,
  and all unlisted existing pages on their current handlers.
- Data views load through the new JSON endpoints, not fixture values embedded
  in production HTML or the frontend bundle.
- Approved on 2026-11-27: React-host document requests for the list, detail,
  and profile return the host. The JSON endpoints carry the list/detail `503`
  or `404` states; do not add a duplicate server-side preflight read.
- Keep the dashboard's existing unavailable response and `503` status while
  rendering its React-host state.

## Out of scope

- New reads for teacher, family, enrollment, activity, report, student-account,
  attendance, section, batch, or schedule data.
- Dashboard counts, analytics, or sample data outside the loopback fixture
  preview.
- Account and student edits, enrollment operations, teacher or student
  management writes, archive/restore/delete, reports, uploads, and attendance
  writes. The separately approved Teacher, Section, and Batch workflows remain
  tracked independently.
- Changing authentication, session storage, CSRF, role permissions, RLS,
  database schema, data relationships, or business rules.
- Migrating Admin routes not listed in this spec.

## Approved follow-up: unavailable Admin views

The React-only migration of Student Accounts, Enrollment, and Reports is scoped
in [`SPEC-admin-unavailable-pages.md`](SPEC-admin-unavailable-pages.md). That
follow-up supersedes only the initial route-host boundary above for its four
exact GET routes. Authorization, the existing `503` status and unavailable
messages, data-access boundaries, and deferred writes remain unchanged.

## Verification

- Test each document route as anonymous, Admin, and wrong-role identities.
  Verify exact-route matching and unchanged behavior for unlisted Admin routes,
  APIs, login/logout, and deferred writes.
- Test each API's success envelope, exact keys, Admin-only access, no provider
  call when denied, scoped-client token use, generic failure response, and
  field allowlist.
- Test directory search trimming, case-insensitive matching, stable ordering,
  empty results, and rows beyond the existing 500-row query batch.
- Test detail isolation, missing records, and out-of-daycare IDs.
- Test the profile response contains only `username`, `role`, and `status`.
- Use only isolated fixtures in the loopback preview. Verify no fixture values
  enter production HTML, APIs, or built assets.
- Run focused Flask tests, the full Python suite, frontend tests, lint, and
  production build.
- Browser-check every link and control, keyboard focus and operation, API
  network responses, console output, and 320, 768, 1024, and 1440 CSS pixel
  widths. Verify the approved route/API status split and record the exact
  click-through.

### ADM-07 verification record (2026-11-28)

- The frontend suite passes all 92 tests. ESLint passes for the changed
  frontend files. The production build succeeds; Vite reports that existing
  `/static/css/...` references are resolved at runtime because those Flask
  stylesheets are not build inputs. The full frontend lint remains blocked by
  15 errors in untouched shared UI and hook files, as recorded under ADM-06.
- `python -m unittest tests.test_role_reads` passes all 38 tests. Full Python
  discovery ran 200 tests: 199 passed, and the unrelated
  `test_login_stylesheet_has_responsive_layout_and_accessible_focus` assertion
  failed because its expected Login blend-mode value differs from the current
  stylesheet.
- In the isolated browser there was no signed-in session. The list and detail
  APIs returned the expected `401`, and both pages showed their unavailable
  state; authenticated populated data could not be browser-verified. Search
  submission trimmed the query into the URL, Back returned to the prior list
  URL, the canonical detail route rendered, and its Back to students link
  returned to the list. The compatibility route is covered by route tests but
  was not directly opened in the browser. The no-match Clear search control was
  not browser-clicked because the unauthenticated API response prevents that
  state from rendering.
- The directory had no horizontal overflow at 320, 768, 1024, or 1440 CSS
  pixels; detail had no overflow at 320. The mobile drawer opened, closed with
  Escape, and returned focus to its trigger. The browser reported the expected
  unauthenticated API `401`; no successful authenticated response was observed.

### ADM-08 verification record (2026-11-28)

- Added one Admin student record to the loopback fixture preview. Its in-memory
  list and detail handlers return only `id`, `first_name`, `last_name`, and
  `created_at`; the list trims and case-folds search, and detail returns the
  existing safe `404` for a missing fixture.
- Five focused preview tests pass. They cover list filtering and exact response
  fields, detail and not-found responses, anonymous `401`, wrong-role `403`,
  Admin-only document routes, GET-only API methods, no fixture values in the
  React host HTML, and the original application API handlers returning their
  generic `503` in the test environment. The seven preview-page tests pass,
  including loopback-only server binding. All 38 Admin role-read tests pass.
- All 92 frontend tests pass. ESLint passes on the changed frontend files, and
  the production build succeeds. Vite reports the existing Flask stylesheet
  paths are resolved at runtime. A scan of the built HTML and assets found
  neither the fixture ID nor `Ava Reyes`. `.env` is unchanged.
- Full Python discovery ran 205 tests: 204 passed and the unrelated
  `test_login_stylesheet_has_responsive_layout_and_accessible_focus` assertion
  failed because its expected blend-mode list differs from the current Login
  stylesheet.
- Browser checks used Vite on `127.0.0.1:5173` and the fixture Flask server on
  `127.0.0.1:8766`; port `8765` was already occupied. In the authenticated
  preview, the populated list, trimmed search,
  no-match state, Clear search, both detail routes, and missing-record state
  worked. List and detail API calls returned `200`; the missing detail returned
  `404`. No console errors or warnings were observed. Both views had no
  document-level horizontal overflow at 320, 768, 1024, or 1440 CSS pixels. The
  table scrolls inside its bounded region below 1440px; at 320px its region is
  286px wide and its table is 832px wide. Search controls, detail links, and
  the detail return link measured 44px high. ArrowRight scrolled the focused
  table, and the mobile drawer closed with Escape and returned focus to its
  trigger. Existing design-token contrast was checked for the slice: the lowest
  text ratio is 5.68:1 for muted text on the page canvas; body, heading, link,
  and button combinations range from 9.31:1 to 12.61:1.
