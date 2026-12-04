# Spec: Super Admin Settings Audit and Retention — V1

- **Status:** Approved for local implementation (2026-12-01).
- **Module id:** `settings-audit`
- **Capability map:** [`CAPABILITY-MAP-superadmin-settings.md`](CAPABILITY-MAP-superadmin-settings.md)
- **Depends on:** [`SPEC-settings-platform.md`](SPEC-settings-platform.md), [`SPEC-activity-log.md`](SPEC-activity-log.md), Flask Super Admin authorization and CSRF, and local Supabase Postgres.

This contract authorizes the audit foundation and one Settings capability:
Super Admin control of Settings audit-event retention. It does not authorize
other Settings controls, hosted database changes, or deployment.

## Objective

Record successful privileged Settings changes, who made them, and when. A
setting mutation must not commit without its corresponding audit event. Keep
those events in a dedicated append-only store and present them in the existing
Super Admin Activity Log without mixing them into the session-specific
`portal_activity` table.

V1 includes a configurable Settings audit retention policy. Its default is 365
days, independent of the Activity Log's existing 30-day session metadata
retention.

## Approved architectural decisions

1. A single narrow Postgres RPC writes a setting and its audit event in one
   transaction. No success is returned before commit.
2. Settings audit records use a dedicated store and are merged into the
   existing Activity Log API and page.
3. Each registered setting owns an allowlisted, typed before/after
   representation. V1's retention setting records only bounded policy values
   and schedule timestamps.
4. Only successful committed changes create Settings audit events. Failed or
   unauthorized attempts are written to server-side security logs instead.

## Authorization and request boundary

- Flask remains authoritative for active-session checks, Super Admin
  authorization, CSRF, password reauthentication, input validation, and
  database access. Browser code never accesses Supabase.
- The exact APIs are:
  - `GET /api/superadmin/settings/audit-retention` — read the active and any
    pending policy.
  - `POST /api/superadmin/settings/audit-retention/preview` — preview the
  impact of a valid proposed period.
  - `POST /api/superadmin/settings/audit-retention` — confirm a policy change.
- Add each endpoint to the central Flask role matrix as Super Admin-only.
  Mutating and preview POSTs require the existing CSRF token.
- Use the existing `{ "data": ... }` / `{ "error": "..." }` response
  convention and `snake_case` fields. The read response contains
  `active_days`, nullable `pending_days`, nullable UTC `pending_effective_at`,
  and `revision`. The preview request contains `retention_days`; its response
  contains `current_days`, `requested_days`, `affected_count`, `held_count`,
  UTC `effective_at`, UTC `cutoff_at`, `revision`, UTC `previewed_at`, and an
  opaque `preview_receipt`. `affected_count` includes held events and
  `held_count` is its distinct-event subset. The preview is an impact count and
  cutoff, not a disclosure of individual audit rows, IDs, digests, or hold
  references.
- The change request contains `retention_days`, `password`,
  `expected_revision`, `mutation_id`, and, when creating or replacing a
  shortening, `preview_receipt`. Do not accept client-supplied impact counts.
  Flask computes a request digest from the validated actor ID, target,
  expected revision, and preview receipt; it excludes the password and
  mutation ID. The response contains `changed`, the committed policy state,
  and the committed `event_id` when a change occurred. A stale revision,
  expired or changed preview, or conflicting mutation-ID reuse returns `409`
  without changing the policy. A no-op returns `changed: false` and creates no
  audit event.
- The change request requires the current Super Admin's password. Verify it
  through the existing authentication provider, require the reauthenticated
  profile ID to match `current_user.id`, and immediately sign out the isolated
  temporary Supabase Auth session using local scope. If sign-out fails, fail
  the mutation closed. Passwords and temporary tokens are never persisted,
  returned, or logged.
- The database RPC independently checks that the supplied actor ID still
  belongs to an active Super Admin profile and derives the actor name and role
  snapshot from `profiles`. The actor ID is obtained only from Flask's
  revalidated session, never from request data. The server-only Supabase key
  and RPC boundary are trusted to represent that Flask actor; they are never
  sent to the browser.
- Validate request shapes and values in Flask and recheck policy invariants in
  Postgres. Never trust client-supplied actor identity, role, summary, preview
  count, revision, or mutation identifier as authorization.
- Reject booleans as day or revision values in Flask. Database parameters
  reject fractional days and enforce the same range.
- Settings and Activity Log responses use `Cache-Control: no-store`. Return
  generic errors; never expose SQL, provider messages, or stack traces.

## Retention policy

- Accept only whole-day values from **180 through 1,095** inclusive. The
  initial default is **365 days**.
- Enforce the same bounds and whole-number rule in the frontend and Flask;
  Postgres also rejects fractional and out-of-range values.
- Every policy change requires password reauthentication and CSRF validation.
- Before shortening the currently effective policy, require an impact preview.
  Flask signs an opaque receipt bound to the actor, proposed period, effective
  policy revision, predicted effective/cutoff timestamps, distinct affected
  event set, held subset, and a five-minute expiry. The receipt contains no
  event IDs and is not an authorization credential.
- Use the database clock and rolling 24-hour days. For a proposed shortening,
  preview the policy at `previewed_at + 7 days`; `cutoff_at` is that timestamp
  minus the requested days. An event is eligible at the exact boundary when
  its server-generated `occurred_at <= cutoff_at`. `affected_count` counts
  distinct events with
  `effective_at - current_days * 24 hours < occurred_at <= cutoff_at`; this is
  the set newly eligible under the requested period compared with the current
  effective retention at that same future timestamp. `held_count` counts the
  subset with at least one active hold.
- On confirmation, the RPC calculates the actual `effective_at` as its
  database transaction time plus seven days and recomputes the affected set,
  held subset, and digest under transaction coordination. If either set or
  counts differ from the signed preview receipt, return `409` and require a
  fresh preview. This detects substitutions even when the count is unchanged.
- A shortening takes effect **seven days after the successful confirmation**.
  Until then, the previous effective period remains in force for reads and
  cleanup. The confirmation response and Activity Log detail show the
  authoritative effective date. A preview receipt expires after five minutes;
  a receipt close to expiry may require a fresh preview.
- A retention increase applies immediately. While a shortening is pending, an
  authorized change back to the active period or longer cancels the pending
  shortening immediately. A different shorter target replaces the pending
  target and starts a fresh seven-day grace period; resubmitting the identical
  pending target is a no-op and does not restart the clock. Once the pending
  effective timestamp is reached, it is active regardless of cleanup-job
  timing.
- Revisions are monotonic policy-state versions. Explicit changes, pending
  cancellation, and pending replacement advance the revision. A scheduled
  activation advances the *effective* revision once at its timestamp to the
  `pending_activation_revision` assigned when the target was scheduled; reads
  and RPCs report that revision even if cleanup has not run. The next write may
  materialize the already-effective state without counting activation twice.
- A no-op does not create a `settings.changed` event. Mutation IDs are UUIDs
  scoped to the actor and claimed atomically. A matching retry replays its
  original committed response before checking the now-stale revision; reuse
  with a different digest conflicts. Persist receipts for successful changes
  and no-ops, retain them independently of event cleanup, and retain them
  indefinitely in V1. A failed/stale request does not claim its ID; after a
  conflict, the client obtains a fresh preview and uses a new ID.
- The existing Activity Log session retention remains 30 days and is unchanged.
  Settings audit writes and reads do not depend on
  `ICARE_ACTIVITY_LOG_ENABLED`.

## Event storage and privacy

Use local Postgres tables for:

- `app_settings`: registered app setting values and revisions. V1 registers
  only `settings_audit.retention_days`; its value contains the active period and
  optional pending period/effective timestamp, effective revision, and pending
  activation revision.
- `settings_audit_events`: committed change records with database-generated
  UTC time, event and mutation IDs, actor ID/name/role snapshots, action key
  `settings.changed`, setting key, typed before/after values, and the minimum
  mutation reference needed to associate a committed change with its replay
  receipt. Application roles cannot update or delete these rows.
- `settings_audit_mutations`: actor-scoped mutation IDs, request digests, and
  original responses for committed changes and no-ops. These receipts have no
  foreign key to the event row, so replay remains deterministic after the
  event reaches its retention cutoff.
- `settings_audit_investigation_holds`: an event-to-opaque-investigation-ID
  association. A row with no `released_at` is an active hold. An event can
  have multiple associations; any active association protects the event and
  held counts count distinct events, not hold rows.
- `settings_audit_cleanup_runs`: UTC cleanup time, deleted count, applied
  retention period and policy revision, deletion cutoff, and count of distinct
  held candidates excluded.

The investigation-hold table is only an association, not an investigation or
case-management feature. V1 has no hold UI or application write path; only a
trusted database-owner security workflow outside Flask may add or release
holds. An active hold excludes its event from automatic deletion; previews
count such events in `affected_count` and separately in `held_count`, without
revealing the investigation reference. Releasing a hold is a one-way transition
represented by setting `released_at`; the investigation ID is immutable and no
application role may alter hold records. Policy preview rechecks and cleanup
serialize against hold-table writes so a hold committed before the operation
is honored. Released hold associations are removed only when their parent
audit event is deleted by retention cleanup.

Never store or return passwords, tokens, credentials, environment secrets, raw
request bodies, full IP addresses, user-agent strings, arbitrary client
summaries, or unrelated personal data in Settings audit events. The server
generates each displayed change summary from the registered setting key and
typed before/after values.

## Database access and cleanup

- Enable RLS on every new table in `public`. Direct `anon` and `authenticated`
  access is denied. Flask uses only narrowly granted server RPCs and has no
  direct table DML path.
- Application roles cannot update or delete audit events. The scheduled
  retention cleanup is the only application-managed deletion mechanism.
- Event `occurred_at` is generated by the database and is the only retention
  clock. All policy days are rolling 24-hour periods, calculated with one
  database timestamp per operation. An event is expired at the inclusive
  boundary `occurred_at <= operation_time - retention_days * 24 hours`.
- A due pending period becomes effective by timestamp, independently of the
  hourly cleanup schedule. Reads, previews, mutations, and cleanup all use the
  same database function to resolve the effective policy. Before the due
  timestamp, reads return the old active period and pending target; at/after
  it, they return the target as active, no pending target, and the preassigned
  `pending_activation_revision`, even if the stored row has not yet been
  materialized. A later write may materialize that state without incrementing
  it again. The job does not perform an unaudited policy promotion.
- The hourly cleanup locks hold writes while it selects and deletes expired,
  unheld events. It writes the run record and actual deleted/held counts in the
  same transaction as deletion; a failure to record the run rolls deletion
  back. Cleanup-run rows are small operational evidence and are retained
  indefinitely in V1.
- The cleanup function is owned and executable only by the `postgres` job
  principal used by `pg_cron`; it is not executable by browser roles or the
  Flask `service_role`. The scheduled job runs as its owner.
- Settings list/detail reads and policy reads use narrow Flask-mediated RPCs.
  The Settings audit tables are not directly readable by browser roles or the
  Flask `service_role`.
- Settings mutation RPCs use a locked `search_path`, explicit table
  qualification, minimal grants, an atomic unique mutation claim, a row-locked
  revision compare-and-update, and atomic setting-plus-event/receipt writes.
  Matching retries are resolved before revision validation. Direct table
  grants are not a fallback.
- No cleanup or policy change touches `portal_activity`; its existing session
  cleanup remains independent.

## Activity Log integration

- Merge `settings.changed` records with existing session events in the existing
  Super Admin Activity Log. Each item has a `source` discriminator (`session`
  or `settings`); the stable total order is descending database timestamp,
  descending source, then descending event UUID. The cursor encodes that full
  tuple. Use a source-aware keyset cursor so records are not repeated or
  skipped across pages.
- The merged list response contains `events` and `next_cursor`. Session
  entries keep their existing 30-day visibility; Settings entries use their
  independent effective retention window. Load older pages so the shorter
  session window cannot hide older Settings audit events.
- Preserve session-event fields and controls. Only `source: "session"` items
  can expose session actions, and the session-revocation endpoint remains
  limited to session login rows. Settings events never expose a revoke, clear,
  or delete control.
- Show the actor, setting label, generated summary, and timestamp in the list.
  Details may show only the registered typed before/after values and effective
  date. Settings audit event detail never exposes session metadata.
- Use a distinct Settings detail route so UUID collisions across sources cannot
  select the wrong record. Keep all list and detail access Super Admin-only,
  Flask-mediated, and `no-store`. Settings events remain available when
  session activity capture is disabled.

## Security-attempt logging

Rejected or failed security-sensitive actions do not enter
`settings_audit_events`. Record safe, fixed event codes in server-side Flask
security/application logs for unauthorized access (including requests denied
by the central role matrix), invalid CSRF, malformed or out-of-range retention
input, failed or mismatched password reauthentication, temporary-session
sign-out failure, expired or stale impact preview, stale revision, conflicting
mutation replay, and storage failure. Log only fixed event codes and safe
request correlation metadata. Do not include passwords, request bodies,
proposed values, preview receipts, SQL, tokens, full IP addresses, or provider
error text.

## Acceptance criteria

- Flask tests prove exact Super Admin authorization, CSRF enforcement,
  password reauthentication, reauthenticated actor matching, and immediate
  isolated local-scope temporary-session sign-out; a sign-out failure prevents
  mutation. Denied requests do not access the store.
- Frontend and Flask tests reject non-integers and values below 180 or above
  1,095; Postgres tests enforce the same range.
- Database tests prove setting-plus-audit atomicity, actor revalidation,
  serialized compare-and-update, actor-scoped idempotent replay including
  no-ops, conflicting replay rejection, and replay after event cleanup.
- Tests reject boolean/fractional day values and invalid revisions, mutation
  IDs, and preview receipts at the API/database boundaries.
- Database tests prove the signed preview is bound to actor, target, revision,
  effective date, exact affected set, held subset, and expiry; a changed set is
  rejected even when its count is unchanged.
- Tests prove a retention increase is immediate, a shortening is pending for
  seven full days after confirmation, activation is independent of cleanup
  timing, an identical pending target does not restart grace, and a later
  increase can cancel a not-yet-effective shortening.
- Database-role tests prove browser roles cannot read or write new tables or
  execute privileged RPCs, and the server role cannot directly mutate audit
  rows or execute cleanup. The `pg_cron` cleanup runs under its `postgres`
  owner and not as Flask.
- Cleanup tests prove expired unheld records are deleted, active-hold records
  are excluded, concurrent hold writes cannot race deletion, cleanup time,
  count, applied policy and revision are recorded, and failed run-record
  insertion rolls deletion back.
- Session cleanup cannot delete Settings audit records. Settings audit works
  with session-activity capture disabled.
- Activity Log tests prove stable source-aware ordering and pagination, safe
  Settings detail, and session-only controls without changing session-event
  behavior or hiding Settings events behind the 30-day session window.
- Security log tests prove failed and unauthorized attempts are recorded
  separately without passwords, raw payloads, or secret values.
- All implementation and verification use local Supabase only. No hosted
  database change or deployment is authorized.

## Boundaries

- **Always:** Flask owns authorization, CSRF, password confirmation, validation,
  and database access. Settings values and events stay in local Postgres. A
  mutation cannot succeed without its audit event.
- **Ask first:** hosted database changes, deployment, a new external service,
  expanded audit data, or changes to existing Activity Log session retention
  or access.
- **Never:** let session-activity capture disable Settings auditing; allow
  application-role audit edits or deletes; bypass the scheduled cleanup;
  expose secrets or direct database access to the browser; or report an
  unconfirmed mutation as successful.
