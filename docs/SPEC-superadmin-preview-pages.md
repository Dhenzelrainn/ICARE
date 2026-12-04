# Spec Delta: Super Admin Fixture-Only React Pages

Status: approved in conversation on 2026-11-26; Teacher live-read behavior is
superseded only by [`SPEC-superadmin-teacher-records.md`](SPEC-superadmin-teacher-records.md).

Module id: `superadmin-portal`

Extends: [`SPEC-superadmin-portal.md`](SPEC-superadmin-portal.md)

Capability map: [`CAPABILITY-MAP-frontend-react.md`](CAPABILITY-MAP-frontend-react.md)

## Objective

Replace the unavailable Super Admin page responses with the existing React host
for the nine approved GET pages below. Keep Flask authoritative for
authentication and authorization. The isolated local preview continues to use
fixed fixtures. In the regular application, the three Teacher routes use the
separate live-read contract in
[`SPEC-superadmin-teacher-records.md`](SPEC-superadmin-teacher-records.md);
other pages remain unavailable outside preview. Do not enable other reads or
writes.

Implementation proceeds in these approved slices:

1. Teachers list, archived list, and detail (implemented; regular-app live
   behavior is defined by the Teacher records spec)
2. Students list, archived list, and detail
3. Admin detail and archived list
4. Gamified page

The implementation order remains Teachers, then Students, then Admin details.

## Current Behavior

Before this React migration, the routes below returned `503` from their Flask
handlers. Their existing Jinja templates remain in the repository as references
for page content and destinations. The initial Super Admin portal spec's
unavailable behavior is superseded only for the routes listed here, subject to
the later Teacher live-read delta.

## New Behavior

Only these exact existing `GET` routes serve the React document:

| Slice | Route |
| --- | --- |
| Teachers | `/super_admin/teachers` |
| Teachers | `/superadmin/archived_teachers` |
| Teachers fixture preview | `/superadmin/view_teacher/<int:id>` |
| Teachers live detail | `/superadmin/view_teacher/<uuid:teacher_id>` |
| Students | `/super_admin/students` |
| Students | `/superadmin/students/archived` |
| Students | `/superadmin/students/<int:sid>` |
| Admins | `/superadmin/archived_admins` |
| Admins | `/superadmin/view_admin/<int:uid>` |
| Gamified | `/super_admin/gamified` |

- Keep the existing paths, methods, SuperAdmin authorization checks, and page
  destinations. Do not add a wildcard React fallback.
- In the local fixture-preview process, render clearly labeled preview data for
  these pages, including the existing numeric Teacher details. Keep fixture
  injection in the preview process; production HTML, API responses, and built
  assets must contain no fixture records.
- In the regular application, Teacher list and UUID detail reads follow
  [`SPEC-superadmin-teacher-records.md`](SPEC-superadmin-teacher-records.md).
  Other pages show an honest unavailable-data state and do not query Supabase
  or imply that sample data is live.
- Keep all write handlers unchanged and unavailable, including teacher
  archive/restore/delete actions. Migrated pages do not submit write requests.
- Keep the existing Jinja templates and their behavior available as source
  references; do not delete or rewrite them as part of this migration.

### Teachers slice

- The isolated preview retains its existing fixture fields, local search, and
  numeric detail IDs, including fixture-only personal, contact, and address
  details. It makes no network request.
- The regular application uses only the five live fields, routes, and behavior
  specified in
  [`SPEC-superadmin-teacher-records.md`](SPEC-superadmin-teacher-records.md);
  it does not render the fixture-only personal or contact fields.
- Do not render archive, restore, or delete controls.
- Mark fixture content as preview-only.

## Visual Direction

Reading this as: a staff-facing record-management screen in iCare's Light Soft
SaaS style, with ENERGY 2 / RHYTHM 2 / MOTION 1.

The project-root `DESIGN.md` remains authoritative for colors, type, spacing,
sidebar, accessibility, and responsive behavior. Airtable's design reference
was consulted for readable table hierarchy and restrained dividers only; do not
copy its brand, palette, or typography.

## Success Criteria

- Each listed exact GET route is served by the React host only after the
  existing Flask authorization gate allows it.
- Teacher fixture preview remains isolated; regular-app Teacher pages use only
  the live API in their spec. Other migrated pages remain fixture-preview-only
  or unavailable.
- No migrated page sends a write request. Only the approved Teacher pages make
  live Teacher API requests.
- Production pages contain no fixture values; non-Teacher preview-only pages
  show unavailable states outside the local preview.
- Existing write endpoints still return their current unavailable response.
- Other routes, APIs, login/logout behavior, and Jinja templates are unchanged.
- The pages follow `DESIGN.md`, use semantic controls and visible focus, and
  reflow at 320, 768, 1024, and 1440 CSS pixels without page-level horizontal
  overflow.
- Tests cover exact route matching, authorization, fixture isolation, the
  approved Teacher API boundary, and unchanged deferred-write behavior.

## Commands

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Use the existing fixture-preview server and browser checks for visual and
interaction verification at the four project breakpoints.

## Boundaries

### Always

- Keep Flask authoritative for sessions, CSRF, authorization, and protected
  page responses.
- Keep sample records confined to the loopback fixture-preview process.
- Keep every write unavailable and omit write controls from these React pages.
- Preserve existing Jinja templates and every route outside the table above.

### Ask first

- Adding any operational data read, API, write, route, or navigation
  destination.
- Changing authentication, role permissions, database behavior, or the
  existing write-response contract.
- Changing the iCare visual direction or adding profile imagery.

### Never

- Display fixture records as live data.
- Put fixture records, private profile fields, or secrets in production assets,
  responses, or logs.
- Weaken the authorization matrix or use a catch-all page fallback.

## Out of Scope

- Re-enabling Super Admin operational reads or changing role data permissions.
- Archive, restore, delete, edit, account, upload, attendance, report, or score
  writes.
- Removing or rewriting the existing Jinja templates.
