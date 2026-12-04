# Spec: Help & Feedback V1

Status: approved for local implementation on 2026-11-30 | Capability:
`help-feedback`
Replaces the proposed `help-support` scope in
[`CAPABILITY-MAP-live-portal-features.md`](CAPABILITY-MAP-live-portal-features.md).

## Objective

Replace the disabled Support requests entry with one Help & Feedback page.
Student accounts shared with parents/guardians, Teachers, and Admins can report
an iCare bug, a UI/UX issue, or a feature request. Super Admin reviews reports
and updates their status. Each submitter can see only reports created by their
own account.

The first version focuses on report intake and status tracking. Help articles,
FAQs, and known-issue notices wait until their content is verified.

## Scope and permissions

| Actor | Submit reports | Read reports | Change status |
| --- | --- | --- | --- |
| Student account shared with Parent/Guardian | Yes | Own reports only | No |
| Teacher | Yes | Own reports only | No |
| Admin | Yes | Own reports only | No |
| Super Admin | No | All reports | Yes |
| Anonymous or inactive account | No | No | No |

- Use the existing `Student` role for the shared Student/Parent account. Do not
  add a separate Parent role, account, login, or dashboard.
- The Flask session supplies the reporter ID and role. Ignore any reporter,
  role, or daycare identity supplied by the browser.
- Only Super Admin can view the cross-role inbox or update report status.
- The Student, Teacher, and Admin views never reveal another account's reports.

## V1 behavior

- A report has one category: `bug`, `ui_ux`, or `feature_request`.
- Each report has a required title of 1 to 160 characters and a required plain
  text description of 1 to 4,000 characters. Trim surrounding whitespace.
- New reports start with status `new`. Super Admin may set status to `new`,
  `in_review`, or `resolved`. Setting a report back to an open status clears its
  resolution timestamp.
- Show the submitter their own reports and current status. Show Super Admin all
  reports, newest first, with a status filter and a status update action.
- The page displays a short reminder not to include a child's full name or
  private information in a report.
- Resolved reports are deleted after 180 days from their latest resolution.
  Unresolved reports remain available. Re-resolving a report starts a new
  retention period.
- Status changes are not written to Activity Log in V1. Audit integration is a
  separate follow-up.

## Explicitly out of scope

- Help articles, how-to guides, FAQs, and known-issue notices.
- Attachments, comments, replies, email, push notifications, urgency or priority
  scoring, and report deletion controls.
- A separate Parent account or role.
- Activity Log integration for report status changes.
- Hosted database changes, deployment, or new dependencies.

## Interface contract

Protected document route:

- `GET /help-feedback` serves the page inside the existing role shell for
  Student, Teacher, Admin, and Super Admin.

JSON routes:

- `GET /api/help-feedback/reports?status=&cursor=&limit=` returns the current
  user's reports for Student, Teacher, and Admin. For Super Admin it returns
  all reports and supports filtering by status. Results are ordered by
  `created_at` descending, then ID descending. The default page size is 20 and
  the maximum is 100.
- `POST /api/help-feedback/reports` accepts `category`, `title`, and
  `description` from Student, Teacher, and Admin. The server sets reporter ID,
  role, status, and timestamps.
- `POST /api/superadmin/help-feedback/reports/<uuid>/status` accepts only
  `status` and `csrf_token`. Only Super Admin may call it.

Successful JSON responses use `{ "data": ... }`; failures use
`{ "error": "..." }` with an appropriate HTTP status. Mutations require the
existing authenticated session and CSRF token. Use `Cache-Control: no-store`.
Reject duplicate or unsupported fields, invalid categories and statuses,
invalid UUIDs, out-of-range pagination, and over-limit or blank text. Do not
expose database errors or stack traces.

## Data, privacy, and security

- Store reports in a new additive Supabase migration, applied and tested only
  against the local stack after confirming its URL is loopback. Do not connect
  to or change a hosted project.
- Persist a server-generated UUID, reporter profile ID, category, title,
  description, status, creation/update timestamps, and nullable resolution
  timestamp.
- Enable RLS and deny direct browser-role access. Flask remains authoritative
  for authentication, role checks, CSRF, validation, and database access.
- Collect no reporter email, child identity, attachment, or other new profile
  fields. Display a Student reporter as a Student account, not as a separately
  verified guardian.
- Render descriptions as plain text. Bound input length and page size. Keep
  report text out of logs and error responses.
- Schedule local PostgreSQL cleanup for resolved reports older than 180 days.
  Test both expiry and retention of unresolved reports.
- Do not reset local data or run a hosted migration.

## Tech stack and project structure

- Flask 3.1.3 owns protected routes, API validation, authorization, CSRF, and
  writes. Supabase PostgreSQL is accessed only from the server.
- React 19, Vite 8, JavaScript/JSX, the existing project-owned shadcn/ui
  components, Lucide icons, and the Node built-in test runner provide the UI.
- Keep the backend route/store and validation code in focused
  `help_feedback*.py` modules registered from `app.py`.
- Add the exact protected route to the existing Flask role authorization matrix
  and React route allowlist. Do not add a catch-all route.
- Add the React page, CSS, and tests under `frontend/src/`; add Python API/store
  tests under `tests/`; add local RLS/retention tests under `supabase/tests/`.
- Update `ROLE_NAVIGATION` so the existing Support requests entry becomes Help
  & Feedback for Super Admin, and add the same destination to Admin, Teacher,
  and Student navigation.
- Update the live portal capability map after this spec is approved.

## Code and visual conventions

Use the existing Flask API envelope and React request client:

```json
{
  "data": {
    "report": {
      "id": "server-generated-uuid",
      "category": "bug",
      "title": "Attendance page does not load",
      "description": "The page stays blank after I choose a date.",
      "status": "new",
      "created_at": "UTC timestamp"
    }
  }
}
```

The example illustrates the response shape only. Do not seed it as real report
data.

Use project-root `DESIGN.md` as the visual source of truth: Light Soft SaaS with
Playful Educational Minimalism, ICARE tokens and typography, compact readable
surfaces, 44px minimum targets, visible focus, and mobile reflow. Use the
existing role shell and shadcn/ui form primitives. Keep the report form and
report list visually distinct because they serve different actions.

The awesome-design-md Intercom reference informed the help-request hierarchy.
The Linear reference informed issue-list scanning and status visibility. Do not
copy either product's branding, palette, typography, or layout.

The screen job is to submit or review a report. Keep the layout centered on that
task rather than adding dashboard metrics or fabricated help content.
Use ENERGY 2 / RHYTHM 2 / MOTION 1 from `DESIGN.md`; motion is limited to
interaction feedback.

## Commands and verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
supabase test db
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Before `supabase test db`, confirm the CLI target is the local stack. Never use
`--remote`, `--linked`, hosted credentials, or hosted database tools for this
feature. Verify the browser flow with local fixture or disposable local
accounts, including keyboard operation and 320, 768, 1024, and 1440 pixel
layouts. No hosted or production browser session is in scope.

## Acceptance criteria

- Student, Teacher, and Admin can open the exact Help & Feedback page, submit a
  valid report, and see that report with its current status.
- Super Admin can open the page, list all reports, filter by status, and update
  a report status. Status changes appear to the original submitter.
- Anonymous and inactive users cannot access the protected page or APIs.
- Non-Super Admin callers cannot read another account's reports or update any
  report status. Client-supplied identities never affect authorization.
- Invalid categories, status values, fields, lengths, UUIDs, and page sizes are
  rejected at the Flask boundary. Mutations without a valid CSRF token fail.
- Resolved reports older than 180 days are removed; unresolved reports are
  retained.
- Loading, empty, error, validation, submission-success, and status-update
  states are clear and keyboard accessible. Layout has no horizontal overflow
  on the required viewport widths.
- Python tests, local database tests, frontend tests, lint, and build pass.
- Existing authentication, role workflows, and unrelated routes remain
  unchanged. No hosted database state is read or written.

## Boundaries

- **Always:** authorize each request server-side; validate at API boundaries;
  keep report text plain; keep user reports private to their owner except for
  the Super Admin review queue; use local database changes only.
- **Ask first:** hosted database changes, report attachments, external
  notification services, a separate Parent role, or deployment.
- **Never:** trust client-supplied role or reporter IDs, expose reports across
  accounts, store unnecessary personal data, or include report descriptions in
  logs.

## Open questions

None. The V1 deferrals, shared Student/Parent account, Super Admin ownership,
local-only database scope, 180-day resolved-report retention, field limits, and
status labels were approved with this spec.
