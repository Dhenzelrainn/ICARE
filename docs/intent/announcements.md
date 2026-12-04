# Announcements: Confirmed Intent

## Outcome

Replace the Super Admin Coming soon destination with a working Announcements
feature.

## Users and permissions

- Super Admin is the only role that can create, publish, schedule, edit, and
  manually archive announcements.
- All roles in this standalone daycare system are the audience.

## Publishing and lifecycle

- Support Draft, Scheduled, and Publish now creation choices.
- Support the statuses Draft, Scheduled, Published, Expired, and Archived.
- Publish now makes an announcement visible immediately.
- A scheduled announcement becomes visible at its scheduled publish time.
- Create an in-app notification for all roles when an announcement becomes
  Published. Do not notify while it is a Draft or before a Scheduled
  announcement is published.
- Expiration is optional and disabled by default. Without expiration, a
  Published announcement stays visible until manually archived.
- An expired announcement is hidden from its audience but retained in the
  database. Super Admin can review Expired and Archived announcements.
- Super Admin can manually archive a Published announcement at any time.
- Validate on the backend that an expiration timestamp is later than the
  publishing timestamp. Enforce scheduled publishing and expiration on the
  backend.

## Content, attachments, and time

- Support image attachments in JPG, PNG, and WebP formats.
- Support file attachments in PDF format.
- Limit each announcement to five attachments, 10 MiB per file, and 50 MiB
  total.
- Display dates and times in Asia/Manila and store timestamps in UTC.

## Constraints

- Follow the ICARE design system and use the existing shadcn/ui components.
- Do not add Redis or unnecessary dependencies.
- Do not introduce multi-daycare targeting or allow other roles to manage
  announcements.
- Keep the in-app notification behavior distinct from email, SMS, or push
  notifications; those channels were not requested.

## Implementation choices

- Use a private Supabase Storage bucket and server-generated object paths. Only
  authenticated, authorized Flask routes can issue short-lived attachment URLs.
- Persist per-profile in-app notification/read records when an announcement
  becomes Published. Show the unread count beside Announcements in each role's
  sidebar.
- Run scheduled publish and expiration transitions in PostgreSQL with the
  existing `pg_cron` extension. Also process due transitions before API reads
  so a delayed cron run cannot expose stale status.
- Keep announcement body text plain text. Do not add rich-text HTML, external
  email/SMS/push delivery, or attachment editing after creation.
