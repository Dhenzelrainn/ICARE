# Spec Delta: Admin Teacher Records React Slice

Status: Approved in conversation on 2026-11-28

Module id: `admin-teacher-records`

Extends: [`SPEC-admin-portal.md`](SPEC-admin-portal.md)

Capability map: [`CAPABILITY-MAP-frontend-react.md`](CAPABILITY-MAP-frontend-react.md)

## Objective

Move the Admin active-teacher list, archived-teacher list, and teacher-detail
view to React. Flask remains responsible for authentication and authorization.
The pages use only fixed loopback-preview fixtures; they add no live teacher
read, API, or write.

## Current Behavior

- `/admin_teachers`, `/admin/archived_teachers`, and
  `/view_teacher/<int:id>` are protected Admin routes that currently return an
  unavailable response outside the local preview.
- The loopback fixture preview renders the existing Jinja templates with local
  teacher fixtures.
- `SPEC-admin-portal.md` excludes these routes from its initial React slice and
  prohibits new teacher reads and writes.

## New Behavior

Only these exact existing `GET` routes are included:

| Route | React view |
| --- | --- |
| `/admin_teachers` | Active teacher list |
| `/admin/archived_teachers` | Archived teacher list |
| `/view_teacher/<int:id>` | Read-only teacher details |

- Keep the existing paths and Flask Admin authorization checks. Do not add a
  wildcard fallback.
- In the loopback fixture preview, render the existing fixed teacher fixtures
  through React and label them as local preview data.
- Outside the fixture preview, render the existing unavailable-data message in
  React. Do not make a teacher API request or query Supabase.
- The active list may show only the fields already present in its approved
  Admin view: ID, first and last name, position, and status.
- The archived list may show ID, name, and position.
- The detail view may show only the fields already displayed by the existing
  Admin teacher template: name, username, position, status, age, birthday,
  gender, mobile, email, barangay, and street address. Never render
  `plain_password` or other credential material from a fixture.
- Search remains local to preview fixtures, trims the query, matches the
  displayed teacher name without case sensitivity, and preserves the existing
  `search` URL state and browser history behavior.
- Missing fixture data and unmatched fixture detail IDs render explicit empty
  or not-found states. Do not substitute invented records.
- Omit create, edit, archive, restore, and delete controls from these
  read-only React views. The teacher form pages and all mutation endpoints
  remain unchanged for a later migration slice; writes remain unavailable.
- Keep existing Jinja templates as references. Do not delete or rewrite them in
  this slice.

## Design Direction

Reading this as: an information-dense daycare staff-record workflow in iCare's
Light Soft SaaS style, at ENERGY 2 / RHYTHM 2 / MOTION 1.

Follow the project-root `DESIGN.md` for the shared Admin shell, colors,
typography, spacing, responsive behavior, accessibility, and implementation
boundaries. The existing React Super Admin Teachers page is a structural
reference for fixture-only records, search, table scrolling, and detail states.
Airtable's reference informs table hierarchy and dividers only; do not copy its
branding, colors, typography, or page layout.

## Success Criteria

- Each listed exact route serves the React host only after Flask permits the
  signed-in Admin; anonymous and wrong-role requests remain denied.
- Fixture-backed active, archived, detail, search, empty, and missing-detail
  states work in the loopback preview.
- Outside the preview, the React page shows an honest unavailable state without
  fixture values or teacher-data requests.
- No write controls or write requests appear in the migrated pages. Existing
  write endpoints retain their current unavailable responses.
- Other Admin routes, APIs, login/logout, and Jinja templates remain unchanged.
- The pages use the shared Admin role shell, keyboard-visible focus, semantic
  table structure, and no page-level horizontal overflow at 320, 768, 1024, and
  1440 CSS-pixel widths.
- Tests cover exact routes, authorization, fixture isolation, search/history,
  unavailable states, and absence of API/write requests.

## Commands

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Use the existing loopback fixture preview and browser checks for visual,
keyboard, network, console, and responsive verification.

## Boundaries

### Always

- Keep Flask authoritative for sessions, CSRF, route authorization, and
  protected page responses.
- Keep fixture records inside the loopback preview process.
- Keep teacher records read-only and omit all write controls.
- Preserve route paths, authorization, existing write responses, and the
  existing Jinja templates.

### Ask first

- Adding a live teacher read, API, write, or new route.
- Changing an existing route's authorization or write-response contract.
- Changing which personal fields appear on the detail view.
- Migrating teacher create/edit forms into this slice.

### Never

- Display fixture records as live system data.
- Include fixture records or credentials in production HTML, APIs, or built
  assets.
- Weaken authorization or use a catch-all React fallback.

## Approved Decisions

- The three migrated document routes return the React host with status `200`;
  unavailable teacher data is represented by the React page state. This changes
  the current document-level `503` only for these exact routes.
- Add Teacher and Edit links are omitted until the separate management-forms
  slice, so these read-only pages do not send users to an unmigrated form.
