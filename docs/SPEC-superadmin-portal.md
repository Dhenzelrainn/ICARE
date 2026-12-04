# Spec: Super Admin React First Slice

Status: approved in conversation on 2026-11-26

Module id: `superadmin-portal`

Depends on: [`react-host`](SPEC-react-host.md)

Capability map: [`CAPABILITY-MAP-frontend-react.md`](CAPABILITY-MAP-frontend-react.md)

## Objective

Migrate only the Super Admin dashboard, Admin Accounts list, and registration
preview to React while keeping Flask authoritative for sessions, authorization,
the approved Admin Accounts query, and all writes.

The exact browser routes stay unchanged:

- `GET /super_admin/dashboard`
- `GET /super_admin/admins`
- `GET /super_admin/admins/register`

Other Super Admin routes keep their current handlers and unavailable behavior
unless a separate approved spec defines an exception. Live Teacher records are
defined only by [`SPEC-superadmin-teacher-records.md`](SPEC-superadmin-teacher-records.md);
this module's initial route and API scope is unchanged. This module does not
enable account creation, archive, restore, edit, delete, password reset, or any
other write.

## Visual direction

Reading this as: a staff-facing technical-owner portal in iCare's light soft
SaaS style, dial ENERGY 2 / RHYTHM 2 / MOTION 1.

- Keep the existing iCare logo, color tokens, system type stack, spacing scale,
  sidebar width, active-route treatment, and responsive drawer behavior.
- Use the sidebar and table hierarchy already defined in project `DESIGN.md`.
- Keep the information-dense Admin Accounts table in a bounded, keyboard-
  scrollable region on narrow viewports. Airtable's reference is structural
  only: its readable hierarchy, hairline table dividers, and consistent form
  controls inform scanning, not iCare branding.
- Use Lucide icons only where they identify a real navigation item, status, or
  action. Pair them with visible text. The shared icon family keeps migrated
  sidebars consistent; it does not replace the iCare wordmark or labels.
- Use Recharts only for the existing local-preview dashboard charts. The
  charts have no production data source in this module.
- Use brief control feedback only; no decorative motion.

## Admin Accounts API contract

### Request

`GET /api/superadmin/admins?search=<optional>&page=<optional>`

- SuperAdmin-only through the central Flask authorization matrix.
- Use the signed-in user's scoped Supabase client and access token.
- Trim `search` using the existing behavior. Reject a trimmed value longer than
  100 characters with status `400`; do not truncate it or query the provider.
- Parse `page` as an integer, default to `1`, clamp values below `1` to `1`,
  and retain the current safe upper bound for offset calculation.
- Query non-archived profiles with role `Admin` and status `active` or
  `inactive`, ordered by `created_at` descending, with the existing stable
  secondary ordering.
- Fetch at most 101 rows to detect another page. Return at most 100 rows.

### Success

Status `200`, JSON:

```json
{
  "data": [
    {
      "id": "string",
      "username": "string",
      "role": "Admin",
      "status": "active",
      "created_at": "string"
    }
  ],
  "pagination": {
    "page": 1,
    "pageSize": 100,
    "hasPrevious": false,
    "hasNext": false
  },
  "search": ""
}
```

Each `data` row contains exactly `id`, `username`, `role`, `status`, and
`created_at`. `search` is the trimmed query or an empty string. The API does not
return a total count because the existing query contract only fetches one
sentinel row to determine `hasNext`.

### Errors

Use the existing JSON error convention, `{"error": "<message>"}`:

- `401`: `Authentication required.` from the authorization gate.
- `403`: `Unauthorized.` from the authorization gate.
- `400`: `Search usernames with 100 characters or fewer.`
- `503`: `Admin accounts are unavailable.` for provider/query/shape failures.

Do not include provider messages, tokens, or other profile fields in an error
or response.

## Screen behavior

### Dashboard

- Preserve the existing dashboard sections and local filtering behavior.
- Show clearly labeled sample metrics, charts, activities, class counts, and
  scores only when the loopback fixture-preview process supplies preview data.
- Production shows the existing unavailable-data messages, with no sample
  numbers, sample names, or fixture objects in its HTML or built assets.
- The local preview HTML may contain a JSON data block for React to read. Only
  the fixture-preview process may render that block.
- The existing Notifications disclosure is the in-app feed for committed
  Settings audit-retention changes. It is scoped to the active Super Admin
  profile, loads its first page when opened, shows the unread count, and marks
  alerts read only on explicit action. Later pages load only when requested.
  Keep this feed separate from Announcements and external delivery. See
  [`SPEC-settings-notifications.md`](SPEC-settings-notifications.md) for the
  preference, API, and retention-fan-out contract.

### Admin Accounts

- Load the list from the API with visible loading, empty, no-search-match, and
  error states.
- Preserve case-insensitive username search, clear-search behavior, and
  100-row pagination.
- Keep each row read-only. Do not render action buttons that suggest editing,
  viewing private details, resetting passwords, or changing account state.
- Keep an accessible table caption, named scroll region, visible scroll hint,
  and keyboard horizontal scrolling.
- Registration links continue to the existing registration route.

### Registration preview

- Preserve the existing five-step preview workflow, visible field labels,
  client-side validation, review screen, local barangay lookup, and local photo
  selection behavior.
- Use the existing protected `GET /superadmin/api/barangays` lookup; do not add
  another data API.
- Passwords, confirmation values, and selected file contents/names stay in the
  browser and are never sent in a request, URL, or navigation state.
- Submitting by button or Enter only validates and displays preview feedback.
  It does not send a request, create an account, upload a file, or claim a
  successful registration.
- The existing registration write endpoint remains unavailable.

## Boundaries

### Always

- Keep the three existing page URLs and their Flask authorization checks.
- Keep the Admin Accounts API limited to the query and fields in this spec.
- Keep dashboard fixture data in the loopback-only preview response.
- Keep all writes unavailable, including `/super_admin/admins/add`.
- Keep other Super Admin routes and their current unavailable responses unless
  a separate approved spec defines a narrow exception. The live Teacher
  exception is limited to the routes and fields in
  [`SPEC-superadmin-teacher-records.md`](SPEC-superadmin-teacher-records.md).
- Keep fixture data, passwords, selected files, and Supabase credentials out of
  the production bundle and responses.

### Out of scope

- Teacher reads beyond the allowlist in
  [`SPEC-superadmin-teacher-records.md`](SPEC-superadmin-teacher-records.md);
  student, child, family, attendance, activity, or game data.
- Additional page routes within this initial module. Separate approved specs
  define any later route exceptions.
- Any account, archive, restore, edit, delete, password-reset, upload, or
  game-score write.
- Changing authentication, CSRF, sessions, RLS, database schema, or role
  permissions.

## Verification

- Test the API success envelope, exact row keys, filtering, search length
  boundaries, page size, pagination, and provider failures.
- Test anonymous `401`, wrong-role `403`, SuperAdmin access, and no provider
  calls for denied requests.
- Verify known routes outside the three-page slice and all deferred writes keep
  their current status and behavior.
- Verify production HTML/assets do not contain dashboard fixture values.
- In the browser, submit registration with both the preview button and Enter;
  confirm no request or URL/history entry contains password or file data.
- Check keyboard operation, focus, accessibility tree, console/network output,
  and layouts at 320, 768, 1024, and 1440 CSS pixels.
