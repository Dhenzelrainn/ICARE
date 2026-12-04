# Spec Delta: Super Admin shadcn/ui Presentation Refresh

Status: proposed

Module id: `superadmin-portal`

Extends:

- [`SPEC-superadmin-portal.md`](SPEC-superadmin-portal.md)
- [`SPEC-superadmin-preview-pages.md`](SPEC-superadmin-preview-pages.md)
- [`CAPABILITY-MAP-frontend-react.md`](CAPABILITY-MAP-frontend-react.md)

## Objective

Refresh the presentation of every existing Super Admin page using the
project-owned shadcn/ui components where they fit, while preserving ICARE's
visual identity and every existing route, workflow, state, data boundary, and
authorization rule.

This is a presentation delta, not a second route migration. The current React
host and page implementations already cover the 12 Super Admin route views
listed below. Existing Jinja templates remain source references and are not
rewritten or removed.

The role sequence remains Super Admin, Admin, Teacher, then Student. The
Student portal is in scope for its later phase; the 170 learning-game pages stay
in the separate `learning-games` phase after it.

## Current Behavior

The exact existing Super Admin page routes are:

| Page view | Route |
| --- | --- |
| Dashboard | `/super_admin/dashboard` |
| Admin Accounts | `/super_admin/admins` |
| Register Admin preview | `/super_admin/admins/register` |
| Active Teachers | `/super_admin/teachers` |
| Archived Teachers | `/superadmin/archived_teachers` |
| Teacher detail, fixture preview | `/superadmin/view_teacher/<int:id>` |
| Teacher detail, live record | `/superadmin/view_teacher/<uuid:teacher_id>` |
| Active Students | `/super_admin/students` |
| Archived Students | `/superadmin/students/archived` |
| Student detail | `/superadmin/students/<int:sid>` |
| Archived Admins | `/superadmin/archived_admins` |
| Admin detail | `/superadmin/view_admin/<int:uid>` |
| Gamified activities | `/super_admin/gamified` |

`SPEC-superadmin-portal.md` defines the dashboard, Admin Accounts, and
registration preview behavior. `SPEC-superadmin-preview-pages.md` defines the
other nine views. Live Teacher reads are separately limited by
[`SPEC-superadmin-teacher-records.md`](SPEC-superadmin-teacher-records.md).
Those contracts remain authoritative for content, behavior, data access,
preview fixtures, and writes.

## New Behavior

- Refresh the React presentation for all 12 views using existing components in
  `frontend/src/components/ui` when a suitable primitive exists.
- Use the existing shadcn/ui Sidebar primitives for the shared React role
  sidebar only where they preserve the sidebar contract in `DESIGN.md`. The
  sidebar remains shared across roles, so this primitive conversion must not
  change its appearance, destinations, active route, permissions, dimensions,
  desktop collapse, or mobile drawer behavior.
- Keep page layouts and content specific to each existing workflow. Do not
  force every section into a card or replace educational artwork with generic
  icons.
- Map component tokens and variants to the ICARE tokens in `DESIGN.md`. The
  component library supplies structure and interaction patterns, not a new
  brand theme.
- Preserve current labels, fields, messages, states, links, forms, search,
  pagination, validation, and preview feedback. Existing controls retain their
  current behavior.
- Keep all route-to-page mappings exact. Do not add a wildcard fallback or
  change document titles, HTTP behavior, route authorization, or navigation.

## Data and Workflow Boundaries

- The Admin Accounts page keeps its existing field-limited live read and
  loading, empty, no-match, and error states.
- Dashboard sample data remains available only from the loopback fixture
  preview. Production continues to show the existing unavailable-data messages
  without fixture records or sample values.
- The registration page remains a client-only preview. It may use the existing
  barangay lookup, but must not create an account, upload a file, or send
  passwords, confirmation values, or selected-file details.
- The isolated preview retains fixtures for the nine follow-up views. In the
  regular application, Teacher records follow the separate live-read spec;
  Students and Admin details remain unavailable outside preview, and Gamified
  remains fixture-only. No other live data request is introduced.
- Existing write handlers remain unchanged and unavailable. Do not add mutation
  controls or claim that an unavailable operation succeeded.
- Keep the existing Super Admin Jinja templates and Flask handlers unchanged.

## Visual Direction

Reading this as: a technical-owner portal for a daycare management system, in
ICARE's Light Soft SaaS style, at ENERGY 2 / RHYTHM 2 / MOTION 1.

The project-root `DESIGN.md` is authoritative for colors, typography, spacing,
shared sidebar behavior, responsive layout, accessibility, and React component
usage. The Airtable reference may inform table hierarchy and restrained
dividers only; do not copy its branding, palette, typography, or overall
composition.

## Verification

Run from the repository root:

```powershell
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

During implementation:

- Add or update focused frontend tests for changed page and shared-shell
  behavior. Run ESLint on changed files and report existing unrelated full-lint
  failures without suppressing or weakening checks.
- Preserve the existing route, API, authorization, fixture-isolation, and
  deferred-write tests. No backend change is authorized by this spec.
- Use the loopback fixture preview and browser checks to cover all 12 route
  views and every visible control, including search, pagination, registration
  preview validation and Enter submission, row/detail navigation, sidebar
  collapse, and mobile drawer open/close.
- Verify keyboard order, visible focus, accessible names, console and network
  output, and no page-level horizontal overflow at 320, 768, 1024, and 1440 CSS
  pixels.

## Success Criteria

- All 12 exact Super Admin route views use the refreshed React presentation and
  continue to resolve to their existing page components and titles.
- Existing content, functional behavior, role navigation, authorization,
  route/API contracts, fixture isolation, unavailable states, and write
  responses remain unchanged.
- Suitable existing shadcn/ui primitives are used for React controls and data
  surfaces, with ICARE tokens rather than stock shadcn styling.
- The shared sidebar contract remains identical across roles, including
  accessible active-route indication, a working desktop collapse, and a
  keyboard-operable mobile drawer.
- Changed-file tests and lint pass, the frontend production build succeeds,
  and the required browser click-through and responsive checks are recorded.
- No fixture values, private fields, credentials, or new behavior are added to
  production output.

## Boundaries

### Always

- Inherit all route, data, authorization, and write boundaries from the two
  existing Super Admin specs.
- Keep the work presentation-only. Preserve the React page route map and Flask
  handlers.
- Preserve ICARE design tokens and the shared role-sidebar contract.
- Keep the existing Jinja templates as source references.
- Track this refresh separately from the older F17-F21 checklist entries.
  Do not mark those tasks complete as a side effect of this UI delta.

### Ask first

- Adding or changing routes, navigation destinations, page content, data reads,
  APIs, writes, permissions, authentication, or business rules.
- Changing the ICARE visual direction or adding visual assets.
- Adding a dependency or replacing an existing workflow instead of restyling
  its presentation.

### Never

- Show preview fixtures as live production data.
- Add controls for unavailable writes or imply they succeeded.
- Weaken Flask authorization or bypass its protected page boundary.
- Add fixture records, credentials, or private data to production assets or
  responses.
- Rewrite or remove the existing Super Admin Jinja templates.

## Out of Scope

- Admin, Teacher, and Student page presentation changes. Those remain later
  role phases in the approved order.
- The 170 learning-game pages, which remain a separate phase after the Student
  portal.
- Login UI, route migration, data access, schema changes, authentication
  changes, and any write enablement.

## Open Questions

- None. Student games remain a separate phase after the Student portal.
