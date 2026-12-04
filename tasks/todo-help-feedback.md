# Help & Feedback V1

Source spec: [`../docs/SPEC-help-feedback.md`](../docs/SPEC-help-feedback.md) |
Plan: [`plan-help-feedback.md`](plan-help-feedback.md)

## HF-01: Add local-only report schema and retention

**Description:** Add the report table, constraints, indexes, RLS/grants, and a
scheduled database cleanup for resolved reports past the approved retention
period. Confirm the Supabase target is loopback before applying or testing the
migration.

**Acceptance criteria:**
- [x] The schema stores only the approved report fields and enforces category,
  status, title/description bounds, and the resolution timestamp invariant.
- [x] RLS is enabled and direct `anon`/`authenticated` reads and writes are
  denied; the server-side role has only the grants it needs.
- [x] Cleanup removes resolved reports at least 180 days past their latest
  resolution and preserves unresolved and recently resolved reports.

**Verification:** Run the focused pgTAP file and `supabase test db` only after
confirming the active target is local. Inspect the scheduled job and verify no
linked/hosted target is selected.

**Dependencies:** None

**Files likely touched:**
- `supabase/migrations/<timestamp>_create_help_feedback_reports.sql`
- `supabase/tests/help_feedback_test.sql`

**Estimated scope:** Medium

## HF-02: Implement validation and the report store

**Description:** Add pure report payload validation and a focused server-side
Supabase store. Write rule and store tests first, using fake query objects for
the same isolated unit-test boundary as existing stores.

**Acceptance criteria:**
- [x] Validation trims title/description, applies approved lengths and
  categories, and rejects blank, duplicate, unsupported, or invalid values.
- [x] The store supports paginated newest-first reads, owner-scoped reads,
  Super Admin all-report reads, report creation, and status changes without
  accepting client-supplied identity or timestamps.
- [x] Storage failures become a safe domain error; report text and credentials
  are not logged or returned in errors.

**Verification:** Run the focused Python rules/store tests, then:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_help_feedback*.py"
```

**Dependencies:** HF-01 schema contract

**Files likely touched:**
- `help_feedback_rules.py`
- `tests/test_help_feedback_rules.py`
- `help_feedback_store.py`
- `tests/test_help_feedback_store.py`

**Estimated scope:** Medium

## HF-03: Add protected Flask routes and authorization tests

**Description:** Register the page, list, create, and status endpoints and map
their Flask endpoint names to the approved roles in the central authorization
matrix. Use the existing JSON envelope, `Cache-Control: no-store`, and CSRF
validation for mutations.

**Acceptance criteria:**
- [x] Student, Teacher, and Admin can list only their own reports and submit;
  Super Admin can list all reports and change status but cannot submit.
- [x] Anonymous, inactive, wrong-role, missing-CSRF, malformed, duplicate,
  unsupported-field, invalid-ID, and invalid-pagination requests are rejected
  at the Flask boundary.
- [x] Reporter identity, role, timestamps, and status are server-derived;
  failures never reveal database errors or stack traces.

**Verification:** Run `tests/test_help_feedback_api.py` and the focused Flask
authorization tests. Confirm the authenticated route and API responses are
`no-store`.

**Dependencies:** HF-02

**Files likely touched:**
- `help_feedback.py`
- `app.py`
- `auth.py`
- `tests/test_help_feedback_api.py`

**Estimated scope:** Medium

## Checkpoint: Backend

- [x] HF-01 database tests and HF-02/HF-03 focused Python tests pass.
- [x] Cross-account reads and non-Super Admin status changes are denied.
- [x] No hosted or linked Supabase project has been used.

## HF-04: Add role navigation and exact React route

**Description:** Replace the disabled Super Admin Support requests link and add
Help & Feedback to Admin, Teacher, and Student navigation. Register only the
approved `/help-feedback` route and map it to the shared role shell.

**Acceptance criteria:**
- [x] All four role sidebars expose the active Help & Feedback destination;
  unrelated destinations, groups, and permissions remain unchanged.
- [x] `/help-feedback` resolves to the Help & Feedback page for the four
  approved roles, while lookalike/unapproved paths remain unresolved.
- [x] The active route and body class select the correct existing shell; no
  catch-all route is added.

**Verification:** Run
`node --test frontend/src/components/roleNavigation.test.js frontend/src/routes.test.js`,
then run changed-file ESLint and a frontend build.

**Dependencies:** HF-03 page route

**Files likely touched:**
- `frontend/src/components/roleNavigation.js`
- `frontend/src/components/roleNavigation.test.js`
- `frontend/src/routes.js`
- `frontend/src/routes.test.js`
- `frontend/src/App.jsx`

**Estimated scope:** Medium

## HF-05: Implement submitter and Super Admin page flows

**Description:** Build the shared page with a report form and personal status
history for Student, Teacher, and Admin, plus a filtered Super Admin inbox and
status update action. Use existing shadcn/ui primitives and ICARE visual tokens.

**Acceptance criteria:**
- [x] Submitters can choose an approved category, enter validated title and
  plain-text description, submit, and see their report with its current status.
- [x] Super Admin can view all reports newest-first, filter by status, and set
  `new`, `in_review`, or `resolved`; updated status is reflected on reload.
- [x] Loading, empty, error, validation, success, and update states are clear;
  descriptions render as text, controls are keyboard accessible, and the
  reminder not to include a child's private information is visible.

**Verification:** Run the focused page tests and changed-file ESLint. Confirm
the page uses only the same-origin API client and includes CSRF on mutations.

**Dependencies:** HF-04 and HF-03 APIs

**Files likely touched:**
- `frontend/src/pages/HelpFeedback.jsx`
- `frontend/src/pages/HelpFeedback.css`
- `frontend/src/pages/HelpFeedback.test.js`

**Estimated scope:** Medium

## HF-06: Verify end-to-end role, security, and responsive behavior

**Description:** Verify the finished flows against local Flask and local
Supabase using disposable/local accounts. Run the feature and repository checks
without changing or resetting existing user data.

**Acceptance criteria:**
- [x] Student, Teacher, Admin, and Super Admin have the exact approved access;
  anonymous/inactive users and cross-account attempts are denied.
- [x] Keyboard flow and no-horizontal-overflow behavior are checked at 320,
  768, 1024, and 1440 CSS pixels; targets and focus follow `DESIGN.md`.
- [x] Results for Python tests, `supabase test db`, frontend tests, lint, and
  build are recorded, including any unrelated baseline failures.

**Verification:**
- `.\.venv\Scripts\python.exe -m unittest discover -s tests`
- `supabase test db` after confirming the target is local
- `npm --prefix frontend test`
- `npm --prefix frontend run lint`
- `npm --prefix frontend run build`
- Authenticated local browser checks for each role and required viewport width

**Dependencies:** HF-01 through HF-05

**Files likely touched:** No product files expected; update this checklist with
actual verification results.

**Estimated scope:** Medium

## HF-06 verification record

- `supabase test db`: PASS against the local stack at `127.0.0.1:54322`;
  9 files and 298 assertions passed.
- Focused Help & Feedback Python tests: PASS (15 rules/store tests and 27 API
  tests). Authorization route-matrix tests: PASS (18 tests) after updating its
  shared-route expectation for the approved Help & Feedback page and read API.
- Full Python suite: 292 tests completed with 3 unrelated failures:
  `test_teacher_attendance_calendar_renders_valid_navigation_and_heading`
  expects November while the app returns the current month (December 2026);
  `test_login_stylesheet_has_responsive_layout_and_accessible_focus` expects a
  stale `background-blend-mode` value; and
  `test_superadmin_dashboard_styles_reflow_charts_and_activity_feed` requests
  a missing `static/superadmin-banner.png` fixture (404). The two Help &
  Feedback shared-route authorization failures from the initial run were
  addressed by updating that test’s expected role set; all 18 authorization
  tests now pass.
- Frontend tests: PASS (232 tests). Changed-file ESLint: PASS. Frontend build:
  PASS. Repository-wide lint still reports 47 errors in unrelated UI files.
- Authenticated loopback browser preview used an isolated context and an
  in-memory report store; it made no Supabase reads or writes. Student submit
  returned 201, Super Admin status update returned 200, the status filter
  returned 200, and the Student history showed the resolved status after
  reload. Teacher and Admin saw empty personal histories for the Student-owned
  report; Super Admin saw it in the all-report inbox. The Help & Feedback page
  had no console errors or warnings.
- Responsive checks: at 320, 768, 1024, and 1440 CSS pixels, the document did
  not exceed the viewport width. Form controls measured at least 44px high.
  Keyboard focus advanced through the skip link, mobile navigation toggle, and
  category control, each with a visible 3px outline. The 320px screenshot
  confirmed the form reflow and readable privacy reminder.
- The legacy Admin dashboard emitted CSP errors for blocked CDN assets during
  navigation; the Help & Feedback page itself remained error-free. These
  dashboard errors are outside this feature slice.
