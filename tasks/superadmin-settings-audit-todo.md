# Super Admin Settings Audit — Task List

Plan: [`superadmin-settings-platform-plan.md`](superadmin-settings-platform-plan.md)  
Spec: [`../docs/SPEC-settings-audit.md`](../docs/SPEC-settings-audit.md)

Status: contract reconciled after adversarial review; implementation and local
database, API, frontend, and browser verification are complete except for the
repository-wide frontend lint gate recorded under SAA-06.

## SAA-01: Add the local audit schema and narrow Postgres boundary

**Description:** Add the registered retention setting, append-only audit
records, actor-scoped mutation receipts, per-event investigation holds,
cleanup-run records, narrowly granted RPCs, and the scheduled cleanup job.

**Acceptance criteria:**
- [x] Default policy is 365 days; database values are whole days from 180
  through 1,095.
- [x] Setting mutations insert the corresponding audit event in the same
  transaction, with actor details derived from the active Super Admin profile.
- [x] Browser roles and Flask's service role have no direct table access that
  bypasses RPC rules; cleanup executes as its `postgres` cron owner only.
- [x] Revision compare-and-update is serialized; mutation receipts replay the
  original response before revision validation, including no-ops and after
  event cleanup.
- [x] A shortening preview is actor/target/revision/time-bound and its signed
  receipt is rechecked against the exact event set, not only a count.
- [x] Active investigation holds exclude associated events from deletion,
  report distinct affected/held event counts, and serialize with preview
  confirmation and cleanup.
- [x] Cleanup records its timestamp, deleted count, applied policy, cutoff,
  policy revision, and held-candidate count in the same transaction as
  deletion. Cleanup-run rows are retained indefinitely in V1.

**Verification:**

```powershell
supabase test db
```

Confirm the CLI targets the local stack. Do not use remote/linked operations or
`supabase db reset`.

## SAA-02: Implement Flask retention APIs and password confirmation

**Description:** Add Super Admin-only policy read, preview, and change APIs.
Validate days in Flask, require CSRF on POSTs, reauthenticate the current
Super Admin for a change, and sign out the isolated temporary Auth session in
local scope.

**Acceptance criteria:**
- [x] Anonymous and non-Super Admin requests are denied before store access.
- [x] Failed CSRF, malformed/out-of-range input, failed or mismatched password
  confirmation, sign-out failure, stale previews, conflicts, and storage
  failures are logged with fixed safe codes and no sensitive request data.
- [x] Boolean/fractional values, invalid revisions, mutation IDs, or receipts
  are rejected; actor identity always comes from the authenticated Flask
  session.
- [x] A stale effective revision or exact preview set cannot change the
  setting, even when the affected count is unchanged.
- [x] Uncertain storage outcomes are not reported as success.

**Verification:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_settings_audit.py"
```

## SAA-03: Implement retention preview, grace, and cleanup behavior

**Description:** Shortening requires a current affected-record preview and
takes effect after seven days. Increases apply immediately. The scheduled job
is the only application-managed event deletion path.

**Acceptance criteria:**
- [x] Preview counts newly eligible events including held events, with held
  events reported as a separately counted distinct-event subset; the exact set
  is rechecked inside the change transaction.
- [x] A shortening preserves the previous effective policy until exactly seven
  days after successful confirmation, independently of cleanup-job timing.
- [x] A subsequent increase can cancel a pending shortening; a replacement
  shorter policy starts a new grace period, but resubmitting the identical
  target does not restart it.
- [x] Held records survive cleanup, and cleanup metadata reflects the policy
  actually applied.
- [x] Cleanup and preview confirmation serialize against trusted hold writes;
  failed cleanup-run insertion rolls event deletion back.
- [x] Settings audit remains independent of the Activity Log session toggle
  and its 30-day retention job.

**Verification:** Local pgTAP and Flask tests cover active, pending, no-op,
conflict, hold, and cleanup cases.

## SAA-04: Merge audit events into the existing Activity Log

**Description:** Combine Settings change events with session activity in the
existing Super Admin API/page while preserving session details and controls.

**Acceptance criteria:**
- [x] Events use a stable source-aware total ordering and keyset pagination;
  Settings events older than the 30-day session window remain reachable.
- [x] Settings details use a source-specific route and show only registered
  typed before/after values; session actions remain session-only.
- [x] Settings events are available when session activity capture is disabled.
- [x] No direct browser-to-Supabase access or session schema/retention change is
  introduced.

**Verification:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_activity_log.py"
npm --prefix frontend test
```

## SAA-05: Add the Super Admin retention controls

**Description:** Replace the Settings hub's honest empty state with the
approved audit-retention control. Use existing project components and
`DESIGN.md`; do not add unrelated Settings modules.

**Acceptance criteria:**
- [x] The UI validates whole-day values from 180 through 1,095 and displays
  active/pending policy states.
- [x] Shortening cannot be confirmed until an impact preview is shown; the
  confirmation shows the affected and held counts, seven-day grace, and
  authoritative effective date, and requires the password.
- [x] Loading, validation, preview, success, conflict, and unavailable states
  are accessible and responsive.
- [x] Passwords are cleared after submission and never persisted in browser
  storage or logs.

**Verification:**

```powershell
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

## SAA-06: Verify the full local feature

**Acceptance criteria:**
- [x] Python, local database, frontend tests, scoped ESLint, and production
  build checks pass.
- [ ] Repository-wide frontend lint passes.
- [x] Browser checks verify the Super Admin flow, CSRF/authorization failures,
  no console errors, keyboard access, and 320, 768, 1024, and 1440 CSS-pixel
  widths.
- [x] No hosted Supabase operation, unrelated route, or unrelated worktree
  change is made.

**Status:** Partial. All local checks and browser verification passed except
repository-wide frontend lint.

**Verification results (2026-12-01):**

- Local `supabase test db`: 18 test files and 563 tests passed.
- Python suite: 370 tests passed. Frontend suite: 273 tests passed.
- Production build and scoped ESLint for the audit/activity pages and tests
  passed.
- `supabase/tests/verify_role_read_matrix.py --activity` passed after updating
  that verification helper to read the Activity API's `data.events` envelope.
  It verified role denials, CSRF, privacy, session revocation, and that a
  second session for the same account remained valid. Temporary local rows and
  Redis keys were removed.
- Browser Settings flow covered validation, shortening preview (4 affected,
  1 held), password rejection, and a simulated successful 180-day pending
  change. The temporary browser store is in-memory; database persistence is
  covered by the local database tests.
- Activity Log fixture pagination returned all 29 fixture events (one Settings
  event and 28 session events) across 25 + 4 rows, in order without gaps.
  Settings details showed the registered label and typed before/after values.
  The Admin role filter narrowed to its matching row.
- The Activity Log “View” action was inheriting Bootstrap’s conflicting
  `.bg-primary` utility. A page-scoped override now restores the ICARE primary
  and hover colors with the documented 8px radius; browser styles verified
  `#004085` at rest, `#003366` on hover, and a 44px target.
- The session-revocation fixture returned success, showed
  “Session ended. Other sessions are unchanged.”, and no longer exposed the
  logout action for that session after refresh.
- At 320, 768, 1024, and 1440 CSS pixels, the document had no horizontal
  overflow. At 320–1024, the wide table remained inside its own horizontal
  scroll region; at 1440 the table fit.
- Keyboard checks covered the skip link, mobile navigation open/close with
  focus return, dialogs closing with Escape and restoring focus, and role
  filtering with Enter/Arrow keys. Normal target-page loads and successful
  interactions had no console errors or warnings. The deliberate missing-CSRF
  and wrong-password probes produced expected 400/403 failed-resource entries.
- Authorization probes returned 401 for anonymous Activity Log access,
  403 for an Admin reading the Super Admin retention API, 400 for a POST
  missing CSRF, and 403 for incorrect password confirmation.
- Repository-wide `npm --prefix frontend run lint` remains failing with 47
  errors in shared UI primitives and `use-mobile.js`, outside the audit/activity
  page files. Those unrelated modules were not changed.
- No hosted Supabase operation was run. The temporary legacy Admin dashboard
  used during the authorization probe emitted CSP-blocked third-party Bootstrap
  and missing-resource console errors; the target Settings and Activity Log
  pages remained clean.
