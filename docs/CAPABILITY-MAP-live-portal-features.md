# Capability Map: Live iCare Portal Features

Target: the normal localhost Flask app backed by local Supabase and Redis, not the fixture preview. Preserve existing role pages and workflows. Verify representative existing routes against each role as new modules land; track preview-only or explicitly unavailable legacy functionality separately instead of reporting it as live.

| Module | Responsibility | Dependencies |
| --- | --- | --- |
| `activity-log` | Audit login/logout and important actions; review login metadata and revoke one eligible session | Existing Flask Auth, Supabase, Redis |
| `announcements` | Super Admin-authored drafts, scheduled/published announcements, attachments, expiration, archiving, and in-app notifications for all roles | Existing Flask Auth, local Supabase PostgreSQL, private Storage, and `pg_cron` |
| `portal-communications` | Search eligible staff and family contacts; support permission-scoped staff and Student-account Parent/Guardian direct messages | Existing role profiles, Student links, and Teacher assignments; `activity-log` for auditable administrative writes |
| `help-feedback` | Student-account, Teacher, and Admin bug/UI/UX/feature reports with submitter status tracking and Super Admin triage | Existing Flask role authorization, local Supabase PostgreSQL, and `pg_cron` retention |
| `reports-insights` | Role-authorized aggregates from verified enrollment, attendance, staff/student, and game-activity sources | Existing verified records; unavailable states for unsupported metrics |

Build order: verify the existing localhost stack, then `activity-log`,
`announcements`, `portal-communications`, `help-feedback`, and
`reports-insights`. The approved local scopes are defined in
[`SPEC-announcements.md`](SPEC-announcements.md) and
[`SPEC-help-feedback.md`](SPEC-help-feedback.md); the remaining capabilities
retain their own approval gates. Use project-owned shadcn/ui components and
`DESIGN.md` for the UI. No hosted migration or deployment is included.
