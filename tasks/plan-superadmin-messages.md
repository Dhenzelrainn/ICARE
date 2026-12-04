# Implementation Plan: Super Admin Direct Messages — Core V1

Source spec: [`../docs/SPEC-superadmin-messages-core.md`](../docs/SPEC-superadmin-messages-core.md)  
Capability map: [`../docs/CAPABILITY-MAP-superadmin-messages.md`](../docs/CAPABILITY-MAP-superadmin-messages.md)  
Task list: [`todo-superadmin-messages.md`](todo-superadmin-messages.md)  
Status: approved

## Overview

Implement the approved core module only: Super Admin recipient lookup, 1:1 text
messages, Inbox/Archive, durable send status, and reconnectable live updates.
Flask remains the only chat data and authorization boundary; Postgres is the
source of truth and Redis Pub/Sub only carries update notifications. The
attachment and KLIPY modules remain gated on their own specifications and plans.

Work stays local, additive, and unstaged. Do not modify the existing
`tasks/plan.md` or `tasks/todo.md`; this initiative has its own task files.

## Architecture decisions

- Store each unordered participant pair once and store archive state per
  participant. Enforce pair and message-send uniqueness in Postgres so
  concurrent creation and retries remain safe.
- Use a narrowly granted, `SECURITY INVOKER` Postgres function for atomic
  first-message creation and insertion. Keep profile-table grants narrow; read
  RPCs may delegate from public `SECURITY INVOKER` wrappers to private
  `SECURITY DEFINER` helpers only when they validate an active Super Admin ID,
  pin an empty search path, return allowlisted fields, and grant execution only
  to `service_role`. Do not broaden browser grants or add an unreviewed definer
  function.
- Keep account lookup, conversation reads, sends, archive changes, and SSE
  authorization in Flask. Recheck participant access before returning message
  data; do not expose a client-selectable Redis topic.
- Publish a minimal user-scoped Redis event only after commit. Reconnecting
  clients use a message cursor to catch up from Postgres; Redis Pub/Sub is not
  treated as durable delivery.
- Keep the 365-day message cleanup in a local scheduled database job. The
  attachment module must extend and verify the cleanup path for private Storage
  objects before the full messaging initiative is considered complete.
- Build the UI in the existing React/Vite host and Super Admin shell; use the
  current project components and design contract without changing other roles'
  navigation.
- Follow test-first development and incremental implementation. Do not add
  dependencies unless separately approved.

## Task list

### Phase 1: Persistence and message contract

- [x] SM-01: Add conversation/message schema and access restrictions.
- [x] SM-02: Add transactional first-send, idempotency, and message retention.
- [x] SM-03: Add boundary validation and recipient/conversation read store paths.
- [x] SM-04: Add message send and per-participant archive store paths.

### Checkpoint: Persistence

- [x] Local pgTAP tests cover constraints, grants, RLS, uniqueness, transaction
  behavior, and 365-day expiry.
- [x] Focused Python tests cover validation, profile status inclusion,
  pagination, unique pairs, retries, and per-participant archive.
- [x] Confirm every migration/test command targets the local Supabase stack.

### Phase 2: Flask API and live updates

- [x] SM-05: Register exact Super Admin page/API routes and authorization.
- [x] SM-06: Add authorized Redis-backed SSE and reconnect catch-up.

### Checkpoint: Backend

- [x] Flask tests deny anonymous and wrong-role access to the page, APIs, and
  event stream; mutations require CSRF.
- [x] Local API behavior returns only allowlisted recipient/message fields and
  `Cache-Control: no-store`.
- [x] A persisted message is reported as sent even if Pub/Sub is unavailable;
  other clients recover it from Postgres after reconnecting.

### Phase 3: Super Admin React experience

UI design direction: read this as a high-density staff messaging workspace,
ENERGY 2 / RHYTHM 2 / MOTION 1. Use a desktop conversation-list/thread split
because list navigation and message history are separate tasks; switch between
those views on narrow screens. Keep ICARE colors, typography, and spacing from
`DESIGN.md`; the Slack reference informs conversation hierarchy only.

- [x] SM-07: Register the exact React route and enable Super Admin navigation.
- [ ] SM-08: Add recipient search, Inbox/Archive lists, and conversation history.
- [ ] SM-09: Add text composition, retry-safe send status, and archive actions.
- [ ] SM-10: Add SSE client updates and reconnect recovery.

### Checkpoint: Complete core flow

- [ ] A Super Admin can start a thread with an active, inactive, or archived
  profile, send a message, and see `Sent` only after persistence.
- [ ] A second authorized Super Admin session updates without a manual refresh;
  a disconnected session catches up without losing or duplicating messages.
- [ ] Archived conversations stay out of Inbox and conversation search; recipient
  lookup remains independent of archive state.
- [ ] The page meets `DESIGN.md`, keyboard, focus, and responsive requirements.

### Phase 4: Local integration verification

- [ ] SM-11: Run local database, Flask, frontend, and browser regression checks;
  record actual results in the task list.

### Checkpoint: Core ready for review

- [ ] All core spec criteria pass, or any unrelated baseline failures are
  documented without weakening tests.
- [ ] No hosted Supabase changes, destructive migrations, database resets,
  commits, or staging occurred.
- [ ] Attachment and GIF functionality remain unimplemented until their module
  specs and plans are separately approved.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| A migration is applied to a linked or hosted Supabase project | Critical | Before any database command, verify the local Supabase target and loopback `SUPABASE_URL`; never use `--linked`, `--remote`, hosted credentials, or a reset. |
| Privileged Supabase credentials make a mistaken Flask filter expose another user's chat | Critical | Derive identity from `current_user`; verify membership on every read/send/archive path; enable RLS, revoke browser-role grants, and test cross-user IDs. |
| First-message creation is split across independent REST writes | High | Use a single database transaction and unique constraints; test simultaneous starts and safe retries. |
| Redis Pub/Sub drops an event during reconnect | High | Persist before publish; send minimal events; fetch message pages from Postgres using the last message cursor after reconnect. |
| SSE streams hold WSGI workers or outlive a revoked role | High | Bound stream lifetime, revalidate at reconnect, test disconnect cleanup and worker behavior with local Redis. Verify the configured runtime supports streaming before claiming production readiness. |
| Expired message rows are removed while private Storage objects remain | High | Core verifies message expiry; the attachment module must add retryable Storage cleanup and an integration test proving no orphaned objects remain. |
| Existing worktree changes are overwritten or mixed into the feature | High | Limit edits to task-listed files, inspect targeted diffs before editing, and leave existing changes, staging, and commits untouched. |
| Full-suite failures obscure regressions | Medium | Run focused tests per slice, then full suites; report unrelated baseline failures precisely without weakening assertions. |

## Verification commands

Run from the repository root and target only local services:

```powershell
supabase migration list
supabase test db
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
npm run dev
```

Before database tests or migrations, confirm the local stack target and loopback
Supabase URL. Keep `supabase status` output and all local credentials private.
Do not run `supabase db reset`.
