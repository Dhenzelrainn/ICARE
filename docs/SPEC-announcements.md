# Spec: Announcements

Status: approved for local implementation on 2026-11-30  
Intent: [`intent/announcements.md`](intent/announcements.md)

This standalone Super Admin announcements slice supersedes the Announcements
section in the proposed [`SPEC-portal-communications.md`](SPEC-portal-communications.md).
That proposal's direct-message scope and role-targeted announcement permissions
remain unapproved and are not part of this feature.

## Objective

Replace the Super Admin Announcements Coming soon destination with a working
management page and give all roles an authenticated way to read published
announcements and their in-app notifications.

## Scope and permissions

- The application serves one standalone daycare. An announcement has no
  daycare selector or role targeting.
- `SuperAdmin` is the only role allowed to create, publish, schedule, edit, and
  manually archive announcements.
- Super Admin can review every status. A Super Admin can edit or archive only
  an announcement they authored.
- Active `SuperAdmin`, `Admin`, `Teacher`, and `Student` profiles can read
  published announcements and their attachments.
- Readers cannot see Draft, Scheduled, Expired, or Archived announcements.
- Other roles cannot manage announcements.
- Only in-app notifications are included. Email, SMS, push, and direct messages
  are out of scope.

## Content and attachments

- Each announcement has a required plain-text title and body.
- Limit titles to 160 characters and bodies to 10,000 characters.
- Accept up to five attachments per announcement, at most 10 MiB each and 50
  MiB combined.
- Accept JPG/JPEG, PNG, WebP, and PDF only. Validate the extension, declared
  media type, and file signature on the server.
- Store files in a private Supabase Storage bucket with server-generated object
  paths. Never use a client filename as a storage path.
- Super Admin can attach files when creating an announcement. V1 does not edit
  attachments after creation.
- Generate a short-lived signed URL only after the Flask API has authorized the
  requester and confirmed the announcement is visible to that role.

## Status and time rules

Persist lowercase statuses: `draft`, `scheduled`, `published`, `expired`, and
`archived`. Display title-cased labels.

- `Draft` saves without publishing or notifying anyone.
- `Scheduled` requires a future publish date and time. It becomes `Published`
  at that time.
- `Publish now` becomes `Published` immediately.
- Optional expiration is disabled by default. Expiration must be later than
  the effective publish time. For a draft, enforce that comparison when the
  draft is published or scheduled.
- A Published announcement without expiration remains visible until manually
  archived.
- Expiration changes status to `Expired` and hides the announcement from the
  audience. Keep the row and attachments for Super Admin history.
- Manual archive changes a Published announcement to `Archived` and hides it
  from the audience. Keep the row and attachments for Super Admin history.
- Display timestamps in `Asia/Manila`. Parse user-entered local date-times as
  Manila time and persist timezone-aware UTC timestamps.
- Enforce schedule, expiration, and date-order rules on the backend. The
  database transition function is idempotent and runs through existing
  `pg_cron`; API reads also process due transitions before returning data.
- Create one unread in-app notification per active profile when the status
  first becomes `Published`, including a scheduled announcement at its
  scheduled time. Never notify Draft or future Scheduled announcements.
- A profile's notification is marked read by that profile only. The sidebar
  shows the current profile's unread count and refreshes it while the app is
  open. Expired or Archived announcements are not shown in the audience list.

## Interface contract

Protected document routes:

- `GET /super_admin/announcements`: Super Admin management page, served through
  the explicitly approved React-host route exception.
- `GET /announcements`: audience page for all four active roles, served through
  the explicitly approved React-host route exception. The current authenticated
  role selects the existing role shell.

JSON routes:

- `GET /api/superadmin/announcements?status=&cursor=&limit=` returns a
  paginated management list with attachment metadata and `can_edit`.
- `POST /api/superadmin/announcements` accepts multipart fields
  `title`, `body`, `publish_option` (`draft`, `scheduled`, or `publish_now`),
  optional `scheduled_at`, optional `expires_at`, optional
  `expiration_enabled`, and up to five `attachments`. Local date-time strings
  use `YYYY-MM-DDTHH:MM` and are interpreted in Asia/Manila.
- `PATCH /api/superadmin/announcements/<uuid>` updates an owned announcement's
  title, body, schedule choice, and optional expiration. It does not accept
  client-supplied author, status, published timestamp, or notification data.
  Submit the fields as `application/x-www-form-urlencoded`, including the
  existing `csrf_token` form field.
- `POST /api/superadmin/announcements/<uuid>/archive` archives an owned
  Published announcement.
- `GET /api/announcements?cursor=&limit=` returns only Published announcements
  that have not expired, plus the current profile's read state.
- `GET /api/announcements/unread-count` returns the current profile's unread
  count.
- `POST /api/announcements/<uuid>/read` marks the current profile's notification
  read if the announcement is currently Published and visible.
- `GET /api/announcements/<uuid>/attachments/<uuid>` returns a short-lived
  signed URL after rechecking role and announcement visibility. Super Admin
  may retrieve attachments for historical records.

All successful JSON responses use `{ "data": ... }`; failures use
`{ "error": "..." }` with an appropriate HTTP status. Validate request shape,
UUIDs, page size, title/body lengths, status transitions, timestamps, file
count, sizes, MIME types, and file signatures at the Flask boundary. Mutations
require the existing session and CSRF token. Use `Cache-Control: no-store` for
announcement and notification responses. Do not expose Supabase errors or
stack traces.

## Data and security

- Add only additive, versioned local Supabase migrations. Do not connect to or
  change a hosted project. Do not reset local data.
- Persist announcements, attachment metadata, and per-profile notification
  state in PostgreSQL with server-generated UUIDs and UTC timestamps.
- Use the private `announcement-attachments` Storage bucket. Never expose a
  service key or raw object path to the browser.
- Flask remains authoritative for authentication, role checks, CSRF, database
  access, and writes. Browser clients do not query Supabase directly.
- Restrict database and Storage access to the server. Recheck active identity,
  role, authorship, and Published visibility for each API request.
- Treat all uploaded bytes, names, MIME declarations, date values, and request
  fields as untrusted. Use generated storage paths and generic external errors.
- Do not add Redis or any new dependency.

## UI and visual direction

Use the project-root `DESIGN.md` as the source of truth: Light Soft SaaS with
Playful Educational Minimalism, ENERGY 2 / RHYTHM 2 / MOTION 1, ICARE colors and
type, existing shadcn/ui components, visible form labels and focus, and
responsive reflow with no page-wide horizontal overflow. Compose the
management list around the Super Admin's decisions: review status, edit an
owned announcement, or archive a published one. The audience view prioritizes
the published message and its attachments.

The awesome-design-md Airtable reference was consulted for information
hierarchy and list scanning only. Do not copy its branding, color palette,
typography, or marketing-page layout.

## Acceptance criteria

- Anonymous users receive 401 from APIs and are redirected from protected
  documents. Non-SuperAdmin roles receive 403 from management APIs.
- All four active roles can list and read Published announcements, but cannot
  retrieve unpublished, Expired, or Archived content or attachments.
- Only the authoring Super Admin can edit or archive an announcement.
- Draft, Scheduled, Publish now, manual archive, and automatic expiration
  produce the documented persisted statuses.
- A scheduled announcement produces exactly one notification per active
  profile at publication. Drafts and future Scheduled announcements produce
  none.
- Expired and Archived records remain available to Super Admin for history and
  are hidden from every audience endpoint.
- Invalid expiration ordering, invalid schedule times, unsupported file types,
  mismatched file signatures, over-count files, and over-limit files are
  rejected on the server.
- Manila date-times round-trip to UTC storage and display as Manila time.
- Loading, empty, error, and success states are available. The notification
  count is role-scoped to the current profile and updates while the app is open.
- Local database, Python, frontend, build, and browser checks pass. No hosted
  Supabase changes, new dependencies, or unrelated route changes are included.
