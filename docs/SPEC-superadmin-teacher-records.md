# Spec Delta: Live Super Admin Teacher Records

Status: approved and implemented on 2026-12-01; dedicated-schema amendment
approved later the same day. SALT-06 integrated local verification is complete;
results are recorded in `tasks/plan.md` and `tasks/todo.md`.

Module id: `superadmin-teacher-records`

Extends: [`SPEC-superadmin-preview-pages.md`](SPEC-superadmin-preview-pages.md)

Capability map: [`CAPABILITY-MAP-frontend-react.md`](CAPABILITY-MAP-frontend-react.md)

## Objective

Replace fixture-only Super Admin teacher records with protected, read-only live
records from the existing `public.profiles` data. Use only fields already
available in the approved schema. Keep Flask authoritative for authentication,
authorization, and database access.

## Current Behavior

The isolated fixture-preview process renders the existing local Teacher
fixtures, including numeric detail IDs. The regular application now reads live
Teacher profile records through the protected API below. The approved profile
fields available for a Teacher are `id`, `username`, `role`, `status`, and
`created_at`. Names, email, phone, address, and other personal fields are not in
this data model.

## New Behavior

### Page routes

Keep these existing GET destinations and Super Admin authorization:

- `/super_admin/teachers`
- `/superadmin/archived_teachers`
- `/superadmin/view_teacher/<teacher_id>`

The detail path accepts UUIDs for live records and numeric fixture IDs only in
the isolated local preview. No wildcard page fallback is added.

The regular application uses live data. The separate loopback fixture-preview
process keeps its existing sample records and continues to label them as
preview-only. Fixture data must not enter production HTML, API responses, or
built assets.

### Teacher records API

#### List request

`GET /api/superadmin/teachers?view=<active|archived>&search=<optional>&page=<optional>`

- SuperAdmin-only through the central Flask authorization matrix.
- Use the signed-in user's scoped Supabase client and access token.
- `view` defaults to `active`. The active view includes Teacher profiles whose
  status is `active` or `inactive`; the archived view includes only status
  `archived`. Reject other values with status `400`.
- Trim `search`. Reject a trimmed value longer than 100 characters with status
  `400`; do not truncate it or call the provider.
- Search case-insensitively by username or the UUID's text representation.
- Parse `page` as an integer, default to `1`, clamp values below `1` to `1`,
  and bound offset calculation to a safe integer range.
- Order by `created_at` descending, then `id` ascending. Fetch at most 101 rows
  to detect another page and return at most 100.

#### List success

Status `200`, JSON:

```json
{
  "data": [
    {
      "id": "uuid",
      "username": "string",
      "role": "Teacher",
      "status": "active",
      "created_at": "timestamp"
    }
  ],
  "pagination": {
    "page": 1,
    "pageSize": 100,
    "hasPrevious": false,
    "hasNext": false
  },
  "search": "",
  "view": "active"
}
```

Each row contains exactly `id`, `username`, `role`, `status`, and `created_at`.
Do not return a total count.

### Teacher detail API

`GET /api/superadmin/teachers/<uuid:teacher_id>`

- SuperAdmin-only through the central Flask authorization matrix.
- Return one Teacher profile with the same exact field allowlist as the list.
- A missing ID or a profile that is not a Teacher returns `404`.
- Do not reveal provider errors or other profile fields.

### Database boundary

- Add read-only database functions only. Keep table definitions, table grants,
  RLS policies, existing role permissions, and write behavior unchanged.
- Place the `SECURITY DEFINER` query functions in a dedicated, non-exposed
  `superadmin_private` schema. Do not grant `authenticated` usage on the shared
  `private` schema; its access is intentionally restricted because it contains
  existing policy helpers.
- The private query functions must use a fixed empty `search_path`, check first
  that `auth.uid()` belongs to an active `SuperAdmin` profile, and return no rows
  to other callers before validating list arguments. Return only the allowlisted
  Teacher fields.
- Expose only the required RPC entry points in the currently exposed `public`
  schema as `SECURITY INVOKER` wrappers. Revoke default/public execution and
  grant execution only to `authenticated`; grant `superadmin_private` usage and
  only the function execution required by those wrappers.
- The application calls these RPCs through the signed-in user's scoped client.
  Never use a service-role key for these reads.

### Screen behavior

- The active and archived lists show only fields supported by the profile
  schema. Do not render placeholder name, email, mobile, or address columns.
- Show ID, username, registration date, and status where that view requires it.
  Search and pagination operate on the live API result and preserve the existing
  `search` query behavior.
- Do not show a total-record count for live lists. The API uses one sentinel row
  to detect another page and does not calculate a total.
- The detail page uses the username as the available identity label and shows
  ID, username, role, status, and registration date. Do not imply that missing
  personal details exist.
- Keep all three data states: loading, empty, and error/unavailable. Keep every
  page read-only and do not add archive, restore, delete, or edit controls.
- Preserve the local fixture preview presentation and its preview label.

## Errors

Use the existing JSON error convention, `{"error": "<message>"}`:

- `401`: `Authentication required.` from the authorization gate.
- `403`: `Unauthorized.` from the authorization gate.
- `400`: invalid list view or a search value longer than 100 characters.
- `404`: Teacher record not found.
- `503`: `Teacher records are unavailable.` or `Teacher details are unavailable.`
  for provider, query, or response-shape failures.

Do not include provider messages, access tokens, or unapproved profile fields in
responses or logs.

## Visual Direction

Reading this as: a staff-facing record-management screen in iCare's Light Soft
SaaS style, with ENERGY 2 / RHYTHM 2 / MOTION 1.

The project-root `DESIGN.md` is authoritative for ICARE colors, type, spacing,
sidebar, responsive behavior, and accessibility. The Airtable reference informs
only readable table hierarchy and restrained dividers; do not copy its brand,
colors, typography, or layout.

## Success Criteria

- The existing active, archived, and detail routes display live Teacher profile
  data in the regular application, after the Super Admin authorization gate.
- The isolated fixture-preview process continues to display only labeled
  preview data.
- List and detail API responses contain only the five approved profile fields.
- Search, archived status selection, stable ordering, 100-row pagination, and
  missing-detail behavior are covered by tests.
- Anonymous and wrong-role requests are denied before any provider call.
- Database functions independently require an active Super Admin and return no
  data to other users.
- The migration adds no table, column, RLS policy, table grant, or write path.
- Loading, empty, error, and unavailable states remain understandable and
  accessible. The screens follow `DESIGN.md` and reflow without page-level
  horizontal overflow at 320, 768, 1024, and 1440 CSS pixels.
- Existing Jinja templates and unrelated routes, APIs, and writes are unchanged.

## Commands

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Use the local Supabase stack for migration and database-function verification.
Do not apply the migration to a remote project as part of this work.

## Boundaries

### Always

- Keep authentication, sessions, authorization, and database access in Flask.
- Use the signed-in user's scoped Supabase client.
- Keep live data to `id`, `username`, `role`, `status`, and `created_at`.
- Keep all writes unavailable and retain the fixture preview as a separate mode.

### Ask first

- Adding personal/contact fields, profile joins, new filters, or new destinations.
- Changing table definitions, table grants, RLS, role permissions, or writes.
- Applying migrations to a remote Supabase project.

### Never

- Use service-role credentials for browser or Super Admin page reads.
- Treat preview fixtures as live data.
- Expose fields outside the allowlist or leak provider details.
- Add edit, archive, restore, or delete behavior.

## Out of Scope

- Teacher personal, contact, and address data that is not present in the approved
  schema.
- Student records and Admin detail pages, which have separate capability
  modules and specs.
