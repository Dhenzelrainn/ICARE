# Spec: Live Activity Log and Session Management — V1

Status: approved for local implementation. See [live portal capability map](CAPABILITY-MAP-live-portal-features.md).

## Objective

Give Super Admins a live security activity view on the normal localhost app. Show who acted, what they did, and when, including successful sign-in, sign-out, and administrative session revocation. Capture new events only; do not reconstruct login history the system did not record.

## Implementation contract

- Flask owns authentication, role checks, CSRF, and session enforcement. Persist audit records in local Supabase with restricted access. Use the existing server-side session storage. React uses existing shadcn/ui table, button, and dialog primitives inside the existing Super Admin shell.
- Store server-generated UTC timestamps and show a timezone with displayed times. The list never includes a full IP; only the protected **View** dialog can request it. Use a trusted server-observed address and best-effort browser/device category; an exact device name may be unavailable. Show approximate location only if a trusted existing source provides it, otherwise show unavailable. Do not call an external IP lookup service.
- Retain login metadata for 30 days. Enforce expiration on reads and implement and test a deletion job. Do not store passwords, tokens, raw request payloads, or reusable session credentials in audit rows.
- Merge committed Settings audit events into this Super Admin Activity Log as specified in [`SPEC-settings-audit.md`](SPEC-settings-audit.md). Keep Settings audit storage and retention separate from `portal_activity`: the former defaults to 365 days (allowed 180–1,095) and is not controlled by `ICARE_ACTIVITY_LOG_ENABLED`; the latter remains 30 days and retains its current toggle behavior.
- Each list item carries a `source` discriminator (`session` or `settings`). Order by server-generated UTC timestamp descending, source descending, then UUID descending; paginate with a keyset cursor containing that full tuple. Return `{ "data": { "events": [...], "next_cursor": null } }`. Session queries keep the 30-day window; Settings queries use the effective audit-retention window, so session volume cannot hide older Settings events.
- Preserve the existing session event fields and session actions. Only session-source login rows may expose the existing revoke action. Settings events show the actor, registered setting label, server-generated change summary, and timestamp; their details expose only the approved typed before/after values and use a source-specific detail route. Never expose revoke, clear, or delete controls for Settings events, and do not add session metadata to them.
- When session activity capture is disabled, the Activity Log still serves Settings audit events. A failure to read a required event source returns an unavailable response rather than silently presenting a partial merged history.
- **Log out session** requires confirmation and a CSRF-protected request. Recheck actor, target role, and active session server-side. Revoke exactly one selected session belonging to another Admin or Teacher. Reject self, Student, and Super Admin targets. Treat repeat revocation safely. Do not report success until the selected session is rejected on its next protected request; verify that a second session for the same account remains valid.
- The activity log must have loading, empty, and unavailable states. Preserve existing pages, role permissions, and navigation destinations. Keep fixture-only sign-in separate from the real app.
- If either event source is unavailable, return the existing unavailable response rather than a partial merged page. Settings detail IDs are resolved through a separate source-specific route so a UUID collision cannot select a session event.

## Structure and conventions

Keep Flask authorization beside the existing role policy and keep storage access separate from page rendering. Version any local schema changes in `supabase/migrations/`; keep Flask tests in `tests/`, database tests in `supabase/tests/`, and the React page and its tests in `frontend/src/`. Use action keys such as `session.revoked` and base decisions on server-side role checks rather than client-supplied labels.

## Verification commands

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
supabase test db
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
.\.venv\Scripts\python.exe supabase\tests\verify_role_read_matrix.py --activity
```

Verify in a browser with disposable local accounts: one Super Admin, one user with two eligible sessions, and unauthorized roles. Check login timestamps, dialog restrictions, expiry, revocation isolation, CSRF denial, and representative existing portal routes. Check keyboard access and responsive layout.

## Local activation

After applying the migration to the local stack, set `ICARE_ACTIVITY_LOG_ENABLED=1` in the Flask process environment or local `.env` and restart Flask to capture session activity. Sign out and back in to start recording an existing browser session. The activity view is at `/super_admin/activity-log`. Newly tracked sessions remain subject to the revocation check; turning the feature off is not a way to restore a revoked session. The hourly local PostgreSQL retention job removes expired session rows, and reads exclude them as soon as they expire. Settings audit capture and display remain enabled independently.

## Boundaries

- Always: use real local data, minimize metadata exposure, preserve existing authorization, and leave unrelated legacy features unchanged.
- Ask first: hosted database changes, deployment, external data services, or broadening session-revocation privileges.
- Never: send full IPs in list responses, store credentials in audit rows, revoke all of a user's sessions through this action, or use fixture data as real records.
