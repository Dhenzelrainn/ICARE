# Spec Delta: Super Admin Operational Notifications V1

Status: implemented and locally verified on 2026-12-03
Module id: `settings-notifications`  
Parent capability map: [`CAPABILITY-MAP-superadmin-settings.md`](CAPABILITY-MAP-superadmin-settings.md)  
Related specs: [`SPEC-settings-platform.md`](SPEC-settings-platform.md), [`SPEC-settings-audit.md`](SPEC-settings-audit.md), [`SPEC-superadmin-portal.md`](SPEC-superadmin-portal.md)

This approved delta activates the Notifications category for Super Admin
operational alerts. It does not change the approved Announcements workflow or
add external delivery providers. The capability map and Dashboard specification
record the shipped local behavior.

## Objective

The V1 gives active Super Admins in-app alerts for the supported iCare
operational event, with a preference to control future delivery. Notifications
is a real Settings destination; unsupported event types remain “Coming soon”.

The reference image informs grouping and scanning only. Use the existing ICARE
design system and the hybrid section layout established in General Settings;
do not copy the reference product's branding or unsupported event types.

Reading this as: an operational settings screen for Super Admins, in ICARE's
light SaaS visual language, at ENERGY 2 / RHYTHM 2 / MOTION 1.

## Implemented V1 behavior

- Notifications is a real same-page Settings destination. The retention-change
  preference is functional; unsupported event types remain non-interactive
  “Coming soon” rows.
- The existing `announcement_notifications` table remains specific to published
  Announcements and is not used for operational alerts.
- The Dashboard Notifications disclosure loads a recipient-scoped feed when
  opened, showing up to 20 alerts, the current profile's unread count, and an
  explicit mark-read action. Later pages load only on explicit action.
- Only a newly committed Settings audit-retention change fans out alerts, in
  the same transaction, to active Super Admins whose saved preference is
  enabled. No-ops, failed, stale, or replayed mutations create no alerts.
- The API and UI remain specific to this V1 event; this is not a general
  notification platform and adds no external delivery.

## Approved V1 behavior

### Audience and channels

- Only active Super Admin profiles receive operational alerts.
- Delivery is in-app only.
- Do not send email, SMS, browser push, or other external notifications.
- Keep operational alerts separate from Announcements in storage, APIs, UI
  copy, and tests. Do not reuse `announcement_notifications`.

### Event catalog

| Group | Event | V1 state | Source or dependency |
| --- | --- | --- | --- |
| Security & Access | Account lockouts | Coming soon | Requires an implemented account lockout event source. |
| Security & Access | Security policy changes | Coming soon | Requires the approved Security & Access settings module. |
| System Health | Supabase or Redis unavailable, and recovery | Coming soon | Requires an implemented health transition source; a read-only status check alone is not an alert source. |
| System Health | Critical application errors | Coming soon | Requires an approved definition of critical errors and a source that records them. |
| Data Management | Settings audit-retention policy changes | Functional | Existing committed `settings.changed` events for `settings_audit.retention_days`. |
| Maintenance | Scheduled maintenance, start, and end | Coming soon | Requires the approved maintenance module and its lifecycle events. |

The functional event fires only after a real retention policy change commits.
Do not emit an alert for a failed request, a no-op, a stale request, or a
replayed mutation. Use the committed audit event as the stable source identity
so retries cannot create duplicate alerts. If the change schedules a shorter
retention period, the alert says it is scheduled and includes the effective
time; it must not imply that the new period is already active. An immediate
increase is described as active, and cancellation of a pending shortening is
described as cancellation. No separate alert is emitted when a scheduled
shortening later takes effect because activation creates no new audit event.

Items marked “Coming soon” are visible, non-interactive rows. They have no
switch, do not accept preference writes, and do not imply that the event is
currently detected or delivered. Activate an item only when its source and
delivery behavior are separately implemented and verified.

Do not include suspicious-login scoring, storage-capacity warnings, backup
failures, general data exports, or child/student-record alerts in V1. These
sources are not part of the approved scope or do not have a defined iCare event
contract.

### Preferences and delivery

- The supported retention-change preference is a persisted boolean, not a
  browser-only toggle.
- The preference is per active Super Admin profile. Each Super Admin can
  independently enable or disable their own retention-change alerts.
- The initial preference is enabled. Backfill a preference row for every
  existing Super Admin profile, including inactive profiles; create a
  default-enabled row when a profile is created as or changed to the Super Admin
  role. Keep the preference and delivered alerts when a profile becomes
  inactive or changes role. They remain inaccessible until that profile is
  again an active Super Admin. Delete preferences when the profile is deleted;
  delete alerts when either the profile or their source event is deleted.
- A missing preference row for an active Super Admin is an integrity/storage
  error, not an implicit enabled or disabled value. Preference reads and
  retention fan-out must fail closed rather than silently substitute a default.
- The preference API always operates on the authenticated profile. Never accept
  a target profile ID from the browser.
- Changing the preference affects future events only; enabling it does not
  backfill historical audit events. Likewise, a profile that is inactive or
  outside the Super Admin role during an event does not receive that alert if
  later reactivated or promoted.
- When enabled, a successful retention change creates one in-app alert for
  each eligible Super Admin recipient. When disabled for a recipient, do not
  create an alert for that recipient.
- Preference changes use the existing Flask authorization and CSRF boundaries.
  Never present an unconfirmed value as saved. After an uncertain write result,
  reload the preference before allowing another toggle.
- Preference changes are personal delivery choices, not privileged application
  policy changes. They do not create Settings audit events or operational
  alerts. Setting the same boolean again is an idempotent no-op; concurrent
  updates serialize on the profile and preference rows, and the last committed
  value wins.
- Keep `settings_audit` retention-only: do not widen its registered keys,
  mutation receipts, audit event constraints, or Activity Log reader for these
  personal preferences.
- The retention policy update, its existing `settings.changed` audit event, and
  all eligible alert rows commit in the same Postgres transaction. If any alert
  insert fails, roll back the policy update, audit event, and alert inserts;
  Flask must not report success.
- Determine recipients by evaluating active Super Admin profiles in UUID
  order. Lock each candidate profile row before its preference row, and read
  `enabled` only after locking the preference. Profile role/status updates
  serialize on the profile row. Preference updates lock the active profile
  first, then the preference row. For each recipient, a committed change that
  wins the conflicting row lock is reflected in that recipient's decision; once
  selection holds both locks, later changes wait and apply to future events.
  This is a per-recipient ordering, not a claim that concurrent changes to
  different profiles share one global snapshot.
- Insert alerts only on the newly applied mutation path, after its audit event
  is created. Replayed mutation receipts, no-ops, and conflicts do not fan out.
  Enforce uniqueness on `(source_event_id, recipient_profile_id)` as a second
  line of idempotency protection.
- Alert content contains only the event summary and the minimum event details
  needed to act. Do not include credentials, tokens, raw request data, full IP
  addresses, or unrelated personal information. Render summaries as plain text;
  do not inject them as HTML.

### Settings UI

- Notifications is a real same-page Settings destination.
- Use the existing `SettingsSectionLayout`: descriptive section content on the
  left and a bordered card on the right, with the same proportions and
  responsive stacking used by General Settings.
- Group rows under Security & Access, System Health, Data Management, and
  Maintenance. Keep rows horizontal, separated, and compact.
- The functional retention-change row has a visible label and description,
  plus an accessible switch aligned at the right. Saving the switch persists
  immediately and provides visible saved or error feedback. While saving,
  prevent conflicting toggles. On a definite failure, restore the last
  confirmed value and show the error. After an uncertain transport failure,
  reload the preference before allowing another toggle; do not present an
  unconfirmed value as saved.
- Coming soon rows show a visible “Coming soon” status instead of a switch.
- Reuse the project-owned Switch and other shadcn/ui primitives, ICARE tokens,
  system type, and existing focus and disabled states. Add no icons, assets,
  navigation destinations, or decorative treatments.
- At narrow widths, stack section intro and card; allow row content to wrap
  without horizontal page overflow. Keep enabled controls at least 44px high.
- Provide named loading, unavailable, and empty states wherever the chosen
  delivery surface reads notification data.

### In-app display surface

- Use the existing Super Admin Dashboard Notifications disclosure as the V1
  feed. Do not add an alert surface to other roles.
- Provide per-recipient read/unread state and an explicit mark-read action.
- List the newest 20 alerts in descending `(created_at, id)` order, using an
  opaque cursor for subsequent pages. Show the unread count for the current
  Super Admin only.
- Load the first page when the disclosure opens and load later pages only on
  explicit user action. Do not add polling or a Realtime subscription in V1.
- An alert is deleted when its source audit event is actually deleted by
  retention cleanup. An investigation hold therefore keeps its alert alive
  until the held source event is later deleted. Read state does not extend
  retention.
- This changes the behavior documented in `SPEC-superadmin-portal.md`; update
  that spec when the feed ships.

## API and persistence contract

- Flask remains authoritative for Super Admin authorization, CSRF validation,
  input validation, and all database access. The browser never queries
  Supabase directly.
- Use narrowly scoped Super Admin APIs for reading and changing the supported
  preference, listing in-app operational alerts, and marking an alert read.
- Responses use the existing `{ "data": ... }` success and
  `{ "error": "..." }` failure conventions, `snake_case` fields, and
  `Cache-Control: no-store`.
- Accept only the registered V1 preference key. Reject unknown keys and any
  attempt to update a Coming soon event.
- Store preferences in a feature-owned `superadmin_notification_preferences`
  table with a primary key of `(profile_id, event_key)`, a profile FK with
  `ON DELETE CASCADE`, an event-key check for the single V1 event, and a
  database default of `enabled = true`.
- Store each recipient's alert and read state in a separate
  `superadmin_notifications` row. It contains a generated ID, recipient
  profile, source event, event key constrained to the single V1 event,
  server-generated summary, database-generated `created_at`, nullable
  `effective_at`, and nullable database-generated `read_at`.
- Restrict the preference table to the single registered V1 event key and
  default `enabled` to true. Backfill every existing Super Admin profile
  regardless of status; a profile lifecycle trigger adds a default row for a
  newly created Super Admin profile or first assignment to that role, without
  overwriting an existing preference on later role restoration. A missing row
  for an active Super Admin is an integrity/storage failure, not a default.
- Each notification has a source-event FK to `settings_audit_events` with
  `ON DELETE CASCADE` and a recipient-profile FK with `ON DELETE CASCADE`.
  Enforce unique `(source_event_id, recipient_profile_id)` pairs. Holds delay
  source-event deletion and therefore delay alert deletion; read state never
  extends the source event's retention. An alert also disappears on deletion of
  its recipient profile; a role or status change alone does not delete it.
- Keep both tables separate from `announcement_notifications` and the
  retention-policy row in `app_settings`. The existing Settings audit key,
  mutation receipt, event contract, and Activity Log reader remain unchanged.
- A preference PATCH is a profile-scoped absolute boolean update. Repeating the
  same value is an idempotent no-op; concurrent writes serialize on the
  authenticated profile and preference row, with the last committed value
  taking effect. Preference changes do not create Settings audit events.
- Any new exposed-schema tables require RLS and minimum grants. Browser roles
  and the Flask `service_role` have no direct table access; use narrow
  Flask-mediated RPCs following the existing Settings boundary. Revoke
  `EXECUTE` on new privileged RPCs from `PUBLIC`, `anon`, and `authenticated`,
  then grant only the required server role. Use a locked `search_path` and
  schema-qualified objects in every `SECURITY DEFINER` function; each
  client-callable RPC independently validates the active actor.
- The existing `apply_settings_audit_retention` transaction performs
  recipient selection and alert insertion after the new audit event is written.
  Its matching mutation-receipt path returns the stored response without
  fan-out; only the newly applied mutation path inserts alerts. A failure
  writing any alert raises an error so the database rolls back the retention
  mutation, audit event, mutation receipt, and every alert insert.
- Evaluate each active Super Admin's role/status and preference under the
  deterministic row-lock order above. A preference read or update must fail
  with a generic unavailable response if an active Super Admin's row is
  unexpectedly missing. During fan-out, a missing row aborts the retention RPC
  so it cannot silently omit a recipient.
- Derive the server-generated alert summary from the audit event's typed
  before/after values. A non-null `after_value.pending_days` is a scheduled
  shortening (including replacement of an earlier pending target), and
  `after_value.pending_effective_at` is its effective time. If that replaces a
  different pending target, state that it replaces the prior schedule. With no
  pending value after the change, an increased `active_days` is active
  immediately. If a prior pending target was cleared, also say that it was
  cancelled; when the active value did not change, cancellation is the sole
  summary. Set the alert's `effective_at` only for a scheduled shortening;
  immediate changes and cancellations have `effective_at: null`. Any other
  committed transition is an invariant error; never guess or fall back to
  generic wording.

### Endpoints

These exact routes implement the approved preference scope and Dashboard feed:

| Method and path | Purpose |
| --- | --- |
| `GET /api/superadmin/settings/notifications` | Read the authenticated Super Admin profile's registered retention-change preference. |
| `PATCH /api/superadmin/settings/notifications` | Update only the authenticated Super Admin profile's registered retention-change preference. Requires CSRF. |
| `GET /api/superadmin/notifications` | List up to 20 of that Super Admin's in-app operational alerts, newest first. An optional opaque `cursor` query parameter continues a page. |
| `PATCH /api/superadmin/notifications/<notification_id>` | Idempotently mark one of that Super Admin's alerts read with `{"read": true}`. Requires CSRF. |

Notifications PATCH requests use `Content-Type: application/json` and send the
existing Flask CSRF token in the `X-CSRF-Token` header. The token is not part of
the preference or mark-read JSON body.

The preference read and update responses use this shape:

```json
{
  "data": {
    "settings_audit_retention_changed": {
      "enabled": true
    }
  }
}
```

The alert list response uses a fixed 20-item maximum and an opaque cursor.
`unread_count` is the current Super Admin's total unread count, not just the
count on the current page. Return the page, cursor, and unread count from one
RPC snapshot. Each item contains only `id`, `event_key`, the
server-generated `summary`, `created_at`, nullable `effective_at`, and nullable
`read_at`:

Example response with illustrative values:

```json
{
  "data": {
    "items": [
      {
        "id": "notification-uuid",
        "event_key": "settings_audit_retention_changed",
        "summary": "Audit event retention is scheduled to change to 180 days on December 10, 2026.",
        "created_at": "2026-12-03T12:00:00Z",
        "effective_at": "2026-12-10T12:00:00Z",
        "read_at": null
      }
    ],
    "next_cursor": null,
    "unread_count": 1
  }
}
```

The mark-read response is:

```json
{
  "data": {
    "id": "notification-uuid",
    "read_at": "2026-12-03T12:00:00Z"
  }
}
```

It uses the database-generated UTC timestamp and is idempotent; an already-read
item returns its existing `read_at`.

Reject unsupported query parameters, malformed cursors or notification UUIDs,
and unknown request fields with `400`. Unauthenticated requests return `401`;
authenticated non-Super Admin requests return `403`; unavailable storage or a
missing required preference row returns a generic `503`. A valid but unknown
notification ID and an ID belonging to another Super Admin both return `404`;
do not disclose whether an alert belongs to another Super Admin. All responses
use the existing JSON conventions and `Cache-Control: no-store`.

Illustrative preference update shape:

```json
{
  "event_key": "settings_audit_retention_changed",
  "enabled": true
}
```

The update accepts only the registered event key and boolean; it never accepts
a profile ID, alert body, summary, read timestamp, or source event ID.

## Tech stack and project structure

- Python Flask owns protected APIs, authorization, CSRF, validation, and
  database access.
- React 19/Vite renders the Settings category and the approved in-app
  notification surface.
- Reuse the existing `requestJson` client, Settings layout, and shadcn/ui
  Switch.
- Expected implementation locations:
  - `roles/superadmin/settings/notifications.py` for Settings preference APIs.
  - `roles/superadmin/notifications.py` for alert read/list APIs.
  - `app.py` and `core/auth.py` for exact route registration and role checks.
  - Local migrations under `supabase/migrations/` and database tests under
    `supabase/tests/`.
  - `frontend/src/pages/SuperAdminSettings.jsx`,
    `frontend/src/pages/SuperAdminSettings.css`, and
    `frontend/src/pages/SuperAdminSettings.test.js` for the category.
  - `frontend/src/pages/SuperAdminDashboard.jsx`,
    `frontend/src/pages/SuperAdminDashboard.test.js`, and
    `static/css/superadmin.css` for the approved Dashboard feed.
  - Flask tests under `tests/`.
- Add no external provider, package, or hosted Supabase change.

## Code style

Follow existing feature-owned Flask routes, explicit authorization and
validation, and the project's `{ "data": ... }` / `{ "error": ... }` response
shape. Keep setting keys allowlisted and notification text server-generated.
For example, the existing General Settings endpoint follows this narrow route
pattern:

```python
@app.get("/api/superadmin/settings/general")
def superadmin_general_settings_api():
    return _response(data=read_general_settings())
```

## Testing strategy

- Flask tests cover Super Admin access, anonymous `401`, non-Super Admin `403`,
  CSRF, payload allowlisting, invalid preferences, unavailable storage, and
  `no-store` responses.
- Store and database tests cover profile-scoped preference ownership/defaults,
  profile lifecycle, RLS and grants, recipient locking, unique
  source-event/recipient handling, source-retention cascade, audit atomicity,
  and per-recipient idempotent read updates.
- Event tests prove exactly one alert follows a committed retention change
  when enabled, and no alert follows failed, no-op, stale, or replayed
  mutations. Disabled or inactive recipients receive no alert. Scheduled
  shortenings, replacements, immediate changes, cancellations, and an immediate
  increase that cancels a pending shortening have accurate alert summaries.
- Frontend tests cover category navigation, hybrid section layout, loading and
  error states, immediate preference persistence, restoring the last confirmed
  switch value after a definite failed save, reloading after an uncertain write,
  and non-interactive Coming soon rows. Dashboard tests cover
  empty/unavailable states, cursor paging, read/unread state, mark-read, and
  rendering summaries as text.
- Browser verification uses local data at 320, 768, 1024, and 1440 CSS pixels;
  verify keyboard operation, visible focus, no overflow, and no browser-side
  Supabase requests.

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
supabase test db
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Database verification must target the local Supabase stack only. Do not use
`--remote`, `--linked`, hosted project state, or `supabase db reset`.

## Local verification status (2026-12-03)

- Python `unittest discover -s tests`: 441 tests passed. The run emitted
  dependency deprecation and socket `ResourceWarning`s but no test failures.
- Local `supabase test db`: 23 files and 703 tests passed. The notification
  concurrency integration test passed all four preference/profile lock-winner
  orderings.
- Frontend `node --test`: 310 tests passed. Targeted ESLint passed for the
  Settings, Dashboard, and notification API-helper files and their tests.
- Full frontend ESLint remains non-green with 47 unrelated errors in existing
  shared UI components, hooks, and a helper; none are in the Notifications
  implementation.
- `npm --prefix frontend run build` succeeded. Vite reports that `/static/css`
  paths are runtime-resolved and leaves them unchanged in the build.
- The local browser mock verified Settings load/save, definite-failure rollback,
  uncertain-save recovery, and the Dashboard empty, unavailable/retry,
  populated, cursor-page, mark-read, and unread-count states. The feed was
  visually checked at 320, 768, 1024, and 1440 CSS pixels; it had no horizontal
  overflow, its panel stayed within the viewport, and keyboard focus reached
  the 44px mark-read button with a visible outline. Browser network requests
  stayed on loopback, with no console warnings or errors. The browser used mock
  API responses rather than real profile sessions; profile isolation is
  verified by the Flask and local database tests.

## Boundaries

### Always

- Notify only active Super Admin recipients through the in-app channel.
- Generate the V1 alert only from a committed Settings audit-retention change.
- Keep Coming soon events visible but non-interactive and unavailable to APIs.
- Keep alert and preference data in local Postgres behind Flask APIs.
- Keep each alert and its read state scoped to one recipient; deduplicate by
  `(source_event_id, recipient_profile_id)`.
- Commit notification fan-out with the retention setting and its audit event.
  Preference failures are not reported as saved, and preference updates do not
  create Settings audit events.
- Delete alerts with their source audit event; an active investigation hold
  delays both deletions.
- Keep Notifications distinct from Announcements.

### Ask first

- Hosted database access, schema changes, or deployment.
- Email, SMS, push, or any new external service.
- Adding notification recipients outside Super Admin.
- Adding event types, altering their source semantics, or changing their
  Coming soon state.

### Never

- Show a toggle as functional when its event source or delivery is unavailable.
- Claim suspicious-login detection, backup monitoring, storage monitoring, or
  critical-error detection before those capabilities exist.
- Reuse the Announcements notification table for operational alerts.
- Expose service credentials, secrets, raw request bodies, or sensitive
  security data to the browser.

## Out of scope (deferred)

- Email, SMS, browser push, and other external delivery channels.
- Announcement notifications or changes to their audience and lifecycle.
- Backup, storage-capacity, export, or child/student-record alerts.
- Functional switches for event types whose source or delivery is not
  implemented.
- Audit records for personal notification-preference toggles; they are excluded
  from the retention-only Settings audit event stream.
- Security policy editing, integration monitoring, or maintenance enforcement
  as part of this Notifications module. Their future event rows stay Coming
  soon until their owning modules exist.

## Success criteria

- The Notifications category becomes available only with this module's
  implementation and has a real same-page destination.
- The layout follows the General Settings hybrid section pattern and the
  project design system.
- The retention-change preference is persisted and controls future in-app
  alerts generated from committed audit events. Existing profiles and first-time
  Super Admin role assignments start enabled; saved choices persist across
  status or role changes.
- All listed future events are clearly “Coming soon” and cannot be toggled or
  written through the API.
- The Dashboard feed returns at most 20 newest alerts, scopes read state and
  unread count to the current Super Admin, and marks items read idempotently.
- Only active, enabled recipients receive one alert per committed retention
  event. Replays, no-ops, conflicts, and failed mutations produce none.
- Alert rows cascade-delete with the source audit event and cannot block audit
  retention cleanup.
- Alerts are Super Admin-only, recipient-scoped, and distinct from
  Announcements.
- Failures are visible and never reported as successful saves.
- Scheduled shortenings, immediate changes, and pending-change cancellations
  have accurate server-generated summaries.
- Responsive, accessibility, authorization, CSRF, audit-atomicity, and local
  database tests pass.

## Open questions

- None. The per-profile scope, enabled default, Dashboard feed, read/unread
  behavior, source-event retention, atomic rollback behavior, exclusion of
  personal preference toggles from the Settings audit stream, and profile
  lifecycle behavior were confirmed on 2026-12-03.
