# Capability Map: iCare React Frontend Migration

Status: approved in conversation on 2026-11-26

## Scope

Migrate the existing Flask/Jinja frontend to React and Vite incrementally.
Flask remains responsible for authentication, sessions, authorization, data,
and business rules. Preserve existing routes, role names, redirects, form
contracts, and unavailable-write behavior.

The first user-facing increment is the Super Admin dashboard, Admin Accounts
list, and registration preview. Admin Accounts was the only live read in that
initial slice. A separately approved `superadmin-teacher-records` follow-up adds
a protected, read-only Teacher records exception; its exact routes, API, and
five-field allowlist are defined in
[`SPEC-superadmin-teacher-records.md`](SPEC-superadmin-teacher-records.md).
Dashboard sample values stay local-preview-only, and registration creates no
account or uploaded file.

The approved Super Admin follow-up migrates nine existing unavailable GET pages
to React. Their fixture-preview behavior remains local-only. The regular-app
Teacher routes are now governed by the separate live Teacher records spec; the
remaining preview pages add no live data reads or writes. Details are in
[`SPEC-superadmin-preview-pages.md`](SPEC-superadmin-preview-pages.md).

The separately approved Announcements feature in
[`SPEC-announcements.md`](SPEC-announcements.md) is a narrow, live-data exception
to the original host boundary. It adds only the protected
`/super_admin/announcements` and `/announcements` React documents and the
announcement APIs defined in that spec. It does not add a SPA fallback or
authorize other live reads or writes.

## Modules

| Module id | Responsibility | Depends on |
| --- | --- | --- |
| `react-host` | React/Vite production build and development proxy, Flask serving boundary, protected page fallback, shared API client, and shared React role shell using Lucide icons | None |
| `superadmin-portal` | The initial three Super Admin screens, field-limited Admin Accounts read API, and approved fixture-only follow-up pages; live Teacher reads are a separate module | `react-host` |
| `superadmin-teacher-records` | Protected live Teacher lists and read-only details, limited to the five approved profile fields; numeric fixture details and local preview behavior remain isolated | `superadmin-portal` |
| `auth-ui` | React login presentation while preserving Flask login/logout routes, CSRF, server-side sessions, and role redirects | `react-host` |
| `admin-portal` | Initial Admin React pages and the protected, field-limited reads approved in [`SPEC-admin-portal.md`](SPEC-admin-portal.md); deferred writes stay unavailable | `react-host` |
| `admin-teacher-records` | Admin active and archived teacher lists and read-only teacher details; fixture data stays local to preview | `admin-portal` |
| `admin-enrollment` | Admin enrollment list and detail views; unsupported reads and all writes stay unavailable | `admin-portal` |
| `admin-reports` | Admin report views; report data, attachments, and writes stay unavailable | `admin-portal` |
| `admin-student-lifecycle` | Student-account, archived-student, and graduated-student views; unsupported reads and writes stay unavailable | `admin-portal` |
| `admin-management-forms` | Remaining Admin profile, teacher, student-account, enrollment, and report form pages; existing write restrictions stay in force | `admin-portal` |
| `teacher-portal` | Teacher pages, using only approved assignment-scoped and available reads; deferred writes stay unavailable | `react-host` |
| `student-portal` | Student hub and linked-profile views, limited to the signed-in Student's own record when available | `react-host` |
| `learning-games` | The ten public game categories and 170 pages, preserving game mechanics and local progress without enabling score persistence | `react-host` |
| `migration-verification` | Cross-role route and API regression, browser and responsive checks, and README handoff | All preceding modules |

## Build order

`react-host` → `superadmin-portal` → `auth-ui` → `admin-portal` →
`admin-teacher-records` → `admin-enrollment` → `admin-reports` →
`admin-student-lifecycle` → `admin-management-forms` → `teacher-portal` →
`student-portal` → `learning-games` → `migration-verification`

`superadmin-teacher-records` is a separately approved follow-up to
`superadmin-portal`; it does not widen the other Super Admin modules.

The remaining Admin page families and their incremental build order were
approved in conversation on 2026-11-28. Detailed specs remain individually
gated before implementation.

The initial Admin page and JSON API boundaries are approved in
[`SPEC-admin-portal.md`](SPEC-admin-portal.md). This approval does not expand
the existing Admin reads or authorize deferred writes.

The React-only migration of the existing unavailable Student Accounts,
Enrollment, and Reports views is separately approved in
[`SPEC-admin-unavailable-pages.md`](SPEC-admin-unavailable-pages.md). It keeps
the existing `503` behavior and adds no reads, schema, or writes.

## Shared boundaries

- Keep the roles `SuperAdmin`, `Admin`, `Teacher`, and `Student`. Parent/User
  means the existing `Student` role.
- React page fallback must not catch `/api/`, `/superadmin/api/`, `/login`, or
  `/logout`. Flask authorization remains the gate for every protected page and
  data request.
- Do not add operational reads beyond separately approved contracts. Pages
  whose handlers return `503` stay unavailable outside the local fixture
  preview.
- Do not enable account, attendance, report, archive, restore, or score writes
  as part of the frontend migration. The separately approved Teacher, Section,
  and Batch feature remains a distinct follow-up.
- Preserve the existing Jinja game routes while migrating them. Local game
  progress remains local; `/save_score` stays deferred and returns `503`.
- Use the iCare design system as the visual source of truth. All migrated role
  sidebars use the same Lucide icon family and existing navigation destinations.
  Legacy Jinja sidebars retain their current icon family until their role module
  is migrated.
- Announcements may add only the navigation destinations and role-scoped reads
  approved by [`SPEC-announcements.md`](SPEC-announcements.md).
- Keep the un-routed `templates/profile.html` un-routed.
