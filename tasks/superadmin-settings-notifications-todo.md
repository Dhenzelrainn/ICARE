# Super Admin Operational Notifications: Task List

Plan: [`superadmin-settings-notifications-plan.md`](superadmin-settings-notifications-plan.md)  
Spec: [`../docs/SPEC-settings-notifications.md`](../docs/SPEC-settings-notifications.md)

Status: implementation complete locally. SN-01 through SN-09 are complete;
local verification was completed on 2026-12-03.

## SN-01: Add recipient-scoped tables and defaults

**Description:** Add additive local schema for per-profile preferences and
recipient-specific alerts, with initial defaults, profile lifecycle behavior,
source/profile cascades, and database access restrictions.

**Acceptance criteria:**

- [x] Every existing Super Admin profile, including inactive ones, receives an
  enabled preference; new profiles created as or first assigned the Super Admin
  role receive the same default without overwriting a saved choice.
- [x] Inactive or role-changed profiles do not receive alerts; their preference
  and existing alerts remain stored if the role/status is restored. Profile
  deletion removes its preference and alerts.
- [x] Notifications have a source-event FK with `ON DELETE CASCADE`, a
  recipient-profile FK with `ON DELETE CASCADE`, and a unique
  `(source_event_id, recipient_profile_id)` constraint.
- [x] RLS is enabled and browser roles have no direct table access.
- [x] `service_role` has no direct table access; later feature access will use
  only narrowly granted RPCs.

**Verification:** Focused and full local pgTAP suites pass. Coverage includes
backfill behavior, insert/role-assignment defaults, preservation across
role/status changes, access restrictions, uniqueness, and both cascades.

```powershell
supabase test db
```

Confirm the CLI targets the local stack. Do not use `--remote`, `--linked`, or
`supabase db reset`.

**Dependencies:** None  
**Files likely touched:** One additive migration under `supabase/migrations/`,
one focused SQL test under `supabase/tests/`  
**Estimated scope:** Medium

## SN-02: Add the preference RPCs

**Description:** Add narrow preference read/update RPCs for the authenticated
profile. The update is an idempotent absolute boolean set and is not a Settings
audit event.

**Acceptance criteria:**

- [x] RPCs revalidate an active Super Admin and bind all preference access to
  the supplied actor ID; no target profile ID is accepted.
- [x] Repeating the existing boolean is a no-op; changing it serializes on the
  active profile and preference rows. Lock order is profile then preference.
- [x] Unknown event keys, invalid values, inactive profiles, and non-Super
  Admin actors are rejected without changing another profile.
- [x] An unexpectedly missing preference row is an integrity/storage error,
  not an implicit enabled default or an automatic repair.

**Verification:** Local pgTAP covers ownership, validation, defaults, idempotent
updates, missing-row failures, and role/status behavior. The final full local
database suite passes 23 files and 703 tests. The focused preference suite has
24 tests.

**Dependencies:** SN-01  
**Files likely touched:** One additive migration under `supabase/migrations/`,
one focused SQL test under `supabase/tests/`  
**Estimated scope:** Medium

## SN-03: Add atomic retention-event fan-out

**Description:** Add an additive database boundary around the retention RPC so
a newly committed retention event and its eligible recipient alerts are part
of the same transaction.

**Acceptance criteria:**

- [x] Fan-out occurs only after a real new retention mutation and event insert;
  replayed receipts, no-ops, conflicts, and failed mutations create no alerts.
- [x] Recipient selection evaluates active Super Admin profiles in UUID order,
  locking each profile before its preference. The lock winner defines that
  recipient's eligibility for this event; changes that wait apply to later
  events.
- [x] Preference changes and role/status changes that win their row locks before
  selection are reflected in the recipient decision.
- [x] Disabled and inactive recipients receive no alert; promotion/reactivation
  does not backfill events missed while ineligible.
- [x] A failure to insert any alert rolls back the setting update, audit event,
  mutation receipt, and all alert rows.
- [x] Unique source/recipient constraints prevent duplicate alerts.
- [x] Scheduled shortening, immediate change, and pending-change cancellation
  summaries match the committed before/after values and effective time.
- [x] An immediate increase that also clears an existing pending shortening
  states both that the increased value is active and that the shortening was
  canceled.
- [x] Any committed transition that cannot be classified from the typed
  before/after values aborts rather than emitting guessed wording.
- [x] Existing retention preview, password, revision, audit, and replay
  contracts remain unchanged.

**Verification:** Local database tests cover success, no-op, stale, replay,
conflict, insert-failure rollback, preference/profile lock ordering, and all
summary variants. The focused fan-out suite has 43 tests; the final full local
pgTAP run passes 23 files (703 tests). The concurrency integration passes all
four preference/profile lock-winner orderings.

```powershell
supabase test db
.\.venv\Scripts\python.exe supabase/tests/verify_settings_notifications_concurrency.py
```

**Dependencies:** SN-01, SN-02  
**Files likely touched:** One additive migration under `supabase/migrations/`,
one focused SQL test and one concurrent integration test under
`supabase/tests/`  
**Estimated scope:** Medium

## SN-04: Add alert-list and mark-read RPCs

**Description:** Add protected database reads and updates for the current
profile's newest alerts, bounded cursor pagination, unread count, and explicit
mark-read.

**Acceptance criteria:**

- [x] A list returns at most 20 recipient-owned alerts in descending
  `(created_at, id)` order and an opaque next cursor.
- [x] The opaque cursor resumes strictly after that ordering tuple; tied
  timestamps neither duplicate nor skip rows.
- [x] `unread_count` is scoped to the active Super Admin and includes unread
  records beyond the current page. The page and count come from one RPC
  snapshot.
- [x] Mark-read is idempotent and cannot modify another profile's alert; an
  unknown or other-profile ID has the same not-found result.
- [x] Read timestamps are server-generated; request data cannot supply a
  timestamp, summary, event, or recipient.
- [x] Database roles cannot bypass the narrow RPC boundary.

**Verification:** Local pgTAP covers pagination ties, recipient isolation,
unread counts, read idempotency, cursor rejection, and RPC grants. The SN-01
schema suite verifies source-event cascade. The focused read suite has 34 tests;
all 23 local pgTAP files pass (703 tests). `supabase db lint --schema
public,private --fail-on error` reports no errors; its only warning is the
pre-existing unused variable in `public.mark_announcement_read`. Database
advisors report only existing permissive-policy warnings on unrelated tables.

**Dependencies:** SN-01  
**Files likely touched:** One additive migration under `supabase/migrations/`,
one focused SQL test under `supabase/tests/`  
**Estimated scope:** Medium

## Checkpoint: Local database contract

- [x] All new and existing database tests pass against local Supabase.
- [x] Retention setting, audit event, notification fan-out, replay receipt, and
  cleanup behavior satisfy their atomicity and isolation contracts.
- [x] No hosted or linked Supabase operation was used.

**Verification:** `supabase test db` passed locally (23 files, 703 tests).
`verify_settings_notifications_concurrency.py` passed all four preference and
profile lock-winner scenarios.

## SN-05: Add the Settings preference API

**Description:** Add exact Super Admin-only GET/PATCH endpoints for the
retention-change preference, with CSRF on mutation and actor identity from the
Flask session.

**Acceptance criteria:**

- [x] GET returns only the registered preference and its boolean state.
- [x] PATCH accepts only the event key and boolean; it never accepts a profile
  ID or any Coming soon event.
- [x] Anonymous and other-role requests return `401`/`403`; denied requests do
  not access storage.
- [x] Responses use `{ "data": ... }` / `{ "error": ... }`,
  `Cache-Control: no-store`, and generic storage errors.
- [x] A missing active-profile preference returns a generic unavailable
  response; it is not presented as enabled or silently recreated.

**Verification:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_superadmin_settings_notifications_api.py"
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_superadmin_notification_preferences_store.py"
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

The focused API and store suites pass (16 tests). The final local Flask/Python
suite passes 441 tests. The shared authorization matrix fixture excludes the
new store unless a test explicitly supplies one, keeping route checks isolated
from local database state.

**Dependencies:** SN-02  
**Files likely touched:** `roles/superadmin/settings/notifications.py`,
`app.py`, `core/auth.py`, and
`tests/test_superadmin_settings_notifications_api.py`  
**Estimated scope:** Medium

## SN-06: Add the Dashboard notifications API

**Description:** Add exact Super Admin-only endpoints to list the current
profile's alerts and mark one of them read.

**Acceptance criteria:**

- [x] GET supports only the opaque cursor, returns at most 20 items, and
  includes the current profile's total unread count.
- [x] Malformed cursors and unsupported query parameters return `400`.
- [x] PATCH accepts only `{"read": true}`, uses CSRF, and is idempotent.
- [x] The current profile ID always comes from the active Flask session.
- [x] Unknown and other-profile notification IDs return the same `404`; all
  responses are `no-store`.

**Verification:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_superadmin_notifications_api.py"
```

The full local Python suite passes (441 tests), including the Dashboard
notifications API and profile-ownership cases.

**Dependencies:** SN-03, SN-04  
**Files likely touched:** `roles/superadmin/notifications.py`, `app.py`,
`core/auth.py`, and `tests/test_superadmin_notifications_api.py`  
**Estimated scope:** Medium

## Checkpoint: Server contract

- [x] Focused Flask tests pass for both APIs.
- [x] Authorization, CSRF, profile ownership, no-store headers, and generic
  unavailable responses are verified.
- [x] No browser-side Supabase request or unaudited application-setting write
  path is introduced.

## SN-07: Implement the Notifications Settings section

**Description:** Activate the same-page Settings category, render the approved
event groups, and make only the retention-change preference interactive.

**Acceptance criteria:**

- [x] Notifications is a real Settings destination; the preference loads and
  saves for the signed-in Super Admin only.
- [x] The switch starts enabled from the stored default and visibly reports
  loading, saved, and error states without claiming a failed write succeeded.
- [x] A definite save failure restores the last confirmed value. An uncertain
  transport failure reloads the preference before accepting another toggle.
- [x] Coming soon rows remain non-interactive and cannot be written through the
  client or API.
- [x] The General Settings hybrid layout, focus, target size, and responsive
  behavior are preserved; no Announcements behavior changes.

**Verification:**

```powershell
npm --prefix frontend test -- src/pages/SuperAdminSettings.test.js
Push-Location frontend
npx eslint src/pages/SuperAdminSettings.jsx src/pages/SuperAdminSettings.test.js
Pop-Location
npm --prefix frontend run build
```

**Dependencies:** SN-05  
**Files likely touched:** `frontend/src/pages/SuperAdminSettings.jsx`,
`frontend/src/pages/SuperAdminSettings.css`,
`frontend/src/pages/SuperAdminSettings.test.js`  
**Estimated scope:** Medium

**Verification:** Frontend tests pass (310 total); targeted ESLint and the
production build pass. Browser mocks covered preference loading, saving,
definite failure, and uncertain-save recovery.

### SN-07 follow-up: Keep notification save toasts within the viewport

- [x] Replace the zero-width desktop toast viewport with explicit viewport-
  relative sizing while retaining the mobile insets and desktop right alignment.
- [x] Add a regression test for the viewport width class and its responsive
  positioning constraints.
- [x] Verify the computed viewport width in Chrome at 320, 768, 1024, and
  1440 CSS pixels.

**Root cause:** Chrome's matched cascade showed `w-auto` winning over
`sm:w-full` at desktop widths. With `sm:left-auto`, the fixed viewport became
shrink-to-fit; its toast children are absolutely positioned and contribute no
intrinsic width, so the viewport resolved to `0px`. This was a width constraint
conflict, not a global stylesheet override.

**Fix:** Use `w-[calc(100vw_-_2rem)]` with the existing `max-w-sm`, keep
`inset-x-4` for the mobile gutters, and retain the desktop `right-4`/`left-auto`
alignment. Remove the conflicting `w-auto` and `sm:w-full` utilities.

**Verification:** `npm test` passes all 311 frontend tests; the production build
passes. ESLint passes for `toast.test.js`; the focused check including
`toast.jsx` reports four existing React-import/Fast Refresh findings, and full
frontend lint reports the existing 47-error baseline. Chrome computed widths
were 288px at 320px and 384px at 768, 1024, and 1440px. The local fixture
returns `503` for the notification preference read, so a live toast could not
be triggered. Chrome DevTools screenshot capture timed out; the viewport
bounding box and compiled CSS cascade were inspected instead. No database or
unrelated application behavior was changed.

## SN-08: Implement the Dashboard alert feed

**Description:** Replace the static unavailable message in the existing
Notifications disclosure with a recipient-scoped list, unread count, and
explicit mark-read action.

**Acceptance criteria:**

- [x] Loading, empty, unavailable, and populated states are accurate and
  accessible.
- [x] Alerts show server-generated summaries, created/effective times, and
  read/unread state; scheduled shortening is not presented as already active.
- [x] Summaries render as text, not injected HTML.
- [x] Mark-read affects only the current Super Admin and updates the displayed
  unread count.
- [x] The feed uses at most 20 rows per page, existing ICARE styling, and no new
  navigation or external provider.
- [x] The first page loads when the disclosure opens; later pages load only on
  explicit action. No polling or Realtime subscription is added.

**Verification:**

```powershell
npm --prefix frontend test -- src/pages/SuperAdminDashboard.test.js
Push-Location frontend
npx eslint src/pages/SuperAdminDashboard.jsx src/pages/SuperAdminDashboard.test.js
Pop-Location
npm --prefix frontend run build
```

**Dependencies:** SN-06  
**Files likely touched:** `frontend/src/pages/SuperAdminDashboard.jsx`,
`frontend/src/pages/SuperAdminDashboard.test.js`, `static/css/superadmin.css`  
**Estimated scope:** Medium

**Verification:** Frontend tests pass (310 total), including cursor paging,
mark-read, unread-count, and response-contract coverage. Targeted ESLint and the
production build pass. Browser verification covered populated, empty, and
unavailable/retry states plus pagination and mark-read. Responsive layout was
checked at 320, 768, 1024, and 1440 CSS pixels.

## Checkpoint: User flow

- [x] Settings preference changes persist independently per Super Admin.
- [x] Dashboard feed shows only the signed-in profile's alerts and read state.
- [x] Coming soon rows remain honest; Announcements remain separate.

Profile isolation is verified through Flask and local database tests. Browser
checks used mocked API responses, not real profile sessions.

## SN-09: Complete local integration and browser verification

**Description:** Run all applicable local checks, verify protected end-to-end
behavior, update the Dashboard specification, and record exact results.

**Acceptance criteria:**

- [x] Python, local database, frontend tests, targeted ESLint, and production
  build pass; full lint is run and any unrelated baseline is recorded.
- [x] Browser checks cover 320, 768, 1024, and 1440 CSS-pixel layouts,
  keyboard/focus, feed states, preference behavior, console/network behavior,
  and zero browser-to-Supabase requests. Per-profile isolation is verified by
  Flask and local database tests rather than mocked browser sessions.
- [x] `docs/SPEC-superadmin-portal.md` no longer describes the Dashboard feed as
  statically unavailable.
- [x] `docs/CAPABILITY-MAP-superadmin-settings.md` and the feature spec/plan
  statuses accurately state what shipped and what remains.
- [x] No hosted database operation, staging, commit, or unrelated worktree
  change occurs.

**Verification:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
supabase test db
.\.venv\Scripts\python.exe supabase\tests\verify_settings_notifications_concurrency.py
npm --prefix frontend test
Push-Location frontend
npx eslint src/pages/SuperAdminSettings.jsx src/pages/SuperAdminSettings.test.js src/pages/SuperAdminDashboard.jsx src/pages/SuperAdminDashboard.test.js src/features/superAdminNotifications.js src/features/superAdminNotifications.test.js
Pop-Location
npm --prefix frontend run lint
npm --prefix frontend run build
```

Results: Python 441 passed; pgTAP 23 files/703 tests passed; concurrency
integration four scenarios passed; frontend 310 passed; targeted ESLint passed;
build passed. Full ESLint reports 47 unrelated errors in existing shared UI
components, hooks, and a helper. The browser mock used only loopback resources
and reported no console warnings/errors. No hosted Supabase operation, staging,
or commit was used. The temporary browser harness was removed after
verification.

Run Supabase checks against the local stack only. Do not use `--remote`,
`--linked`, or `supabase db reset`.

**Dependencies:** SN-01 through SN-08  
**Files likely touched:** `docs/SPEC-superadmin-portal.md`,
`tasks/superadmin-settings-notifications-todo.md`  
**Estimated scope:** Small
