# Spec: Portal Communications — V1

Status: proposed; awaiting review  
Capability: [`portal-communications`](CAPABILITY-MAP-live-portal-features.md)

Scope note: the standalone Super Admin Announcements slice is separately
approved in [`SPEC-announcements.md`](SPEC-announcements.md), which supersedes
only this proposal's Announcements section. Direct messages and the remaining
portal-communications scope below are still proposed and unapproved.

## Objective

Provide live, role-scoped direct messages and announcements on the normal
localhost iCare app, backed by local Supabase. Keep Flask authoritative for
authentication, authorization, CSRF, data access, and writes. Serve the feature
inside the existing role shells.

The family experience uses the existing Student profile and portal. Do not add a
Parent/Guardian login role, account, dashboard, or separate authentication
architecture. Display family-side senders as **Parent/Guardian**; staff views
identify the linked Student so a conversation can be understood. This label
describes the shared account's use and is not independent proof of the sender's
adult identity.

### Approved permissions

| Actor | Direct-message recipients | Announcement permissions |
| --- | --- | --- |
| Super Admin | Active Admin and Teacher staff accounts; no family accounts | Publish announcements targeted to Admin, Teacher, or Student profiles in the provisioned daycare |
| Admin | Active staff in the same daycare; Student accounts linked to any Student in the same daycare | Publish announcements targeted to Teacher or Student profiles in the same daycare |
| Teacher | Active staff in the same daycare; Parent/Guardian accounts linked to currently assigned Students | Read announcements for the Teacher role; cannot publish |
| Student account (shared with Parent/Guardian) | Same-daycare Admins and Teachers currently assigned to that Student; no Student-to-Student or Super Admin messages | Read announcements for the Student role |

Every send, recipient lookup, thread read, announcement read, and status change
must re-evaluate the authenticated actor, active profile, daycare, and applicable
Student/Teacher assignment on the server. Do not trust role, sender, Student,
daycare, recipient, or audience fields supplied by the browser. Super Admin
cannot read or message family conversations. A user's access is limited to
their own conversations and the allowed counterparties above.

For each direct message sent from a Student account, require the account
password again and verify it server-side through the existing Supabase Auth
provider. Discard any tokens returned during verification; never store or log
the password. This proves control of the shared Student account only. V1 does
not claim that the person entering it is independently verified as an adult or
guardian.

## V1 behavior

### Direct messages

- Support one-to-one conversations and text-only messages. No group chats,
  attachments, external delivery, or student-to-student messaging.
- A recipient picker returns only counterparties the current actor may contact.
  Super Admin can search the active staff directory; other roles see only their
  eligible staff/family contacts.
- Inbox and conversation views show authorized participants, message text,
  server timestamps, and the current user's unread state. Store a per-participant
  read cursor; do not expose a family member's individual read activity to
  unrelated users.
- Treat message content as plain text, render it escaped, and reject empty or
  over-limit bodies. Proposed V1 limit: 2,000 characters per message.
- If a Student's current Teacher assignment ends, the Teacher must no longer
  start or continue reading/sending in that family conversation. Whether the
  Teacher retains read-only historical access is an open decision below.

### Announcements

This proposed section is superseded by
[`SPEC-announcements.md`](SPEC-announcements.md) for the independently approved
standalone Super Admin announcements feature. The role-targeted behavior,
Admin authoring, and read-count rules above do not apply to that feature.

## Interface contract

All protected document routes are exact Flask-authorized routes; no wildcard
fallback is added. The same React pages are rendered inside the current role
shells, with existing Super Admin navigation entries enabled and Messages and
Announcements added to the Admin, Teacher, and Student navigation. The
Student-account experience remains within the existing Student portal.

Proposed document routes:

- `GET /communications/messages`
- `GET /communications/announcements`

Proposed JSON resources:

- `GET /api/communications/recipients?query=&cursor=&limit=` returns only the
  actor's eligible recipient projections.
- `GET /api/communications/conversations?cursor=&limit=` returns the actor's
  conversations and unread state.
- `GET /api/communications/conversations/<uuid>/messages?before=&limit=`
  returns messages only after rechecking conversation access.
- `POST /api/communications/conversations` accepts
  `{ "recipient_id": "uuid", "body": "text", "password": "required for Student" }`
  and creates the first message atomically.
- `POST /api/communications/conversations/<uuid>/messages` accepts
  `{ "body": "text", "password": "required for Student" }`.
- `POST /api/communications/conversations/<uuid>/read` advances only the
  authenticated participant's read cursor.
- `GET /api/communications/announcements?cursor=&limit=` returns only
  announcements visible to the actor and announcements authored by them.
- `POST /api/communications/announcements` accepts
  `{ "title": "text", "body": "text", "target_roles": ["Teacher"], "starts_at": "UTC timestamp", "expires_at": "UTC timestamp" }`.
- `POST /api/communications/announcements/<uuid>/read` records the current
  recipient's read timestamp.
- `GET /api/communications/announcements/<uuid>/reads` returns aggregate counts
  only to an authorized author.

Use the existing JSON envelope convention: successful reads/writes return
`{ "data": ... }`; failures return `{ "error": "..." }` with an appropriate
HTTP status. Validate UUIDs, query lengths, page sizes, bodies, titles, target
roles, and timestamps at the request boundary. Use pagination with a bounded
page size. Mutations require the existing session and CSRF protection. Responses
containing message or family data are `Cache-Control: no-store`. Do not expose
provider errors or stack traces.

## Storage, privacy, and audit

- Add versioned, additive migrations to local Supabase only. No hosted database
  changes, destructive schema edits, or local data reset.
- Persist conversation participants, messages, announcement audiences, and
  per-profile read state with server-generated IDs and UTC timestamps. Enforce
  one-to-one participant uniqueness and prevent duplicate conversations for the
  same participant pair.
- Keep privileged Supabase credentials server-side. Database access must enforce
  participant, active-role, daycare, and current-assignment boundaries in
  addition to Flask checks; do not grant browser clients broad message-table
  access.
- Never persist guardian passwords, Auth tokens, raw request bodies, or
  unnecessary guardian contact details. V1 collects no new guardian PII.
- Activity Log integration and content-retention periods remain open decisions
  below. Message bodies must never be copied into audit events.

## Tech stack and structure

- Flask 3.1.3 and the existing `auth.py` session/role/CSRF boundary.
- Local Supabase PostgreSQL for durable records; Redis remains the existing
  server-side session and shared-rate-limit service.
- React 19, Vite 8, JavaScript/JSX, existing project-owned shadcn/ui
  components, Lucide icons, and the Node built-in test runner.
- Flask/API and authorization code: `portal_communications.py`, registered by
  `app.py`; tests under `tests/`.
- Schema and database-policy tests: `supabase/migrations/` and
  `supabase/tests/`.
- React route, pages, feature helpers, and tests: `frontend/src/`.
- Keep route-to-API contracts in this spec; do not put authorization decisions
  in React.

## Code and visual conventions

Use the existing Python and JavaScript formatting, module patterns, and API
envelopes. Keep JSON fields in the existing snake_case convention:

```json
{
  "data": {
    "id": "server-generated-uuid",
    "body": "Plain-text message",
    "sender": {
      "label": "Parent/Guardian",
      "student_name": "linked Student name"
    },
    "created_at": "UTC timestamp"
  }
}
```

Use the project-root `DESIGN.md` as the visual source of truth: light ICARE
surfaces, existing colors and typography, 44px minimum targets, visible focus,
and narrow-screen reflow. The awesome-design-md Slack reference was consulted
for inbox/conversation hierarchy and message grouping only. Do not copy its
branding, palette, typography, pill buttons, or gradients.

## Commands and verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
supabase test db
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Use disposable local accounts and local Supabase/Redis for authenticated
browser verification. Test the role matrix, assignment changes, Student
password re-authentication, CSRF, pagination, scheduled/active/expired
announcements, read state, duplicate sends, storage errors, and representative
existing role routes. Inspect API responses and browser network/console output.
Check keyboard use, focus, contrast, and layouts at 320, 768, 1024, and 1440 CSS
pixels without horizontal overflow.

## Boundaries

- **Always:** use real role-scoped local data; authorize each request server-side;
  validate at API boundaries; escape message text; protect mutations with CSRF;
  keep secrets server-side; keep fixture data out of production; report success
  only after durable writes commit.
- **Ask first:** hosted Supabase changes, new Parent/Guardian roles or accounts,
  new guardian contact-data collection, external messaging providers,
  attachments, changing existing authentication, or exposing message content to
  Activity Log.
- **Never:** add a separate Parent dashboard/login, permit Student-to-Student
  messages, allow Teachers to message unassigned families, let Super Admin read
  family DMs, trust client-supplied authorization fields, store passwords or
  tokens, or fabricate message/announcement activity.

## Success criteria

- Only exact protected communication document/API routes are reachable by
  authenticated authorized roles; anonymous and wrong-role access is denied.
- Every direct-message recipient, conversation read, and send obeys the matrix
  above and rechecks live assignment/daycare state on the backend.
- Student-account private sends fail without valid password re-authentication;
  no password or token is persisted, logged, or returned.
- No account can read another account's private conversations; no Student can
  contact another Student; no Super Admin can access family conversations.
- Announcement role targeting, schedule start, expiry, and per-recipient read
  state work; authors receive aggregate read counts only.
- The UI uses verified persisted data and has loading, empty, error, and
  unavailable states with keyboard and responsive acceptance.
- Existing authentication, role destinations, learning games, and unrelated
  portal workflows remain unchanged. No separate Parent role or dashboard is
  introduced.
- Local migration/database, Python, frontend test, lint, build, and browser
  checks pass; hosted Supabase remains untouched.

## Out of scope (deferred)

- Separate Guardian identity, account, login, dashboard, or contact directory.
- Student-to-student messaging, group chats, attachments, email/SMS/push delivery,
  message editing/deletion, and external integrations.
- Teacher-authored announcements.
- Cross-daycare or multi-tenant access.
- Help & Support and Reports & Insights, which remain later modules in the
  capability map.

## Open decisions before approval

1. **Teacher history after assignment ends:** proposed default is that the
   Teacher immediately loses both read and write access to that Student's
   conversation. Should historical messages instead remain read-only?
2. **Retention:** propose a bounded retention policy for message bodies and
   expired announcement bodies. No duration is inferred from the Activity Log's
   separate 30-day retention rule.
3. **Activity Log:** the capability map lists it as a dependency for auditable
   administrative writes, while Activity Log V1 currently records session
   events. Proposed minimum is metadata-only announcement create/schedule
   events, with no message-send or message-body audit. Approve this boundary or
   specify a different audit scope.
4. **Rate limits:** approve thresholds for a Redis-backed communications limit.
   The endpoint contract bounds payloads and pages, but no new threshold is
   silently chosen here.
