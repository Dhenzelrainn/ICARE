# Supabase Role-Read Data Contract

Status: AUTH-01 inventory plus role, lifecycle, and archive-history decisions,
based on current routes, Jinja bindings, and legacy schema references. Product
scope is one public standalone daycare with municipal Admin users. The user
approved one SuperAdmin data read: the non-archived Admin Accounts list with
fields `id`, `username`, `role`, `status`, and `created_at`. All other
SuperAdmin data reads and SuperAdmin writes remain blocked. The separately
approved TB-02 Admin-management and Teacher-attendance writes are tracked
outside the AUTH read milestone. Local RLS scope remediation was applied and
verified on 2026-11-27; no hosted Supabase changes were made.

## Evidence and limits

- The hosted Supabase project has not been changed. The local project is the
  development target; legacy import is not part of this feature.
- In the current `app.py`, AUTH-05 provides Supabase-backed login and session
  validation. The `/super_admin/admins` handler calls a field-limited RPC with
  the signed-in user's access token; other unimplemented database-backed
  handlers still return HTTP 503.
- Test fixtures under `tests/` are rendering-only and are not production data.
- The two checked-in Alembic migrations are incomplete schema changes and use
  MySQL-specific types/operations. Do not apply them to Supabase.
- Previous tracked application code is used only to identify legacy table and
  relationship clues. Its `users` password/auth design and hard-coded
  credentials are not part of the new design.

## Access contract

| Identity | Intended read scope |
| --- | --- |
| Anonymous | No role-page or role-data reads. |
| SuperAdmin | Technical-owner/bootstrap role. Explicitly approved local exception: read non-archived Admin profiles on `/super_admin/admins`, limited to `id`, `username`, `role`, `status`, and `created_at`. No other operational reads or writes are approved; no access to teacher, student, child, or family records. |
| Admin | Municipal users read the sole public daycare's approved operational records. |
| Teacher | Reads only batches assigned to the signed-in Teacher, with roster and attendance records dated within the assignment period. Current assignments permit separately approved attendance writes; ended assignments are read-only. Section membership or a submitted ID alone does not grant access. |
| Student | Only the student record linked to the signed-in identity in the sole daycare. Legacy identity matching remains open. |

## Confirmed feature decisions

- This product serves one public standalone daycare. The Municipality is the
  operational Admin; there is no daycare onboarding, tenant switching, or
  cross-daycare management in product scope.
- Retain the existing `daycares` table and profile `daycare_id` references as
  internal scope keys. Provision one daycare only; do not add daycare
  onboarding, tenant selection, or cross-daycare management. The schema remains
  structurally capable of multiple daycare IDs, and RLS is tested to isolate
  them. Do not reset or destructively alter the local schema.
- The sole daycare has a required, validated `timezone_name`. The local calendar
  date for assignment checks and the local time for recurring schedules come
  from that daycare timezone.
- No daycare/tenant identifier is selected by the user or accepted from request
  parameters. Teacher access remains assignment-scoped; Student access remains
  linked-profile-scoped. The existing profile/daycare relationship is retained
  as an internal scope key.
- A student record may exist before login provisioning. Its optional link to a
  Student profile is unique when present.
- `public.profiles` remains the canonical login identity for all roles. Future
  Teacher-to-batch assignments reference Teacher profile IDs; no separate
  Teacher account table is introduced.
- The new target uses one `public.students` record per canonical student, with
  first/last name, sole-daycare association, and an optional Student-profile link. It does
  not copy legacy enrollment, family, or account tables.
- `public.student_batch_placements` stores the date-bounded relationship
  between that student and a batch. A student may belong to multiple batches;
  the start and end dates are inclusive, and the same student/batch pair cannot
  have overlapping placement periods.
- `public.attendance_records` stores one `Present`/`Absent` value per placement
  and calendar date, plus the original Teacher and recording timestamp.
- `public.attendance_correction_history` stores immutable prior/new status,
  Teacher actor, and correction timestamp events. Database triggers append
  these events in the same transaction as the attendance update.
- Active municipal Admins manage approved student records and placements in
  the sole daycare. Student reads are limited to the linked record and
  placements; Teacher roster access remains gated on batch assignments.
  The only approved SuperAdmin operational read is the Admin Accounts list
  described below; all other cross-role operational reads remain blocked.
- Attendance uniqueness is one record per student-batch placement per calendar
  date. A student with multiple placements may have a record for each placement
  on the same date.
- The existing form uses `Present` and `Absent`. A current assigned Teacher may
  correct a saved status; each correction retains the prior/new status, actor,
  and timestamp. Corrections update the canonical attendance row and do not add
  a duplicate attendance record.
- Teacher access comes from batch assignments. Ended assignments allow
  read-only access to batch, roster, and attendance records from the assignment
  period. Attendance creation or correction requires an active assignment that
  covers both the daycare's current local date and the attendance date.
- Municipal Admins can read attendance and correction history in the sole
  daycare. Teachers can read them only for assigned batches and dates in their
  assignment period. Attendance writes are limited to currently assigned
  Teachers; Admin and SuperAdmin writes are not granted. SuperAdmin reads of
  attendance and correction history are blocked.
- Batch schedules are one or more weekly recurring slots in the sole daycare's local
  time, bounded by the school year. Conflict checks compare same-weekday slots
  across overlapping dates.
- Archiving a school year, section, or batch preserves assignments, placements,
  attendance, and authorized historical reads while blocking new operations on
  the archived item. Restoring it enables future operations without rewriting
  prior history.
- The new Supabase project is canonical for future records. Existing legacy
  tables are discovery evidence only; data import and reconciliation require a
  separate approval.
- The supplied feature text is complete for this iteration. Activity mutations
  remain deferred because no specific activity operation or permission was
  given.
- The static learning-game pages stay public because they carry no role data
  and are not role read views.
- An earlier AUTH-06 decision granted SuperAdmin global cross-role read access.
  The local 2026-11-24 hardening migration removes those operational table
  policies. The only approved exception is the field-limited Admin Accounts
  RPC; do not restore other cross-role reads without separate approval.
- Local migrations add the `daycares` relationship and timezone, the
  `school_years` → `sections` → `batches` hierarchy, canonical students and
  placements, Teacher-to-batch assignments with recurring schedule slots, and
  attendance with immutable correction history. They were applied and tested
  against local Supabase. The 2026-11-27 forward migrations restrict daycare
  metadata and add assignment-scoped Teacher roster/section reads without
  granting SuperAdmin operational access. The local pgTAP suite passes 226
  assertions; static schema tests pass. No hosted Supabase schema, account,
  record, or credential was created or changed.

For the first read-only milestone, role accounts will be provisioned through a
controlled manual process. Public self-sign-up must be disabled; email/password
sign-in remains available to provisioned accounts. The exact authorized
operator and procedure must be documented before provisioning accounts.

Profile account state is `active`, `inactive`, or `archived`, independently of
the four application roles. Provisioning must explicitly set the state; no
default state grants access. A legacy `InactiveAdmin` maps to an `Admin` role
with `inactive` state, subject to verification when legacy data is migrated.
Usernames are nonblank and unique by exact stored text; case normalization is
not part of AUTH-02 and must be consistent with the AUTH-05 lookup behavior.
AUTH-05 trims surrounding whitespace from the submitted login name and then
matches the stored value exactly and case-sensitively.

These are target scopes, not a description of which views currently return
live data. AUTH-05 authenticates through Supabase Auth, keeps its tokens in the
server-side session, and revalidates the active profile role and daycare
reference on authenticated requests. AUTH-06 denies SuperAdmin access to
Admin, Teacher, and Student routes. Local RLS scopes operational tables to
daycare, linked Student identity, and Teacher batch assignments; the daycare
table grants active Admins and Teachers only `id` and `timezone_name`.
SuperAdmin's earlier operational table policies remain removed. Most
database-backed role handlers still return `503`; the Admin Accounts RPC is
the only live operational data read.

## Read-view inventory

Fields below are the minimum currently displayed or consumed by the template.
They are not a request to select whole rows. Fields marked personal or
high-sensitivity must be returned only to the role and record scope listed.

### Student

| GET surface | Template | Required data and scope |
| --- | --- | --- |
| `/Dashboard` | `templates/Dashboard.html` | One linked student record: `first_name`, `last_name`, `gender`, `age`, `street`, `barangay`, optional `profile_image`; the displayed mother/father/guardian names and occupations. Child identity/address and family details are personal data. Static game-category cards do not require database reads. No game-score write is in scope. |

The profile currently combines student and family fields in one template
object. The source record for each field (student profile versus enrollment)
must be confirmed before schema design. Do not return another student's record
by accepting a client-supplied ID.

### Teacher

| GET surface | Template | Required data and scope |
| --- | --- | --- |
| `/teacherdashboard` | `templates/TEACHER/teacherdashboard.html` | Teacher `first_name`, `surname`, `position`, `username`, and `profile_image`; assigned-student count; report count; optional leaderboard tuples containing game label, student ID/name, and average score. Student names and scores are personal student data. Confirm the score source and teacher-to-student assignment before querying. |
| `/teacher/students` | `templates/TEACHER/teacher_Students.html` | Active and graduated assigned students: student ID, linked enrollment first/last name, gender, section, `enrolled_at`, and `graduated_at`; search text and selected section are query/view state. |
| `/teacher/view_student/<id>` | `templates/TEACHER/teacher_view_student.html` | One assigned student: child name, nickname, birthday, age, gender, plus displayed parent/guardian names, occupations, contacts, education, and school fields. Child and family details are high-sensitivity personal data; confirm which family fields Teachers need before including them in a query. |
| `/teacher/attendance/calendar?month=&year=` | `templates/TEACHER/teacher_attendance_calendar.html` | Calendar days, month, and year are computed in Flask; the current template does not consume attendance records. No domain-table read is required for the present view. |
| `GET /teacher/attendance/<selected_date>` | `templates/TEACHER/teacher_attendance_date.html` | The assigned student IDs/names for the form and saved records for that date: student name, attendance status, recorder, and timestamp. Attendance is sensitive student data. The same route's `POST` is a deferred write and must not mutate data in this milestone. |
| `/teacher_Progress` | `templates/TEACHER/teacher_Progress.html` | Assigned students' first/last names and displayed progress percentage. The legacy source references `game_scores`, but its schema and progress calculation are unverified. |

The current Teacher Reports page (`/teacher/reports`, template
`teacher_Reports.html`) and `/submit_report` (`submit_report.html`) are report
submission forms, not a report-history view. Their GET rendering needs a list
of assigned student IDs, names, and sections; report submission/upload is a
deferred write. No teacher-facing read-only report-history template was found.
Do not create one or count the submission form as a completed read view without
separate scope confirmation.

There is also a route/template parameter mismatch to resolve during the
Teacher slice: the dashboard leaderboard calls `url_for('view_student',
student_id=...)`, while the current `view_student` route requires `id`; the
Teacher detail route is named `teacher_view_student` and also requires `id`.
Do not silently add or rename a route as part of this contract.

### Admin

| GET surface | Template | Required data and scope |
| --- | --- | --- |
| `/admin_dashboard` | `templates/ADMIN/admin_dashboard.html` | Signed-in Admin name and profile image; counts for teachers, students, and activities. Counts must be scoped to the authorized daycare. |
| `/admin/profile` | `templates/ADMIN/admin_profile.html` | Signed-in Admin's username/email and displayed own-profile details: mobile, gender, birth date, age, street, barangay, and profile image. Personal data; self-only. |
| `/admin_students` and `/admin_graduated_students` | `templates/ADMIN/admin_students.html` | Student ID, first/last name, section, status, enrollment date, and graduation date; active/graduated view and search state. |
| `/admin/archived_students` | `templates/ADMIN/admin_archived_students.html` | Archived student ID, first/last name, section, email, and archive date. Personal data. |
| `/admin_students_accounts` | `templates/ADMIN/admin_students_accounts.html` | Student-account ID, first/surname, username, creation date, active state, plus search/show-all state. No password or credential material. |
| `/admin_teachers` | `templates/ADMIN/admin_teachers.html` | Teacher ID, first/last name, position, status, plus search state. |
| `/view_teacher/<id>` | `templates/ADMIN/view_teacher.html` | One teacher's displayed name, username, position/status, age, birth date, gender, mobile, email, barangay, street address, and profile image. Staff personal data; sole-daycare scope. |
| `/admin_students` detail links: `/view_student/<id>` and `/view_admin_student/<id>` | `templates/ADMIN/view_student.html`; `templates/ADMIN/view_admin_student.html` | Student ID/name, section, address, age, year enrolled/status where displayed; the enrollment-linked detail also displays child's nickname/birthday and parent/guardian names, occupations, contacts, education, and school. Child/family information is high-sensitivity; return only for the authorized student record. |
| `/admin_enrollment` and `/admin/view_enrollment/<id>` | `templates/ADMIN/admin_enrollment.html`; `templates/ADMIN/admin_view_enrollment.html` | Enrollment ID, child's name, application date/status, and search/status filter state. Detail view displays child's nickname, birthday, age, gender, and parent/guardian names, occupations, contacts, education, school, and graduation-year fields. This is high-sensitivity child/family data; confirm purpose and retention before schema rollout. |
| `/admin/reports` | `templates/ADMIN/admin_reports.html` | Report ID/type/date/content, teacher and optional student IDs/display names, and attachment availability. Reports and attachments may contain sensitive child/family information. Do not expose a raw `static` file path as the new authorization mechanism; attachment access needs a protected, role-checked design. |
| `/admin_activities` | `templates/ADMIN/admin_activities.html` | The current template is an explicit unavailable/empty state and consumes no activity records. No database table is implied by this page. |

GET routes whose primary purpose is creating/editing data are not read views for
this milestone: Admin profile editing, teacher/student-account editing,
teacher creation, and enrollment creation. Their writes remain deferred.
Static barangay lookup data is not Supabase domain data.

### SuperAdmin

Only the active Admin Accounts list has an approved read implementation. It
uses the authenticated user's access token and a narrowly scoped RPC. The
function returns only non-archived Admin rows with the approved fields and
requires an active SuperAdmin identity. Direct cross-row profile reads, other
operational reads, and every write remain blocked.

| GET surface | Template | Required data and scope |
| --- | --- | --- |
| `/super_admin/dashboard` | `templates/SUPERADMIN/superadmin_dashboard.html` | Counts for Admins, Teachers, enrolled Students, and activities. |
| `/super_admin/admins` | `templates/SUPERADMIN/superadmins_admins.html` | Approved: non-archived Admin ID, username, role, status, and creation date; username search. No write actions. |
| `/superadmin/archived_admins` | `templates/SUPERADMIN/superadmin_archived_admins.html` | Not approved; remains unavailable. |
| `/superadmin/view_admin/<uid>` | `templates/SUPERADMIN/view_admin.html` | One Admin's name, birth date, age, gender, mobile, email, barangay, street, and profile image. Staff personal data. |
| `/super_admin/teachers` and `/superadmin/archived_teachers` | `templates/SUPERADMIN/superadmin_teachers.html`; `templates/SUPERADMIN/archived_teacher.html` | Teacher ID, names, username, email, mobile, status, creation date, plus search state on the active list. |
| `/superadmin/view_teacher/<id>` | `templates/SUPERADMIN/view_teacher.html` | One Teacher's name, birth date, age, gender, email, username, mobile, barangay, street address, and profile image. Staff personal data. |
| `/super_admin/students`, `/superadmin/students/archived` | `templates/SUPERADMIN/superadmin_students.html`; `templates/SUPERADMIN/superadmin_students_archived.html` | Student ID, first/last name, section, status, enrollment/graduation dates, year filter, and search state. |
| `/superadmin/students/<sid>` | `templates/SUPERADMIN/superadmin_student_view.html` | One student's name, gender, age, section, status, enrollment date/status/barangay, and displayed parent/guardian names, contacts, occupations, and addresses. High-sensitivity child/family data. |
| `/super_admin/gamified` | `templates/SUPERADMIN/superadmin_gamified.html` | Activity ID, student ID, activity name, progress, and score. This view references legacy `activity` data; updates are deferred. |
| `GET /api/students` | No current response contract; `app.py` currently returns 503. | A SuperAdmin-protected API route exists, but its response shape and caller are not established by current templates. Decide whether it is required before defining its fields; do not infer a broad `SELECT *` contract. |

Static barangay JSON endpoints are not Supabase data routes. SuperAdmin write
actions (account creation/reset/archive/restore/delete, teacher/student
mutations, and activity updates) are excluded from this read contract.

## Legacy schema clues, not schema decisions

The two Alembic revisions alter `admin_student`, `enrollment`, `attendance`,
`reports`, `teachers`, and `students`; they do not create a complete schema.
One imports MySQL-specific types and batch operations. Previous tracked
application code also references `users`, `admin_details`, `section`,
`activity`, and `game_scores`.

This is the provisional route-to-source crosswalk from those legacy
references. It is discovery evidence only, not a decision to retain these
table names:

| Read data | Legacy source candidates | Unresolved point |
| --- | --- | --- |
| Auth/profile and account status | `users`, `admin_details`; new design is Supabase Auth plus a private profile | Use the approved `active`/`inactive`/`archived` account states, separately from role. Do not migrate password fields. |
| Admin/SuperAdmin dashboard counts | `users`, `teachers`, `admin_student`/`students`, `activity` | Confirm canonical student source and which records count as enrolled students or activities. |
| Student identity, enrollment, and family profile | `admin_student`, `enrollment`, `students` | Both student tables appear in legacy code; confirm which one is canonical and how account IDs link to it. |
| Teacher identity and student assignment | `teachers`, `section`, `admin_student` | Legacy code references section IDs, but the authoritative assignment relationship and teacher account key are not established. |
| Attendance | `attendance`, `admin_student` | Legacy reads refer to student IDs; confirm the referenced student entity and recorder identity. |
| Teacher/admin reports | `reports`, `teachers`, `admin_student` | Confirm report ownership, student association, and attachment storage/access. |
| SuperAdmin gamified list | `activity` | The visible fields are activity ID, student ID, activity name, progress, and score. Confirm relation to the student record. |
| Teacher progress/leaderboard | `game_scores`, possibly `activity` | The legacy source references both; confirm whether these are distinct data products and how progress/averages are computed. |

Legacy query references suggest, but do not prove, relationships such as:

- `admin_details.user_id` and `admin_student.user_id` pointing to a legacy
  `users` row;
- `admin_student.enrollment_id` pointing to `enrollment.id`;
- attendance rows referring to an `admin_student` ID;
- report rows referring to teacher and student IDs;
- teacher/student section assignment using `section` and `section_id`.

The legacy source references both `students` and `admin_student`, and both
`activity` and `game_scores`. Treat these as separate unresolved models until
their meaning, keys, and read semantics are verified. Do not copy the legacy
`users` authentication table or passwords into the new project. `InactiveAdmin`
must map to the `Admin` role with `inactive` account state if confirmed during
legacy data migration; it must not be added as a fifth application role.

## Data minimization and unresolved decisions

- Child names, dates of birth/age, addresses, attendance, scores, and parent or
  guardian contacts/occupations are personal data; parent/guardian contact and
  address details are especially sensitive. Teachers' birth date, contact,
  address, email, and profile image are also personal data.
- Return only fields required by the listed view and authorized scope. Never
  log passwords, Auth tokens, full profile/enrollment/report rows, or family
  contact details. Do not use service-role access for role-page reads.
- Report attachment authorization, storage location, and retention are
  unresolved. A file path in a template is not permission to expose the file.
- Legacy student identity matching and application/enrollment reconciliation
  remain separate pre-import tasks. Any future daycare provisioning must set an
  explicit timezone before creating attendance or schedule records.
- Keep the legacy `students` and `admin_student`, and `activity` and
  `game_scores`, distinctions unresolved for any future import or read work.
- Confirm the retention/deletion period and permitted audience for child/family
  enrollment details, attendance, reports, and uploaded attachments.
- Confirm whether `/api/students` is in scope and whether the Teacher Reports
  submission form's GET lookup should be available before report writes are
  restored.

The profiles, daycare, school-structure, student/placement,
Teacher-assignment/schedule, timezone, attendance, and approved Admin-profile
read-scope migrations were applied to local Supabase. All 212 pgTAP assertions passed,
along with local two-session checks for timetable conflicts, archive races, and
attendance racing with an assignment ending. No hosted Supabase schema,
account, record, or credential was created or changed.
