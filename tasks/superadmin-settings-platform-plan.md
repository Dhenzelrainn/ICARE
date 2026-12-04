# Implementation Plan: Super Admin Settings Platform

Status: protected host, durable local settings store, and audit retention are
implemented; Settings UI Phase 1 layout approved on 2026-12-02; SPF-06
integration verification is complete.  
Source spec: [`docs/SPEC-settings-platform.md`](../docs/SPEC-settings-platform.md)  
Capability map: [`docs/CAPABILITY-MAP-superadmin-settings.md`](../docs/CAPABILITY-MAP-superadmin-settings.md)  
Task list: [`superadmin-settings-platform-todo.md`](superadmin-settings-platform-todo.md)

## Overview

Add the protected Super Admin Settings host and shared server-side settings
foundation. Flask continues to own authorization, CSRF, validation, and database
access. Settings will use local Supabase Postgres, never browser-direct access or
environment-secret editing. This plan is for `settings-platform` only; every
other capability remains behind its own spec and approval.

Do not expose setting mutations outside the approved `settings-audit` contract.
For V1, that contract permits only the registered audit-retention setting and
requires the value and its audit record to commit in one Postgres transaction.

## Approved Settings UI Phase 1

This UI phase is distinct from the numbered platform-foundation phases below.
It applies the user-approved reference layout without adding a new Settings
capability:

- Show General, Security & Access, System Operations, Data Management,
  Integrations, and Notifications in that order.
- Make Data Management the active section and keep the existing audit-retention
  UI and behavior there.
- Show the other five categories as non-interactive “Coming soon” labels, not
  links, buttons, empty destination pages, or placeholder controls.
- Use existing shadcn/ui primitives and ICARE design tokens; reflow for mobile
  and preserve accessibility.
- Do not change Flask routes, APIs, persistence, authentication, or business
  rules. No new provider or API key is required for this phase.

Implementation task: `SPF-07` in
[`superadmin-settings-platform-todo.md`](superadmin-settings-platform-todo.md).

## Architecture decisions

- Route only the exact approved `/super_admin/settings` document through the
  existing protected Flask React host. Add explicit Super Admin role-matrix and
  React route entries; do not add a catch-all route.
- Enable only the existing Super Admin Settings navigation placeholder. Keep
  other role navigation and all unrelated destinations unchanged.
- Keep feature-owned keys and validation rules explicit. The platform must not
  expose a generic endpoint that accepts arbitrary key/value updates.
- Use local Supabase Postgres for durable app-managed setting values. New
  exposed-schema tables require RLS and deny direct `anon` and `authenticated`
  access. Keep all migrations additive and local-only.
- Use the `app_settings` table and a narrow server-only Postgres RPC for the
  approved registered retention setting. The same transaction inserts its
  `settings_audit_events` record. No direct table write path is exposed.
- A shortening preview uses a five-minute Flask-signed receipt bound to the
  authenticated actor, effective revision, target, projected cutoff, exact
  affected-event digest, and held subset. The mutation RPC recomputes the exact
  set under coordinated locks; counts alone are not sufficient.
- Policy effective time is determined by the database clock, not cron
  execution. The logical effective revision advances at the pending timestamp,
  and cleanup consumes the same resolved policy without an unaudited
  `app_settings` promotion.
- Claim actor-scoped mutation IDs atomically and replay committed changes and
  no-ops before checking stale revisions. Keep receipts independent of event
  deletion so retries remain deterministic.
- Serialize preview confirmation and scheduled cleanup against trusted
  investigation-hold writes. Record actual deletion counts, hold exclusions,
  cutoff, and policy revision atomically with each cleanup run.
- Merge Activity Log sources with a source discriminator, deterministic
  timestamp/source/UUID ordering, keyset pagination, and source-specific
  detail routes. Session actions remain session-only.
- Match project conventions: Flask tests in `tests/`, database assertions in
  `supabase/tests/`, React pages/tests in `frontend/src/`, exact route mapping,
  `snake_case` API fields, and the existing `{ "data": ... }` / `{ "error":
  "..." }` response shapes.
- Follow project `DESIGN.md`; do not introduce a new visual theme or change
  shared shell behavior.

## Task list

See [`superadmin-settings-platform-todo.md`](superadmin-settings-platform-todo.md)
for acceptance criteria, verification commands, dependencies, and likely files.

### Platform Phase 1: Close the initial page state

- SPF-01: Show a truthful empty state until child modules are approved and
  implemented. This platform-foundation checkpoint is complete; the later
  approved UI Phase 1 above supersedes the empty-hub presentation by showing
  non-interactive “Coming soon” category labels.

### Platform Phase 2: Protected host and navigation

- SPF-02: Add the exact Flask document route and Super Admin authorization.
- SPF-03: Add the exact React route and Settings page shell.
- SPF-04: Enable the existing Super Admin Settings navigation item.

### Platform Phase 3: Durable settings and audit foundation

- SPF-05: Add the local settings store and database policy through the approved
  atomic audit boundary.

### Platform Phase 4: Settings audit and retention

- Implement the audit-event store, retention policy, impact preview,
  password-confirmed update, seven-day grace period, and scheduled cleanup.
- Merge Settings events into the existing Activity Log without changing its
  30-day session retention.

### Platform Phase 5: Integration verification

- SPF-06: Verified routes, store boundary, regression behavior, and responsive
  UI. See the dated verification record in the task list.

### Checkpoint: Protected host

- [x] Only the exact approved path serves the Settings page.
- [x] Anonymous and non-Super Admin requests remain denied; unrelated routes
  and navigation remain unchanged.
- [x] No settings mutation endpoint or unaudited write path is exposed.

### Checkpoint: Durable foundation (complete)

- [x] Local Postgres persistence and direct database-role denial are tested.
- [x] Atomic setting-plus-audit behavior is tested, including rollback on audit
  insertion failure.
- [x] The full Python suite (396 tests) and full local database suite (19 files,
  584 tests) pass.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| The current Activity Log schema/API is session-event-specific and its store is conditionally enabled by `ICARE_ACTIVITY_LOG_ENABLED`. | Settings changes could be committed without an audit event or become unavailable when session logging is off. | Keep Settings audit in its own store and outside the session toggle; test atomic persistence and merged display. |
| A preview count can match after the affected event set or hold state changes. | A shortening could be confirmed against a different set than the Super Admin reviewed. | Use a short-lived signed receipt with an exact set digest, actor/target/revision binding, and an in-transaction recomputation. |
| Pending activation, revision changes, and cron cleanup can run at different times. | The retention period or stale-write checks could depend on job delays, or create an unaudited setting mutation. | Resolve the effective policy from database timestamps in every read/write/cleanup path; schedule activation logically rather than promoting the row in the job. |
| Hold creation can race with cleanup. | A held event could be deleted based on a stale hold check. | Serialize hold writes with cleanup using a database lock and recheck active holds before deletion. |
| The merged Activity Log has two ID namespaces and different retention windows. | Tied timestamps, UUID collisions, fixed session limits, or session controls could hide or target the wrong Settings event. | Add a source discriminator, deterministic keyset pagination, source-specific details, and enforce session-only actions. |
| Mutation retries can arrive after a successful commit or after the event is cleaned up. | A retry could duplicate a change or return a different outcome after checking a stale revision. | Atomically store actor-scoped request digests and original responses, including no-ops, and replay before revision checks. |
| Future Settings categories could imply that unimplemented controls are available. | Users could mistake placeholders for working settings. | In SPF-07, keep Data Management as the only active section and render the other categories as non-interactive “Coming soon” labels. |
| `public` is exposed through the local Supabase Data API by default. | A new table could be readable or writable from browser roles if grants/RLS are wrong. | Test grants and RLS with local database roles; do not rely on Flask authorization alone. |
| Existing working-tree changes and migration history are extensive. | Broad edits or an accidental remote/reset operation could damage unrelated work. | Restrict changes to the task's listed files; inspect migration state before schema work; use local additive migrations only; never reset or link to hosted Supabase. |
| A previous local database run recorded an unrelated timetable assertion failure. | A baseline failure may be mistaken for a Settings regression. | The current full local database suite passes (19 files, 584 tests); do not weaken unrelated assertions if the prior failure recurs. |

## Open questions and gates

- `settings-audit` is approved. Implement only its registered retention key;
  the existing Activity Log event schema remains insufficient as the audit
  store.
- Policy-specific database-unavailable behavior belongs to each owning module
  spec; this platform must not substitute undocumented defaults.
