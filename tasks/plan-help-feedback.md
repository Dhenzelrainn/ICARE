# Implementation Plan: Help & Feedback V1

Source spec: [`../docs/SPEC-help-feedback.md`](../docs/SPEC-help-feedback.md) |
Status: approved for local implementation on 2026-11-30 | Task checklist:
[`todo-help-feedback.md`](todo-help-feedback.md)

## Overview

Ship one protected Help & Feedback page for Student, Teacher, Admin, and Super
Admin. The first three roles can submit reports and see only their own reports;
Super Admin can review all reports and change their status. Flask remains the
authorization, CSRF, validation, and data-access boundary. Persist reports only
in local Supabase, with database-enforced browser access restrictions and
180-day cleanup for resolved reports. No hosted database changes, notifications,
attachments, or Activity Log integration are included.

## Architecture decisions

- Keep the exact document route `/help-feedback` and the three API routes from
  the approved spec. Use the existing exact React route allowlist and role
  shell; do not add a catch-all route.
- Register Flask endpoints in the central `READ_ROLES` and `WRITE_ROLES`
  authorization matrix. Derive the reporter ID and role only from the
  revalidated `current_user`; apply the owner filter on the server for every
  non-Super Admin list request.
- Keep storage in a focused server-side store module using the configured
  Supabase server credentials, following existing store conventions. Never
  expose service credentials or use browser Supabase access for report data.
- Keep report validation as a separately testable boundary. Reject unsupported
  or duplicate form fields, invalid category/status, oversized or blank text,
  invalid UUIDs, and invalid pagination before storage calls.
- Add an additive migration with RLS enabled and no direct `anon` or
  `authenticated` table grants. A database cleanup function and uniquely named
  `pg_cron` job remove only reports whose latest `resolved_at` is at least 180
  days old. Reopening clears `resolved_at`; resolving again starts a fresh
  retention window.
- Use one React page for all roles. Role-aware presentation selects submitter
  intake/history or the Super Admin inbox, but every read/write remains
  independently authorized by Flask.
- Follow test-first development for rules, storage, route authorization, and UI
  states. Implement in verifiable slices and preserve unrelated worktree
  changes.

## Task list

### Phase 1: Local persistence and API

- [ ] HF-01: Add local-only report schema, RLS/grants, and retention job.
- [ ] HF-02: Implement report validation and server-side store with unit tests.
- [ ] HF-03: Add Flask document/API routes and role/CSRF tests.

### Checkpoint: Backend

- [ ] Local database tests prove permissions, constraints, retention, and
  unresolved-report preservation.
- [ ] API tests prove identity-derived ownership, role access, CSRF enforcement,
  input validation, and safe failure responses.
- [ ] No hosted or linked Supabase target was used.

### Phase 2: React access and experience

- [ ] HF-04: Add Help & Feedback navigation and exact React route registration.
- [ ] HF-05: Implement submitter reports and Super Admin triage UI.

### Checkpoint: Complete flows

- [ ] Student, Teacher, and Admin can submit a report and see its current status.
- [ ] Super Admin can filter reports and update status; the submitter sees the
  updated status.
- [ ] Each role sees the correct shared shell and active navigation item.

### Phase 3: Verification

- [ ] HF-06: Run focused and full verification; check the authenticated local
  browser flows and responsive/accessibility requirements.
- [ ] Record actual test/browser results in the task checklist; distinguish
  unrelated baseline failures from feature failures.

### Checkpoint: Ready for review

- [ ] All approved acceptance criteria in the source spec are met.
- [ ] Python tests, local database tests, frontend tests, lint, and production
  build pass, or any pre-existing unrelated failures are documented precisely.
- [ ] No hosted database state was read or written.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| A migration is applied to a linked or hosted Supabase project | Critical | Before any CLI migration/test action, inspect the configured project and confirm the API URL is loopback. Do not use `--linked`, `--remote`, hosted credentials, or Supabase MCP for this feature. |
| A non-Super Admin can infer or read another reporter's content | High | Derive identity from `current_user`, centralize role authorization, filter at the store boundary, deny direct browser grants, and test cross-account attempts. |
| Retention deletes unresolved or recently re-resolved reports | High | Make the predicate depend on `status = 'resolved'` and the latest server-set `resolved_at`; test unresolved, before/at/after expiry, and reopen/re-resolve cases. |
| The exact route is accidentally exposed through React without Flask protection | High | Add only `/help-feedback` to the exact route allowlist and test anonymous, inactive, and wrong-role access at Flask. |
| Existing uncommitted work is overwritten or obscured | Medium | Limit implementation to the listed files, inspect targeted diffs before edits, and leave all unrelated files untouched. |
| Full-suite failures obscure feature regressions | Medium | Run focused tests per slice first, then full suites; report pre-existing failures separately without weakening tests. |

## Open questions

None. The approved spec sets the user roles, fields and limits, statuses,
retention, local-only persistence, and explicit V1 deferrals.
