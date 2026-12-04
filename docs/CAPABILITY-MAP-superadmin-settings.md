# Capability Map: Super Admin Settings

Status: approved base map on 2026-12-01; `settings-platform`,
`settings-audit`, `settings-general`, and `settings-notifications` are
implemented and locally verified; the Notifications implementation was
completed on 2026-12-03. Other child modules remain pending.
Scope: Super Admin Settings in the normal local Flask/React app. Do not change
hosted Supabase state or deployment.

| Module id | Responsibility | Depends on |
| --- | --- | --- |
| `settings-platform` | Exact Super Admin Settings page host and route; shared server-side validation and durable persistence contract for app-managed, non-secret settings. | `react-host`; existing Flask authentication, role matrix, and CSRF; local Supabase Postgres |
| `settings-audit` | Extend the existing Activity Log end-to-end to record privileged Settings changes, without secret values. V1 includes Super Admin-controlled Settings audit retention: default 365 days, 180–1,095 whole-day range, password confirmation, affected-record preview, and a 7-day grace period before shortening. A mutation must not succeed unless its audit record commits in the same Postgres transaction. Settings auditing must not be disabled by the session-activity capture toggle. | `settings-platform`; existing Activity Log schema, API, page, and retention |
| `settings-general` | Read-only application identity and runtime information, plus truthful language, date, and time display metadata. Use existing sources only; no persistence or editable regional preferences without consistent app-wide support. | `settings-platform`; Flask runtime configuration and document-language metadata |
| `settings-notifications` | Per-Super-Admin preferences and in-app delivery of Settings audit-retention-change alerts in the existing Dashboard Notifications disclosure. Other event types remain visibly Coming soon. Personal preference toggles are not Settings audit events; a retention mutation, its audit event, and eligible alert rows commit atomically. | `settings-platform`, `settings-audit`; existing Super Admin Dashboard and profile lifecycle |
| `integration-status` | Read-only, coarse configured/health status for Supabase and Redis. No credentials, secret values, or editable deployment configuration. | `settings-platform`; server runtime configuration and bounded health checks |
| `security-policies` | Editable server-enforced absolute session lifetime, idle timeout, per-account failed-login threshold, and temporary lockout; preserve the existing per-IP login limit. Initial defaults: 24-hour lifetime, 30-minute idle timeout, 5 failed attempts, and 15-minute lockout. Candidate bounds: 1–24 hours, 5–60 minutes (idle no longer than lifetime), 3–10 attempts, and 5–30 minutes. Password and MFA policy editing is deferred. | `settings-platform`, `settings-audit`; Flask/Supabase authentication and session lifecycle; shared Redis rate-limit store |
| `maintenance-mode` | Manual and scheduled maintenance in Asia/Manila. Enforce the block server-side across Admin, Teacher, and Student pages, APIs, and writes; explicitly account for public learning-game routes. Super Admin bypasses the block. | `settings-platform`, `settings-audit`; Flask request and authorization boundary; public-route inventory |
| `privacy-notice` | Draft, preview, publish, and version history for the Privacy Notice. The audience and delivery surface must be defined before publish behavior is considered complete. | `settings-platform`, `settings-audit`; approved notice audience and delivery surface |
| `retention-policies` | Edit approved existing retention periods and apply one policy consistently to reads, cleanup jobs, and related stored files. Initial documented periods: Activity Log 30 days; resolved Help & Feedback reports 180 days from latest resolution; messages 365 days from `sent_at`. Provide an impact preview, recheck it at confirmation, and require confirmation. | `settings-platform`, `settings-audit`; each approved data store, read path, cleanup job, and applicable private Storage cleanup |
| `privacy-request-scope` | Produce and approve the inventory of datasets, identifiers, ownership, shared-record treatment, and attachment/copy handling eligible for individual privacy requests. This is a scope gate, not a bulk-action feature. | Existing data owners and product/privacy decisions, including `docs/PRODUCT.md` |
| `privacy-requests` | Per-individual export, deletion, or anonymization with preview and confirmation; no bulk action. Exclude child, family, and attendance data until separately approved. Do not operate until `privacy-request-scope` is approved. | `settings-platform`, `settings-audit`, `privacy-request-scope`; approved data stores and ownership map |

## Settings navigation rollout

The approved Phase 1 UI displays these categories in order: General, Security &
Access, System Operations, Data Management, Integrations, and Notifications.
The implemented `settings-general` module makes General a read-only information
section; the existing `settings-audit` retention control remains in Data
Management. General is the default section, and implemented sections have real
same-page destinations. Security & Access, System Operations, and Integrations
remain non-interactive “Coming soon” labels until their owning implementations
ship. Notifications is a real same-page destination; only retention-change
alerts are functional, and unsupported event types remain “Coming soon”. The
labels do not promise completed controls, routes, integrations, or data.

The category names are presentation only and do not create new capability
modules. Notifications is now a real same-page destination for the
retention-change preference; unsupported event types remain non-interactive
“Coming soon” rows. This does not move or duplicate the existing Announcements
workflow or authorize email, SMS, or push providers.

## Build order

1. `settings-platform`
2. `settings-audit` and `settings-general`
3. `settings-notifications`, after `settings-audit` and the Super Admin Dashboard
4. `integration-status`
5. `security-policies`, `maintenance-mode`, and `privacy-notice`
6. `retention-policies`, after its policy source and all affected enforcement paths are identified
7. Approve `privacy-request-scope`, then specify and build `privacy-requests`

The read-only modules may be developed in parallel after the platform. Any
module that changes privileged state depends on `settings-audit`.

`access-overview` was removed from this Settings roadmap on 2026-12-01. The
Dashboard already shows user counts, and a hardcoded count plus static role
summary and links would duplicate existing information without adding live data.

## Shared boundaries

- Flask remains authoritative for authentication, session enforcement, CSRF,
  authorization, validation, and database access. Every API request is checked
  server-side against the active Super Admin role.
- Enable the existing Super Admin Settings navigation placeholder; do not add
  Settings destinations to other roles or change unrelated navigation.
- Keep Settings data in the local Supabase/Postgres environment for development
  and verification. Do not read or change hosted database state.
- Environment-managed credentials and deployment secrets remain server-side and
  are never returned to the browser.
- Use the project-root `DESIGN.md` for any UI work. Do not copy another
  product's branding or visual theme.
- Announcements remain owned by the existing Announcements page.
  Super Admin operational alerts are owned by `settings-notifications` and
  remain separate in storage, APIs, and UI.
- Out of scope: editable role permissions; password/MFA editing; UI-based secret
  management; child/family/attendance retention or privacy actions; bulk privacy
  actions; email/SMS integrations.

## Decisions still needed in module specs

- Which maintenance scheduling semantics are supported (scheduled start and
  end, manual activation with automatic end, or both), and which public routes
  are explicitly exempt.
- Which audiences and portal surfaces receive a published Privacy Notice.
- How session lifetime and idle clocks interact with Supabase token refresh;
  exact lockout window/reset behavior and the response to a Redis outage.
- How the retention controls treat session metadata or messages involving
  Student accounts and reports submitted through the shared Student/Parent
  account. Settings audit retention is defined in
  [`SPEC-settings-audit.md`](SPEC-settings-audit.md).
- Which datasets and linked identities are eligible for individual export,
  deletion, or anonymization, including shared messages and stored attachments.
