# Super Admin UI Refresh

Source spec: [`../docs/SPEC-superadmin-ui-refresh.md`](../docs/SPEC-superadmin-ui-refresh.md)  
Plan: [`plan-superadmin-ui-refresh.md`](plan-superadmin-ui-refresh.md)

## SUI-01: Convert the shared role shell to shadcn/ui Sidebar primitives

**Description:** Replace the current shared React sidebar markup with the
project-owned Sidebar primitives while preserving the existing shared contract
for all four roles.

**Acceptance criteria:**
- [x] Destinations, labels, active route, logo, CSRF logout form, and role
  permissions are unchanged for every role.
- [x] Desktop collapse and mobile drawer keep their current dimensions,
  accessible names, expanded state, Escape handling, focus return, and
  background interaction behavior.
- [x] ICARE sidebar colors, type, spacing, focus, and active-route treatment
  match `DESIGN.md`.

**Verification:** Focused `RoleShell` tests; changed-file ESLint; localhost
browser checks for all role shells at desktop and mobile sizes.
**Result:** 151 frontend tests passed, production build passed, and changed-file
ESLint passed. All four role shells were checked in the authenticated localhost
app at desktop and mobile sizes. Super Admin mobile Escape, focus return, and
backdrop dismissal passed. Admin desktop collapse/expand and mobile Escape
passed; the collapsed Logout icon is centered with the other rail icons.
Teacher and Student desktop states and 390px mobile drawers were checked;
Escape and backdrop dismissal passed for both.

**Dependencies:** None  
**Files likely touched:** `frontend/src/components/RoleShell.jsx`,
`frontend/src/components/RoleShell.test.js`, `frontend/src/App.css`,
`frontend/src/App.css.test.js`, `static/css/superadmin.css`  
**Estimated scope:** Medium

## SUI-02: Refresh the Super Admin dashboard

**Description:** Compose the existing dashboard hierarchy and states from
shadcn/ui primitives where suitable, keeping the existing Recharts visuals and
local filtering behavior.

**Acceptance criteria:**
- [x] No new metrics, content, data reads, or interactions are added.
- [x] Live unavailable messages remain honest; fixture values remain excluded
  from production and the ordinary localhost app.
- [x] Search, notification disclosure, chart labels, and accessible states
  remain functional.

**Verification:** `node --test frontend/src/pages/SuperAdminDashboard.test.js`;
changed-file ESLint; localhost dashboard browser check after authorized
sign-in.

**Result:** The dashboard uses the existing Card, Input, and chart primitives.
Its welcome surface uses the documented information token. Content, chart
labels, search behavior, native Notifications disclosure, unavailable messages,
and the loopback-only fixture boundary remain unchanged. The stylesheet test
now checks the token-backed welcome surface and the shared sidebar selectors
used by the current markup.

- Focused dashboard tests: 12 passed. Changed-file ESLint passed.
- Full frontend tests: 155 passed. Production build passed.
- Responsive loopback-preview checks at 320, 768, 1024, and 1440 CSS pixels
  rendered four metric cards and three charts with no page-level horizontal
  overflow. Metrics reflowed from one column at 320px, to two at 768px and
  1024px, to four at 1440px. Search and Notifications controls measured 44px
  high.
- Browser click-through: search filtered the local sample, showed no-match
  feedback, and restored results when cleared by keyboard. Notifications opened
  and closed. No additional dashboard interaction was introduced.
- Full frontend lint reported 13 errors in shared `frontend/src/components/ui`
  files not edited for this dashboard change.
- Python suite: 222 of 223 tests passed. The remaining failure is the unrelated
  Login stylesheet test, which expects eight background blend layers while the
  current Login stylesheet defines nine. The focused Super Admin stylesheet
  test passed.
- Chrome DevTools screenshot capture timed out on both the dashboard and Login
  tabs, preventing a final four-width screenshot set. Earlier 320px and 1440px
  screenshots are attached in the session history; no 768px or 1024px screenshot
  artifact was captured. Preview requests included no XHR or Fetch calls.
  Screenshot attempts emitted a blocked blob-worker CSP message, and Vite
  logged a disconnect after its preview process timed out.

**Dependencies:** SUI-01  
**Files likely touched:** `frontend/src/pages/SuperAdminDashboard.jsx`,
`frontend/src/pages/SuperAdminDashboard.test.js`, `frontend/src/App.css`,
`frontend/src/App.css.test.js`  
**Estimated scope:** Medium

## SUI-03: Refresh Admin Accounts

**Description:** Rebuild the Admin Accounts search, results, and pagination
presentation with existing shadcn/ui inputs, buttons, and table primitives.

**Acceptance criteria:**
- [ ] The existing field-limited API contract, loading, empty, no-match, and
  error states are unchanged.
- [ ] Search, clear, pagination, read-only rows, registration links, table
  caption, and keyboard scrolling remain functional.
- [ ] No edit, private-detail, reset, or status-change control is introduced.

**Verification:** Focused Admin Accounts page and feature tests;
changed-file ESLint; localhost browser check with the authenticated Admin
Accounts read.

**Dependencies:** SUI-01  
**Files likely touched:** `frontend/src/pages/AdminAccounts.jsx`,
`frontend/src/pages/AdminAccounts.test.js`, `frontend/src/App.css`,
`frontend/src/App.css.test.js`  
**Estimated scope:** Medium

## SUI-04: Refresh the Register Admin preview workflow

**Description:** Restyle the existing five-step form, fields, review, and
progress summary using suitable shadcn/ui primitives without changing
validation or submission behavior.

**Acceptance criteria:**
- [ ] Step order, visible labels, validation, review, barangay lookup, and local
  photo selection remain unchanged.
- [ ] Enter and button submission remain client-only and never send passwords
  or selected files, create an account, or claim successful registration.
- [ ] Keyboard focus, error association, touch targets, and narrow-screen
  reflow meet `DESIGN.md`.

**Verification:** Add a focused page test for the existing five-step
interaction; run `frontend/src/features/adminRegistration.test.js`;
changed-file ESLint; browser check on localhost after authorized sign-in.

**Dependencies:** SUI-01  
**Files likely touched:** `frontend/src/pages/AdminRegistration.jsx`,
`frontend/src/components/RegistrationStepContent.jsx`,
`frontend/src/pages/AdminRegistration.test.js`, `frontend/src/App.css`  
**Estimated scope:** Medium

## SUI-05: Refresh Teachers list, archived list, and detail

**Description:** Restyle all three existing Teachers views with the table,
input, button, and detail primitives already available in the project.

**Acceptance criteria:**
- [ ] Active and archived fields, fixture labels, unavailable states, local
  search, and search URL behavior are unchanged.
- [ ] Detail and return navigation remain exact; no archive, restore, delete,
  or new data control is added.
- [ ] Tables retain accessible captions, bounded keyboard scrolling, and
  responsive layouts.

**Verification:** Add or update focused page tests; run
`frontend/src/features/superadminTeachers.test.js`; changed-file ESLint;
localhost browser checks after authorized sign-in.

**Dependencies:** SUI-01  
**Files likely touched:** `frontend/src/pages/SuperAdminTeachers.jsx`,
`frontend/src/pages/SuperAdminTeachers.test.js`, `frontend/src/App.css`,
`frontend/src/App.css.test.js`  
**Estimated scope:** Medium

## SUI-06: Refresh Students list, archived list, and detail

**Description:** Restyle the existing Students filters, record tables, and
details using project-owned shadcn/ui primitives.

**Acceptance criteria:**
- [ ] Existing fields, preview-only fixtures, unavailable states, search,
  enrollment-year filter, URL state, and clear behavior are unchanged.
- [ ] Detail, archived-list, and return navigation remain unchanged; no writes
  or extra reads are added.
- [ ] Table scrolling, accessible names, field labels, and responsive layout
  remain usable.

**Verification:** Add focused page tests for active, archived, detail,
unavailable, and empty states; run
`frontend/src/features/superadminStudents.test.js`; changed-file ESLint;
localhost browser check after authorized sign-in.

**Dependencies:** SUI-01  
**Files likely touched:** `frontend/src/pages/SuperAdminStudents.jsx`,
`frontend/src/components/SuperAdminStudentRecords.jsx`,
`frontend/src/components/SuperAdminStudentFilters.jsx`,
`frontend/src/pages/SuperAdminStudents.test.js`, `frontend/src/App.css`  
**Estimated scope:** Medium

## SUI-07: Refresh Archived Admins and Admin detail

**Description:** Restyle the existing archived Admin table and read-only detail
view while retaining the current preview and unavailable states.

**Acceptance criteria:**
- [ ] Existing fields, detail links, return destination, empty state, and
  unavailable state are unchanged.
- [ ] No archive, restore, delete, edit, or extra data control is added.
- [ ] Table and profile layouts remain accessible and responsive.

**Verification:** `node --test
frontend/src/pages/SuperAdminAdminRecords.test.js`; changed-file ESLint;
localhost unavailable-state check and authorized route check where available.

**Dependencies:** SUI-01  
**Files likely touched:** `frontend/src/pages/SuperAdminAdminRecords.jsx`,
`frontend/src/pages/SuperAdminAdminRecords.test.js`, `frontend/src/App.css`,
`frontend/src/App.css.test.js`  
**Estimated scope:** Medium

## SUI-08: Refresh Gamified activities

**Description:** Restyle the existing read-only activities table and its empty
and unavailable states.

**Acceptance criteria:**
- [ ] Existing columns, preview-only content, and empty/unavailable messages
  are unchanged.
- [ ] No activity read, update control, or write request is added.
- [ ] The named scroll region, keyboard scrolling, and responsive layout remain
  usable.

**Verification:** `node --test
frontend/src/pages/SuperAdminGamified.test.js`; changed-file ESLint; localhost
unavailable-state check and authorized route check where available.

**Dependencies:** SUI-01  
**Files likely touched:** `frontend/src/pages/SuperAdminGamified.jsx`,
`frontend/src/pages/SuperAdminGamified.test.js`, `frontend/src/App.css`,
`frontend/src/App.css.test.js`  
**Estimated scope:** Small

## SUI-09: Run integrated verification on localhost

**Description:** Verify the full Super Admin route set, shared shell behavior,
production build, and ordinary localhost rendering. Do not launch or use the
fixture-preview server.

**Acceptance criteria:**
- [ ] All 12 exact Super Admin route views retain their page, title, and
  navigation behavior.
- [ ] No new data or write requests, route changes, fixture values, or
  authorization changes are present.
- [ ] Responsive browser checks at 320, 768, 1024, and 1440 CSS pixels,
  keyboard interactions, console, and network output are recorded from the
  normal localhost app.

**Verification:**

```powershell
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Run `npm run dev` only if the normal localhost services are no longer active.
For protected page visual checks, use the ordinary localhost app after a local
Super Admin sign-in. Do not substitute fixture-preview data.

**Dependencies:** SUI-01 through SUI-08  
**Files likely touched:** No application files; update this task record with
verification results.  
**Estimated scope:** Small
