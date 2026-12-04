# Spec: Super Admin Direct Messages — Core V1

Status: approved  
Capability: [`superadmin-messages-core`](CAPABILITY-MAP-superadmin-messages.md)

This proposal covers only the core module. Attachments and the KLIPY picker
remain separate modules in the approved capability map and need their own
specification gates before implementation. The existing
[`SPEC-portal-communications.md`](SPEC-portal-communications.md) is still
unapproved; this proposal replaces only its proposed direct-message scope for
the Super Admin first phase. It does not change the approved Announcements
feature.

## Objective

Give an authenticated, active Super Admin a real 1:1 messaging experience for
contacting any portal account, including inactive and archived profiles. The
Super Admin can find recipients, send text messages, see persisted messages
update without refreshing, and move conversations between Inbox and Archive.

Flask remains the authority for authentication, authorization, CSRF, database
access, and writes. Supabase Postgres stores durable conversation state; Redis
fans out low-latency update events. A lost event must not lose a message:
clients recover from persisted records after reconnecting.

The first phase enables only the Super Admin page and APIs. Other roles cannot
open the chat UI or message APIs until a separately approved recipient-facing
phase. Messages sent to inactive recipients are persisted for when they can
access the later UI; this phase does not claim delivery to an offline recipient.

## V1 behavior

### Recipients and conversations

- The recipient directory is `public.profiles`, the application's trusted
  account/role registry. Include every role and each status (`active`,
  `inactive`, `archived`); do not use account status or daycare as a reason to
  hide a recipient from Super Admin. Exclude the current Super Admin from
  self-messaging.
- Return only the fields needed for selection and display: profile ID, username,
  role, and status. A raw Supabase Auth identity without a profile is not a
  portal account in this contract because it has no trusted application role.
- Recipient search and conversation search are separate. Searching for a
  recipient must still find that account when its existing conversation is
  archived. Conversation search searches only non-archived Inbox conversations;
  Archive is browsed as its own list and archived threads never appear in
  conversation search.
- Use one conversation per unordered pair of accounts; do not support groups.
  Opening the recipient picker does not create an empty conversation. The first
  successful message creates the conversation and message atomically.
- Archive is per participant. Archiving hides the conversation from the
  Super Admin's Inbox and Inbox search and lists it in Archive; it does not
  change the other participant's state. Restoring it returns it to that
  participant's Inbox.
- Proposed behavior: a new message sent by the Super Admin to an archived
  conversation restores that Super Admin's copy to Inbox. Whether a future
  recipient reply should restore the recipient's own archived copy is deferred
  to the recipient UI specification.

### Messages and status

- Core V1 sends plain-text messages. Render text as text, never as HTML.
- Proposed maximum message body: 2,000 characters, inherited from the earlier
  unapproved communications proposal; confirm or change during spec review.
- Show `Sent` only after the message is durably committed to Postgres. A failed
  or uncertain write must not be reported as sent.
- Each send includes a client-generated `client_message_id` that remains stable
  across retries. The server enforces uniqueness per sender and returns the
  original message for a same-payload retry; reusing the key with a different
  payload returns a conflict.
- Persist server-generated IDs and UTC timestamps. Keep nullable
  `delivered_at` and `seen_at` fields ready for a future recipient UI. In this
  phase only `sent_at` is set; do not display delivered or seen.
- The core message envelope reserves `text`, `attachment`, and `gif` kinds.
  Core V1 accepts only `text`; the separate attachment and GIF specifications
  define their payloads and validation before those kinds are enabled.

### Live updates and recovery

- Use authenticated Flask Server-Sent Events (SSE) backed by Redis Pub/Sub.
  Publish only event identifiers, not message bodies or attachment data.
- Derive Redis topics from the authenticated user on the server; never accept a
  browser-supplied topic or conversation authorization claim.
- Publish an event only after the Postgres transaction commits. The sender's
  API response supplies the committed message; other open authorized sessions
  fetch the referenced record through the Flask API.
- On stream reconnect, use the last event/message cursor to fetch persisted
  messages before resuming live updates. Deduplicate by message ID. Redis
  Pub/Sub is transient and is not the source of truth.
- Revalidate the Super Admin session and role when establishing the stream and
  at bounded reconnect intervals. Close the stream when authorization is no
  longer valid. Cap each stream at 60 seconds so EventSource reconnects through
  Flask's session validation; recheck the active Super Admin role every 30
  seconds while connected.
- A disconnected stream may delay another open Super Admin session's view, but
  cannot change a committed message's `Sent` status or prevent database
  catch-up. No literal zero-latency SLA is promised.

## Proposed interfaces

Use the existing API envelope: successful responses use `{ "data": ... }`;
failures use `{ "error": "..." }`. Keep responses containing chat data
`Cache-Control: no-store`. Use bounded pagination and validate UUIDs, search
lengths, page sizes, message sizes, enums, and request field sets at the Flask
boundary.

| Method and route | Contract |
| --- | --- |
| `GET /super_admin/messages` | Exact, authenticated Super Admin page route. |
| `GET /api/superadmin/messages/recipients?q=&cursor=&limit=` | Search all portal profiles, including inactive and archived profiles. |
| `GET /api/superadmin/messages/conversations?folder=inbox\|archive&cursor=&limit=` | Return only the selected folder. |
| `GET /api/superadmin/messages/conversations/search?q=&cursor=&limit=` | Search only non-archived Inbox conversations; never return archived conversations. |
| `GET /api/superadmin/messages/conversations/<uuid>/messages?before=&limit=` | Return a bounded, ordered page after rechecking access to the conversation. |
| `POST /api/superadmin/messages/conversations` | Accept recipient ID, `client_message_id`, `type=text`, body, and CSRF token; atomically create/reuse the pair conversation and insert the first message. |
| `POST /api/superadmin/messages/conversations/<uuid>/messages` | Accept `client_message_id`, `type=text`, body, and CSRF token for an existing conversation. |
| `POST /api/superadmin/messages/conversations/<uuid>/archive` | Archive only the authenticated Super Admin's conversation membership. |
| `POST /api/superadmin/messages/conversations/<uuid>/unarchive` | Restore only the authenticated Super Admin's conversation membership. |
| `GET /api/superadmin/messages/events?cursor=<timestamp>~<message-uuid>` | Authenticated, Super Admin-only SSE stream; `cursor` is optional and seeds initial catch-up, while `Last-Event-ID` takes precedence on automatic reconnect. With neither cursor, emit only the latest authorized event as a baseline. No client-selected Redis channel. |

All mutations require the existing Flask session and CSRF protection. Deny
anonymous and wrong-role requests. Do not reveal whether an inaccessible
conversation ID exists. Do not return provider errors, stack traces, email
addresses, daycare details, or message bodies in Redis events.

The POST endpoints use `application/x-www-form-urlencoded` bodies with a
`csrf_token` field and the action fields listed above. Reject duplicate or
unsupported fields and query parameters. All API responses are JSON using the
`data` or `error` envelope; successful mutation responses use HTTP 200 so an
idempotent message retry has the same success status as its original request.

Example message representation:

```json
{
  "data": {
    "id": "server-generated-uuid",
    "conversation_id": "server-generated-uuid",
    "sender_id": "server-generated-uuid",
    "type": "text",
    "text": "Plain-text message",
    "sent_at": "UTC timestamp",
    "delivered_at": null,
    "seen_at": null
  }
}
```

## Data, privacy, and security

- Add versioned, additive migrations to the local Supabase project. Enable RLS
  and revoke browser-role access to chat tables. Flask performs explicit
  participant and role checks; do not rely on RLS alone when using the
  server-side privileged Supabase client.
- Keep the Supabase secret key and Auth Admin JWT server-side. Do not add a
  browser Supabase client, direct table access, or Supabase Realtime
  subscription.
- Recheck the active Super Admin identity and conversation membership for each
  page/API request and before returning message data. A recipient's inactive or
  archived status does not prevent the Super Admin from sending to them.
- Enforce the unique participant pair and unique sender/client-message key in
  the database so concurrent starts and retries cannot create duplicate
  conversations or messages.
- Create/reuse the conversation and insert its first message in one Postgres
  transaction; do not split the operation across independent REST writes.
- Keep message bodies out of logs, Redis events, analytics, and Activity Log
  records. Keep profile search projections minimal.
- Messages and their attachment objects expire 365 days after `sent_at`,
  independent of archive state. Expired content must stop appearing immediately
  and be permanently removed from both Postgres and private Storage by a
  reliable, retryable server-side cleanup path. The implementation plan must
  select and locally verify the scheduler/Storage cleanup mechanism; do not
  leave orphaned Storage objects or retain attachments beyond expiry.
- No message edit/delete controls are included in V1. Archive is not deletion
  and does not reset the 365-day retention clock.

## Tech stack and project structure

- Flask 3.1.3, existing `auth.py` session/role/CSRF boundary, Supabase Python
  client 2.29.0, and Redis Python client 8.2.0.
- React 19.3.1, Vite 8.3.6, JavaScript/JSX, project-owned shadcn components,
  Lucide icons, and Node's built-in test runner.
- Flask handlers and validation: `superadmin_messages.py`, registered by
  `app.py`; server-side persistence and Redis event publishing/subscription:
  `superadmin_messages_store.py` (or a separately justified small module).
- Additive schema and database tests: `supabase/migrations/` and
  `supabase/tests/`. Flask API/store tests: `tests/`.
- Super Admin page and tests: `frontend/src/pages/SuperAdminMessages.jsx`,
  `frontend/src/pages/SuperAdminMessages.test.js`, route registration in
  `frontend/src/routes.js`, and the Super Admin-only navigation entry in
  `frontend/src/components/roleNavigation.js`.
- Keep response fields in the project's existing `snake_case` convention.
  Follow the patterns in `announcements.py` and `announcement_store.py`; do
  not put authorization decisions in React.

## UI and accessibility

- Follow project-root `DESIGN.md` as the source of truth for the iCare brand,
  role shell, spacing, colors, typography, and responsive behavior. Use the
  Slack design reference only for inbox/conversation hierarchy; do not copy its
  branding or components.
- Enable the existing Super Admin Messages navigation item and add only the
  exact Super Admin page route. Leave all other roles' Messages entries and
  navigation unchanged.
- Provide Inbox and Archive views, a distinct recipient search/compose flow, a
  conversation list, and the active conversation/composer. At narrow widths,
  reflow the list and thread without horizontal page overflow.
- Use project-owned shadcn components where suitable. Keep keyboard navigation,
  visible focus, accessible names, status text not conveyed by color alone, and
  clear loading, empty, disconnected, and error states.

## Commands and verification

Run from the repository root:

```powershell
npm run dev
.\.venv\Scripts\python.exe -m unittest discover -s tests
supabase test db
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Database and browser verification must target only the local Supabase stack and
local Redis. Do not run `supabase db reset`, hosted/linked migrations, or a
hosted deployment.

Test at least:

- Active Super Admin access; anonymous and all non-Super Admin roles denied for
  page, API, and SSE routes.
- Recipient search returns active, inactive, and archived profiles across
  roles/daycares, excludes the current user, and does not expose extra profile
  fields.
- Existing conversations are unique for each unordered pair, including
  concurrent first sends; CSRF, invalid inputs, empty/over-limit text, and
  pagination are handled.
- A persisted message is the only condition for `Sent`; same-key retries do not
  duplicate messages and changed-payload key reuse conflicts.
- A Super Admin's archive action does not alter the other participant's archive
  state; archived conversations never appear in Inbox or Inbox conversation
  search; recipient search remains independent.
- SSE events are scoped to the authenticated user, contain no message body, and
  update another open Super Admin session without refresh. Disconnect/reconnect
  catches up from Postgres without missing or duplicating messages.
- Expiry hides and deletes records and attachment objects at 365 days; failed
  Storage cleanup is retried and does not silently orphan objects.
- Verify keyboard-only operation, visible focus, no horizontal overflow, and
  representative 320, 768, 1024, and 1440 CSS-pixel layouts in a real browser.

## Boundaries

- **Always:** keep Flask authoritative; validate untrusted input; authorize each
  request and stream; use CSRF for mutations; render message text safely; return
  `Sent` only after a durable write; preserve local-only additive migrations;
  expire message and file content after 365 days.
- **Ask first:** hosted Supabase changes, database resets, new dependencies,
  changing global rate limits, adding roles or changing authentication,
  changing the one-year retention period, or expanding messaging to other role
  interfaces.
- **Never:** add group chat; expose Supabase secret credentials to the browser;
  let another role use the V1 UI/API; trust client-supplied sender, role,
  conversation membership, or Redis topic; include message content in logs or
  SSE payloads; silently convert archive into delete.

## Success criteria

- Only an active authenticated Super Admin can use the V1 page, APIs, and live
  event stream.
- Super Admin can start and continue a unique 1:1 text conversation with any
  other profile, regardless of that recipient's role, daycare, or
  active/inactive/archived status.
- The sender sees `Sent` only after Postgres confirms persistence. A retry
  cannot create a duplicate message.
- New messages appear in connected Super Admin sessions without manual refresh;
  reconnecting clients recover persisted messages and do not lose them when
  Redis Pub/Sub events are missed.
- Per-participant archive behavior is enforced by both API and database-backed
  reads. Archived conversations never leak into Inbox or its search.
- `delivered_at` and `seen_at` remain unset in V1 and are available for a later
  recipient-facing implementation.
- Messages and attachment objects are removed after the agreed 365-day period.
- The React build, frontend tests/lint, Flask tests, local database tests, and
  browser checks listed above pass without hosted Supabase changes or data
  resets.

## Out of scope (deferred)

- Recipient-facing messaging UI and delivered/seen updates.
- Attachment upload/download and KLIPY GIF search; specified under their own
  capability modules before implementation.
- Group conversations, presence/typing indicators, push/email notifications,
  message edit/delete, read receipts, cross-role inboxes, and hosted deployment.

## Open questions and assumptions for review

- Confirm or change the proposed 2,000-character text limit.
- This contract treats `public.profiles` as the complete portal account
  directory. Profile-less Auth identities are excluded because the existing
  login flow rejects profiles without a trusted role.
- The selected one-year retention period is represented as 365 days after each
  message's `sent_at`; attachments follow the parent message's expiry.
- The core phase restores the Super Admin's archived thread to Inbox when they
  explicitly send a new message to it. Recipient-side behavior remains deferred.
