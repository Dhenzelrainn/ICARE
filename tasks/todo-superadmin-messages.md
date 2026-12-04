# Super Admin Direct Messages — Core V1 Task List

Plan: [`plan-superadmin-messages.md`](plan-superadmin-messages.md)  
Spec: [`../docs/SPEC-superadmin-messages-core.md`](../docs/SPEC-superadmin-messages-core.md)  
Status: approved; implementation in progress

This checklist covers `superadmin-messages-core` only. Keep the broader
`tasks/todo.md` untouched. Attachments and KLIPY remain blocked on their own
approved specifications and plans.

## SM-01: Add conversation/message schema and access restrictions

**Description:** Add the additive local schema for 1:1 conversations,
participants, and messages. Establish database constraints for one pair per
conversation, two distinct participants, permitted message kinds/status
timestamps, and server-generated ordering.

**Acceptance criteria:**
- [x] RLS is enabled; `anon` and `authenticated` receive no direct chat-table
  access, and the server-side role gets only required privileges.
- [x] Database constraints prevent duplicate participant pairs, duplicate
  membership, and malformed message/status rows.
- [x] No schema or account data is destructively changed.

**Verification:**
- [x] Add pgTAP assertions for table access, RLS, constraints, and exact
  participant/message relationships.
- [x] Run `supabase migration list` and `supabase test db` against the local
  stack only.

**Dependencies:** None  
**Files likely touched:** one generated file under `supabase/migrations/`;
`supabase/tests/superadmin_messages_test.sql`  
**Estimated scope:** Small

## SM-02: Add transactional first-send, idempotency, and message retention

**Description:** Add the database operation that atomically creates or reuses
the canonical participant pair and inserts the first message. Enforce
sender-scoped `client_message_id` idempotency and schedule 365-day message
cleanup. Same-key/same-payload retries return the original record; a
same-key/different-payload request is a conflict.

**Acceptance criteria:**
- [x] First-message creation and insertion happen in one Postgres transaction;
  unique constraints arbitrate concurrent first sends.
- [x] Message rows expire 365 days after `sent_at`; empty conversations are
  removed once their messages expire.
- [x] Any database function is narrowly granted, uses a fixed empty
  `search_path`, and does not add an unreviewed `SECURITY DEFINER` surface.

**Verification:**
- [x] pgTAP covers pair uniqueness, idempotent replay, changed-payload conflict,
  and before/at/after expiry behavior.
- [x] A local concurrency check proves simultaneous first sends reuse one pair
  and same-key retries return one original message.
- [x] Confirm the scheduled job exists and can be invoked in the local test
  transaction without deleting unrelated fixtures.

**Dependencies:** SM-01  
**Files likely touched:** one generated file under `supabase/migrations/`;
`supabase/tests/superadmin_messages_test.sql`  
**Estimated scope:** Small

## SM-03: Add boundary validation and recipient/conversation read paths

**Description:** Add independently testable message/recipient query validation
and server-side store reads. Recipient lookup includes every role and profile
status; conversation list, Inbox search, and message history enforce the
authenticated participant and bounded pagination.

**Acceptance criteria:**
- [x] Validate exact fields, UUIDs, search length, page size, and `text` message
  shape; proposed text maximum is 2,000 characters.
- [x] Recipient projections contain only profile ID, username, role, and
  status; account status and daycare do not filter Super Admin recipients.
- [x] Conversation search returns only unarchived Inbox conversations; Archive
  is a separate list, and recipient search is independent.

**Verification:**
- [x] Python unit tests cover valid/invalid forms, all profile statuses,
  cross-role/daycare recipients, archive filtering, ordering, and pagination.
- [x] Tests assert that unauthorized/nonparticipant reads never query or expose
  another conversation's messages.

**Dependencies:** SM-01  
**Files likely touched:** `superadmin_message_rules.py`,
`superadmin_messages_store.py`, `tests/test_superadmin_message_rules.py`,
`tests/test_superadmin_messages_store.py`  
**Estimated scope:** Medium

## SM-04: Add message send and per-participant archive store paths

**Description:** Implement server-side store methods for the transactional
message operation and archive/unarchive state. Keep the recipient's status
irrelevant to Super Admin send authorization and make archive mutations
participant-specific.

**Acceptance criteria:**
- [x] A successful response represents a committed message; a failed or
  uncertain database write is never represented as `Sent`.
- [x] Same client-message ID retries do not duplicate a message; changed
  payload reuse conflicts.
- [x] Archiving or restoring one participant's membership cannot mutate the
  other participant's state.

**Verification:**
- [x] Store tests cover successful/failed commits, retry replay/conflict,
  inactive and archived recipients, and cross-participant archive isolation.
- [x] Run focused Python tests before continuing.

**Dependencies:** SM-02, SM-03  
**Files likely touched:** `superadmin_messages_store.py`,
`tests/test_superadmin_messages_store.py`  
**Estimated scope:** Small

## SM-05: Register exact Super Admin page/API routes and authorization

**Description:** Add the protected page, recipient/list/history/send/archive
APIs, CSRF enforcement, no-store responses, and centralized `SuperAdmin` route
permissions. Register the route module using the existing app pattern.

**Acceptance criteria:**
- [x] Only `/super_admin/messages` and the specified `/api/superadmin/messages`
  routes are added; no wildcard route or other role access is introduced.
- [x] Anonymous and wrong-role requests are denied; each message request checks
  the current active Super Admin and conversation membership.
- [x] Mutations require the existing CSRF token, and inaccessible conversation
  IDs do not reveal whether a record exists.

**Verification:**
- [x] API tests cover auth, role denial, CSRF, request-field allowlists,
  response envelopes, `Cache-Control: no-store`, and generic storage failures.
- [x] Run focused `test_authorization.py` and message API tests.

**Dependencies:** SM-03, SM-04  
**Files likely touched:** `superadmin_messages.py`, `app.py`, `auth.py`,
`tests/test_authorization.py`, `tests/test_superadmin_messages_api.py`  
**Estimated scope:** Medium

## Checkpoint: Persistence and Flask API

- [x] Local pgTAP and focused Python tests pass.
- [x] The active Super Admin can use the protected API; anonymous and all
  other roles are denied.
- [x] No hosted Supabase target or reset was used.

## SM-06: Add authorized Redis-backed SSE and reconnect catch-up

**Description:** Publish a minimal user-scoped Redis event after database
commit, stream it to the authenticated Super Admin, and recover missed messages
from Postgres using a reconnect cursor.

**Acceptance criteria:**
- [x] Redis channel names derive only from the authenticated user on the
  server; event payloads contain IDs only.
- [x] The event is published only after commit; Redis failure does not undo or
  mislabel a committed message.
- [x] Reconnect retrieves missed records through the authorized catch-up path,
  deduplicates by message ID, and revalidates authorization.

**Verification:**
- [x] Fake-Redis tests cover publish ordering, per-user isolation, stream
  cleanup, cursor recovery, and Redis failure.
- [x] With local Redis at `127.0.0.1:6379`, two authenticated Flask test-client
  sessions received an ID-only live event; a reconnecting session received the
  next event through catch-up. This route-level smoke used a deterministic
  catch-up store; the Postgres function was separately verified by pgTAP.
- [x] Local pgTAP event replay tests pass (17 assertions); focused event,
  store, API, and authorization Python suites pass (45 tests total).
- [x] Applied additive migration
  `20261201051644_superadmin_message_event_cursor_baseline.sql` to the local
  Supabase stack only; no hosted target or database reset was used.

**Dependencies:** SM-05  
**Files likely touched:** `superadmin_message_events.py`,
`superadmin_messages.py`, `tests/test_superadmin_message_events.py`,
`tests/test_superadmin_messages_api.py`  
**Estimated scope:** Medium

## SM-07: Register the exact React route and Super Admin navigation

**Description:** Replace only the Super Admin Messages “coming soon” item with
the protected page link and register the exact route/page component.

**Acceptance criteria:**
- [x] `/super_admin/messages` resolves to the Super Admin messages page and
  has the correct title/active navigation state.
- [x] Other roles' Messages entries, routes, and navigation remain unchanged.
- [x] Unknown routes continue to use the existing behavior.

**Verification:**
- [x] Route and navigation tests cover exact path, role, title, active state,
  and unchanged other-role entries.
- [x] `npm --prefix frontend test` passes.
- [ ] `npm --prefix frontend run lint` passes. The full lint command currently
  reports existing errors across unrelated UI primitive files; ESLint passes
  for the changed route, shell, page, and test files.
- [x] `npm --prefix frontend run build` passes.
- [x] Browser preview: clicked the Super Admin Messages navigation item and
  verified the exact page title, active navigation destination, interim status,
  and no browser console errors. At a 320px mobile viewport, the page has no
  horizontal overflow and the navigation drawer opens with a working Messages
  link.

**Dependencies:** SM-05  
**Files likely touched:** `frontend/src/routes.js`,
`frontend/src/routes.test.js`, `frontend/src/App.jsx`,
`frontend/src/components/roleNavigation.js`,
`frontend/src/components/roleNavigation.test.js`  
**Estimated scope:** Medium

## SM-08: Add recipient search, Inbox/Archive lists, and message history

**Description:** Build the Super Admin conversation workspace and connect
recipient lookup, paginated conversation lists, and authorized message history.
Recipient selection must remain separate from conversation search.

**Acceptance criteria:**
- [x] Inbox and Archive are distinct; archived conversations never appear in
  Inbox or conversation search.
- [x] Recipient search can find a profile with an archived conversation and
  displays only the approved profile fields.
- [x] Loading, empty, no-match, unavailable, and error states are accessible
  and do not fabricate data.

**Verification:**
- [x] Frontend tests cover recipient/conversation search separation, archived
  filtering, pagination, navigation between list and thread, and empty/error
  states.
- [x] `npm --prefix frontend test` passes (259 tests).
- [ ] Full `npm --prefix frontend run lint` passes. The current run reports 47
  errors in shared UI primitives, a shared hook, and the highlighter, outside
  the SM-08 files. Targeted ESLint passes for the SM-08 components, API/state
  helpers, page, and their tests.
- [x] `npm --prefix frontend run build` passes.
- [x] Browser preview with a temporary localhost-only in-memory message fixture:
  Inbox and Archive load separately; archived history and older-message
  pagination work; recipient search finds an archived profile without creating
  a conversation; Inbox search for that profile returns no conversation.
  Folder switching, search submission, conversation selection, and return to
  the list work by keyboard. The mobile navigation also opens, closes with
  Escape, and restores focus to its trigger. Message API requests returned 200,
  with no browser console errors or warnings.
- [x] Layout checked at 320, 768, 1024, and 1440 CSS pixels with no horizontal
  page overflow. The list/thread view reflows to one pane at narrow widths and
  displays both panes at desktop width.

**Dependencies:** SM-07  
**Files likely touched:** `frontend/src/features/superadminMessages.js`,
`frontend/src/features/superadminMessages.test.js`,
`frontend/src/pages/SuperAdminMessages.jsx`,
`frontend/src/pages/SuperAdminMessages.test.js`,
`frontend/src/pages/SuperAdminMessages.css`  
**Estimated scope:** Medium

## SM-09: Add text composition, retry-safe send status, and archive actions

**Description:** Connect the composer to Flask, preserve a client message ID
across retries, display `Sent` only after durable confirmation, and implement
archive/restore actions.

**Acceptance criteria:**
- [ ] Empty and over-limit text is rejected at the UI and Flask boundaries;
  server validation remains authoritative.
- [ ] A retry uses the same client message ID; duplicate responses reconcile
  to one message.
- [ ] Archive and restore affect only the Super Admin's copy; explicit sending
  to an archived thread follows the approved spec behavior.

**Verification:**
- [ ] Frontend tests cover send success/failure/retry, sent status, archive,
  restore, and prevention of accidental duplicate messages.
- [ ] API tests still prove CSRF, idempotency, and persisted-write semantics.

**Dependencies:** SM-08  
**Files likely touched:** `frontend/src/features/superadminMessages.js`,
`frontend/src/features/superadminMessages.test.js`,
`frontend/src/pages/SuperAdminMessages.jsx`,
`frontend/src/pages/SuperAdminMessages.test.js`  
**Estimated scope:** Medium

## SM-10: Add SSE client updates and reconnect recovery

**Description:** Subscribe through the authenticated same-origin SSE endpoint,
refresh the relevant conversation/message data on events, and recover from
disconnects using the last durable message cursor.

**Acceptance criteria:**
- [ ] New persisted messages appear in another open authorized session without
  manual refresh.
- [ ] Reconnect catch-up cannot lose or duplicate messages; duplicate SSE and
  POST responses reconcile by server message ID.
- [ ] The UI communicates disconnected/reconnecting state without changing a
  committed message's `Sent` status.

**Verification:**
- [ ] Frontend tests cover stream lifecycle, duplicate events, reconnect, and
  catch-up; no message body is trusted from the SSE event.
- [ ] Verify the flow in a real browser with local Flask, Supabase, and Redis.

**Dependencies:** SM-06, SM-09  
**Files likely touched:** `frontend/src/features/superadminMessages.js`,
`frontend/src/features/superadminMessages.test.js`,
`frontend/src/pages/SuperAdminMessages.jsx`,
`frontend/src/pages/SuperAdminMessages.test.js`  
**Estimated scope:** Medium

## Checkpoint: Super Admin core flow

- [ ] Search, send, `Sent`, Inbox, Archive, live update, and reconnect catch-up
  work end-to-end against local services.
- [ ] Only Super Admin navigation is enabled; other role pages remain unchanged.
- [ ] Keyboard use, focus, and 320/768/1024/1440 CSS-pixel layouts meet
  `DESIGN.md` without horizontal page overflow.

## SM-11: Run local integration and regression verification

**Description:** Run the full approved verification set, review only feature
diffs, and record actual results and any unrelated baseline failures.

**Acceptance criteria:**
- [ ] Database, Flask, frontend, and browser checks are recorded accurately;
  no test is skipped, weakened, or removed to obtain a pass.
- [ ] The worktree retains all unrelated user changes; no staging, commit,
  hosted migration, deployment, or database reset occurs.
- [ ] The complete messaging initiative remains marked incomplete until
  attachment and KLIPY modules pass their own approved specs.

**Verification:**
- [ ] Run `supabase test db`, Python unittest discovery, frontend tests, lint,
  and production build against the local stack.
- [ ] Review targeted `git diff --check` and run the authenticated browser
  checks at required widths.

**Dependencies:** SM-01 through SM-10  
**Files likely touched:** None expected; record evidence in this checklist.  
**Estimated scope:** Small
