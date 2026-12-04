# Implementation Plan: Super Admin Operational Notifications

Status: approved and implemented locally; SN-01 through SN-09 are complete.
Local verification was completed on 2026-12-03.  
Source spec: [`../docs/SPEC-settings-notifications.md`](../docs/SPEC-settings-notifications.md)  
Capability map: [`../docs/CAPABILITY-MAP-superadmin-settings.md`](../docs/CAPABILITY-MAP-superadmin-settings.md)  
Task list: [`superadmin-settings-notifications-todo.md`](superadmin-settings-notifications-todo.md)

## Overview

Add per-Super-Admin preferences for the one supported operational alert,
atomically create recipient-scoped alerts with committed audit-retention
changes, and expose them in Settings and the existing Dashboard Notifications
disclosure. All delivery stays in-app. Unsupported event rows remain
non-interactive “Coming soon” items.

This module is deliberately not a generic notification system. Announcements
remain separate, and the existing Settings audit event and mutation contracts
remain retention-specific.

Do not modify the broader, incomplete `tasks/plan.md` or `tasks/todo.md`.
Notifications uses feature-owned task files, matching the existing
Super Admin Settings plans.

## Architecture decisions

- Keep preference and alert data in local, feature-owned Postgres tables behind
  narrow Flask-mediated RPCs. Browser roles receive no table access.
- Enable RLS and revoke direct table access from browser roles and Flask's
  `service_role`; grant only the minimum `EXECUTE` on narrowly scoped RPCs to
  `service_role`. Privileged functions use a locked `search_path`, qualified
  objects; every client-callable RPC independently validates the active actor.
- Backfill one enabled-by-default preference for every existing Super Admin
  profile, including inactive profiles. Create a default row when a profile is
  created as or first assigned the Super Admin role. Preserve preferences and
  delivered alerts through status/role changes; delete preferences on profile
  deletion and alerts on profile or source-event deletion. Treat a missing row
  for an active Super Admin as an integrity failure.
- Preference APIs derive the profile ID from Flask's active Super Admin
  session. A preference update is an idempotent absolute boolean set and is
  not a Settings audit event.
- Store one notification per eligible recipient and source audit event.
  Enforce unique `(source_event_id, recipient_profile_id)` and cascade deletion
  from either the source event or recipient profile.
- Extend the existing retention-apply RPC through a new additive migration.
  On its newly applied mutation path only, evaluate active profiles in UUID
  order, locking each profile before its preference row. Preference writes
  lock the authenticated profile before the preference row. For each profile,
  whichever operation obtains the locks first determines eligibility for that
  event; a waiting change applies to later events. Replays, no-ops, conflicts,
  and failures do not fan out. Alert insertion failure rolls back the policy
  mutation, audit event, mutation receipt, and all alert rows.
- Derive summaries from the source event's typed before/after values. A pending
  target is a scheduled shortening (including replacement); an increased
  active value with no pending target is immediate; clearing a prior pending
  target must also be described as cancellation, even when the active value
  increases. Fail on an unrecognized transition. No separate alert is emitted
  when a scheduled shortening later activates.
- Provide a per-recipient read timestamp, idempotent mark-read, unread count,
  and a cursor page of at most 20 alerts. Deleting the source event deletes its
  alerts; investigation holds therefore delay alert expiration. Profile
  deletion also removes that profile's preferences and alerts, while a role or
  status change alone does not.
- Flask owns authentication, active-role validation, CSRF, input validation,
  no-store responses, and all database access. Do not add browser Supabase
  access, external delivery, new dependencies, or hosted changes.
- Follow test-first and incremental implementation. Before database work,
  verify the current Supabase changelog/docs and confirm all CLI operations
  target the local stack only.

## Dependency graph

```text
Preference/notification tables, defaults, RLS, and grants
    ├── Preference read/write RPC
    │       └── Preference Flask API
    │               └── Notifications Settings UI
    ├── Alert list/read RPC
    │       └── Alert Flask API
    │               └── Dashboard Notifications feed
    └── Retention RPC fan-out (same transaction as audit event)
            └── Alert list/read RPC

All API and UI paths
    └── Local integration, security, and responsive verification
```

## Task list

See [`superadmin-settings-notifications-todo.md`](superadmin-settings-notifications-todo.md)
for acceptance criteria, verification commands, dependencies, and likely files.

### Phase 1: Database primitives

- **SN-01:** Add recipient-scoped preference and notification tables, profile
  defaults/lifecycle handling, RLS/grants, and deletion constraints.
- **SN-02:** Add actor-bound preference read/update RPCs.
- **SN-03:** Add atomic retention-event fan-out to the existing retention RPC.
- **SN-04:** Add recipient-scoped alert list, unread-count, and mark-read RPCs.

### Checkpoint: Local database contract

- All Notifications pgTAP tests pass against local Supabase.
- Existing audit-retention tests still pass.
- Preference ownership, profile locks, unique source/recipient rows, audit
  rollback, replay behavior, read isolation, and source-retention cascade are
  verified.

### Phase 2: Protected Flask APIs

- **SN-05:** Add the Settings preference GET/PATCH API and Super Admin
  authorization/CSRF coverage.
- **SN-06:** Add the Dashboard alert GET/PATCH API and per-recipient read
  authorization coverage.

### Checkpoint: Server contract

- Exact API paths, response allowlists, actor binding, `401`/`403`/`404`,
  CSRF, and `Cache-Control: no-store` are tested.
- Denied and cross-profile requests do not access or mutate another profile's
  preferences or alerts.

### Phase 3: React surfaces

- **SN-07:** Activate the Notifications Settings category with one functional
  preference and non-interactive future-event rows.
- **SN-08:** Replace the Dashboard's static unavailable message with the
  recipient-scoped alert feed and explicit mark-read controls.

### Checkpoint: User flow

- Frontend tests pass for loading, unavailable, empty, save/error, read/unread,
  and Coming soon states.
- The Settings switch persists per profile; the Dashboard disclosure shows
  only that profile's alerts and unread count.

### Phase 4: Integration verification

- **SN-09:** Run local regression, update the shipped Dashboard specification,
  and record exact browser/test outcomes.

### Checkpoint: Ready for review

- All approved success criteria pass, or unrelated baseline failures are
  recorded without changing unrelated files or weakening checks.
- Local Supabase only; no reset, remote/linked access, staging, or commit.

Verification summary: the Python suite passed 441 tests; local pgTAP passed 23
files and 703 tests; the concurrency integration passed four lock-winner
scenarios; frontend tests passed 310 tests; targeted ESLint and the production
build passed. Full ESLint still reports 47 unrelated errors in existing shared
UI components, hooks, and a helper. Browser verification used mocked API
responses; profile isolation was verified by Flask and local database tests,
not real browser sessions. No hosted database operation, staging, or commit
was performed.

### Toast viewport follow-up (2026-12-03)

The notification save-toast viewport previously computed to `0px` wide at
desktop breakpoints. Chrome's matched cascade confirmed that `w-auto` overrode
`sm:w-full`; `sm:left-auto` then left an auto-width fixed viewport to shrink
around absolutely positioned children. The component now uses an explicit
`calc(100vw - 2rem)` width capped at `24rem`, preserving 16px mobile gutters and
desktop right alignment. A regression test covers the sizing and positioning
classes. The frontend suite now passes 311 tests and the build passes. The new
test passes ESLint; full lint still reports 47 pre-existing findings, including
four unchanged findings in the toast wrapper. Chrome measured widths of 288px
at 320px and 384px at 768, 1024, and 1440px. The fixture notification API
returned `503`, so no live toast was available; screenshot capture timed out,
and verification used the live computed box and compiled cascade. No schema,
database, or hosted Supabase operation was involved.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| The existing retention RPC is narrow and owns mutation receipts and audit atomicity. | A post-RPC Flask fan-out cannot roll back a committed policy change, and careless replay handling can duplicate alerts. | Add fan-out inside the same RPC transaction after the event insert; retain the existing early replay/no-op/conflict returns; enforce unique source/recipient rows; regression-test the full retention contract. |
| Preference or profile changes race recipient selection. | Delivery could ignore an opt-out or role change that committed before the recipient was selected. | Evaluate recipients in UUID order; lock each profile before its preference row; preference updates follow the same lock order and profile role/status writes serialize on the profile row. The lock winner defines eligibility for that recipient and event. |
| An active Super Admin has no preference row. | Fan-out could silently omit an eligible recipient or invent a default. | Backfill all existing Super Admin profiles, provision a default on profile creation/first Super Admin assignment, and fail closed if an active profile's row is missing. |
| Per-profile state is accidentally shared across Super Admins. | One person could see or mark another person's alert read. | Derive actor ID only from the Flask session, include recipient ID in every list/update predicate, and test cross-profile `404` behavior. |
| Source cleanup encounters notification references. | A restrictive FK could block cleanup or leave orphaned alerts. | Use `ON DELETE CASCADE`; test cleanup and held-event behavior. |
| A pending shortening is described as effective immediately. | An alert misstates the actual policy state. | Generate summary and `effective_at` from typed before/after values and test scheduling, immediate changes, and cancellation. |
| Existing worktree contains unrelated changes and incomplete root task files. | Broad edits or overwritten task state could damage user work. | Keep changes to the files in the feature task list and use only the feature-owned plan/todo files; do not stage, commit, reset, or clean. |
| Full frontend lint has unrelated baseline errors. | Baseline findings could obscure a Notifications regression. | Require targeted ESLint for changed files, run full lint for comparison, and record unrelated failures without editing them. |

## Open questions

- None. Profile lifecycle behavior was confirmed on 2026-12-03: preferences and
  delivered alerts survive inactive or non-Super-Admin status, missed events
  are not backfilled, and profile deletion removes profile-owned data.
