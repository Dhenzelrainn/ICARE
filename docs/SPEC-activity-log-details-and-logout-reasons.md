# Spec Delta: Activity Log Details and Logout Reasons

Status: approved for local implementation

Extends [SPEC-activity-log.md](SPEC-activity-log.md). All existing
authorization, privacy, retention, and session-revocation requirements remain in
force.

## Objective

Refine the Super Admin Activity Log to match the supplied interaction references
and let Super Admins inspect both login and logout events without exposing
session controls for a session that has already ended.

## Current behavior

- The role filter sits at the start of the table toolbar.
- Only login rows have a View action and details response.
- The audit store records login metadata and distinguishes ordinary logout from
  remote session revocation, but it does not persist a logout reason.
- Login metadata contains only a coarse browser and device/platform category.
  Sign-in channel, severity, operating-system version, and approximate location
  are not recorded.

## New behavior

- Right-align the role filter above the table. Keep filters for Admin, Teacher,
  and Students; “All roles” continues to include Super Admin events.
- Align table headers and values consistently, use readable row spacing and
  separators, and retain bounded horizontal scrolling on narrow screens.
- Use the existing shadcn/ui Dialog, Button, Select, and Table primitives with
  the iCare visual tokens. View and Close use the accessible iCare primary blue
  (`#004085`).
- Provide View for every activity event. The details dialog shows available
  event information and metadata from the related login event when present.
  Full IP addresses remain available only through the protected details
  endpoint; list responses never contain them.
- Show the remote “Log out session” action only for an active login event whose
  server-provided `can_revoke` value is true. A logout or revoked event has no
  session-ending action.
- Persist a server-determined logout reason:
  - `manual_logout`: the authenticated user submits `/logout`.
  - `inactivity_timeout`: the existing 12-hour stale-session check closes the
    session.
  - `forced_logout`: a Super Admin revokes one eligible session.
  - `session_expired`: the auth provider explicitly identifies expiry.
  - `unknown`: the close is known but its cause cannot be identified safely.
- Do not accept the reason from the browser. If an auth-provider failure is
  ambiguous, record `unknown`, not `session_expired`.
- Show only metadata the system actually has. Use the stored coarse
  browser/device-platform values; identify unrecorded sign-in channel, severity,
  OS version, and location as unavailable. Do not add external lookups or new
  metadata collection in this change.
- Preserve 30-day retention, protected role access, CSRF checks, and the current
  one-session remote-revocation policy. Add a local migration; do not apply it to
  a hosted database.

## Success criteria

- Every event row opens View details, including logout and revoked rows.
- Only an eligible active login shows a remote logout action; the server remains
  authoritative and rechecks eligibility.
- Details show the correct reason for manual logout, inactivity timeout, forced
  logout, and explicit provider expiry; ambiguous causes show `unknown`.
- Full IP remains absent from list responses and available only to an
  authorized Super Admin details request.
- Tests cover reason classification, one-time inactivity closure, linked
  metadata access, role/CSRF protections, and the UI states and actions.
- The Activity Log remains usable by keyboard and at mobile widths, with
  interactive controls at least 44px high.

## Boundaries

- Always: keep Flask authoritative; derive reasons server-side; retain the
  existing 30-day limit and eligible-session checks; use real stored data.
- Ask first: hosted database changes, external location services, or any change
  to the inactivity threshold or remote-logout permissions.
- Never: include full IP in list responses, infer an exact cause from an
  ambiguous auth error, or expose a logout action for an ended session.
