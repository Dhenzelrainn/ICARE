# Plan: Announcements

The implementation is governed by [`docs/SPEC-announcements.md`](../docs/SPEC-announcements.md).
Keep the work local, additive, and unstaged.

## 1. Establish contracts and regression coverage

- Add focused tests for route authorization, API input validation, time-zone
  conversion, notification visibility, attachment policy, and frontend route
  behavior.
- Confirm the local Supabase target before applying migrations. Never use a
  linked or hosted target.

## 2. Add persistence and schedule enforcement

- Add announcement, attachment metadata, and per-profile notification tables.
- Create the private Storage bucket with the approved file cap and MIME
  allowlist.
- Add an idempotent PostgreSQL function that publishes due scheduled items,
  inserts each active profile's notification once, and expires due published
  items. Schedule it with the existing `pg_cron` extension.
- Add pgTAP coverage for grants, status constraints, and scheduled/expired
  transitions.

## 3. Add Flask APIs

- Add an isolated announcement store and Flask route module.
- Enforce the role matrix centrally; require CSRF for every mutation.
- Validate local Manila times, publish/expiration ordering, content, file count,
  file size, MIME declarations, extensions, and signatures.
- Keep object keys private and generate short-lived signed URLs only after
  authorization.
- Add Python tests for authorized and unauthorized flows, storage failures,
  scheduling, archival, and error envelopes.

## 4. Add the management and audience pages

- Enable Announcements in the Super Admin sidebar and add the manager page at
  `/super_admin/announcements`.
- Add the audience route at `/announcements` and place it in Admin, Teacher,
  and Student navigation.
- Add per-profile unread counts to the shared sidebar and refresh them without
  exposing any role or identity field to the browser.
- Use existing shadcn/ui components and existing ICARE tokens. Add frontend
  contract tests for forms, status filters, attachment constraints, route
  mapping, and empty/loading/error states.

## 5. Verify

- Apply and test only local migrations.
- Run focused Python and Node tests, then full relevant suites and frontend
  build.
- Test the actual local API in the browser for Super Admin and each audience
  role, including mobile widths, attachment failures, and scheduled visibility.
- Review the task diff and `git diff --check`. Leave all files unstaged and
  uncommitted.
