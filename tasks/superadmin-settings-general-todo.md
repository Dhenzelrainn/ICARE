# Super Admin General Settings - Task List

Plan: [`superadmin-settings-general-plan.md`](superadmin-settings-general-plan.md)  
Spec: [`../docs/SPEC-settings-general.md`](../docs/SPEC-settings-general.md)

Status: Implementation complete on 2026-12-03. Local regression and isolated
authenticated browser verification passed; the pre-existing Flask process on
port 5000 must be restarted to load the new endpoint.

## SGEN-01: Preserve `APP_ENV` default provenance

**Description:** Record whether `RuntimeSettings` uses its existing
`development` fallback so General can label that effective value as a system
default. Do not change the accepted environment values or runtime behavior.

**Acceptance criteria:**
- [x] Missing `APP_ENV` still resolves to `development` and is marked as the
  existing system default.
- [x] An explicit supported `APP_ENV` value is marked as runtime configuration.
- [x] Invalid values and all existing configuration behavior remain unchanged.

**Verification:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_app_config.py"
```

**Dependencies:** None  
**Files likely touched:** `core/app_config.py`, `tests/test_app_config.py`  
**Estimated scope:** Small

## SGEN-02: Add the read-only General metadata API

**Description:** Add the exact Super Admin-only API and a feature-owned
allowlist for the seven approved fields. Return only sourced values or the
specified not-configured state.

**Acceptance criteria:**
- [x] `GET /api/superadmin/settings/general` returns the existing JSON envelope,
  `Cache-Control: no-store`, and only approved fields with their source/status.
- [x] The central role matrix allows only an active Super Admin. Anonymous
  callers receive `401`, other roles receive `403`, and denied requests do not
  read metadata.
- [x] Unsupported query parameters are rejected; runtime secrets, credentials,
  daycare timezone, and other environment values are never returned.
- [x] The system timezone is host-derived or reported as **Not configured**;
  the version and app-wide date/time formats are not fabricated.
- [x] The endpoint has no database or Supabase dependency and performs no write.

**Verification:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_superadmin_general_settings_api.py"
```

**Dependencies:** SGEN-01  
**Files likely touched:** `roles/superadmin/settings/general.py`, `app.py`,
`core/auth.py`, `tests/test_superadmin_general_settings_api.py`  
**Estimated scope:** Medium

## Checkpoint: Backend contract

- [x] Focused configuration and metadata API tests pass.
- [x] Default-source labels are accurate and denied requests do not access
  metadata.
- [x] No database or hosted Supabase operation was required.

## SGEN-03: Add the General Settings UI

**Description:** Add the General section to the existing Settings page while
preserving Data Management and its current retention workflow.

**Acceptance criteria:**
- [x] The seven fields render from the API; missing values read **Not
  configured**, and system defaults/runtime configuration have readable source
  labels.
- [x] General is the default section. General and Data Management navigate to
  real same-page anchors; the other four categories remain non-interactive
  **Coming soon** labels.
- [x] Loading, unavailable, and retry states work independently from retention.
- [x] No regional preference inputs, save controls, or mutation requests are
  introduced.
- [x] Reuse existing shadcn/ui `Card`, `Badge`, `Alert`, and `Button` primitives
  where appropriate; use semantic HTML for the read-only values and anchors.
- [x] The existing retention policy UI and behavior are preserved.

**Verification:**

```powershell
npm --prefix frontend test -- src/pages/SuperAdminSettings.test.js
Push-Location frontend
npx eslint src/pages/SuperAdminSettings.jsx src/pages/SuperAdminSettings.test.js
Pop-Location
npm --prefix frontend run build
```

In the local browser, verify both section destinations and their states,
keyboard access and focus, no browser-to-Supabase requests, no console errors,
and no horizontal overflow at 320, 768, 1024, and 1440 CSS pixels.

**Dependencies:** SGEN-02  
**Files likely touched:** `frontend/src/pages/SuperAdminSettings.jsx`,
`frontend/src/pages/SuperAdminSettings.css`,
`frontend/src/pages/SuperAdminSettings.test.js`  
**Estimated scope:** Medium

## Checkpoint: UI behavior

- [x] General, Data Management, and coming-soon category behavior matches the
  approved spec.
- [x] Changed-page frontend tests, targeted ESLint, and production build pass.
- [x] Browser checks pass at the required widths and with keyboard operation.

## SGEN-04: Verify the complete local feature

**Description:** Run the applicable full local regression checks and record
actual outcomes, including any unrelated baseline failures.

**Acceptance criteria:**
- [x] Full Python and frontend test suites pass.
- [x] Targeted ESLint and production build pass. Full frontend lint is run and
  its current baseline is reported without unrelated edits.
- [x] The authenticated Super Admin can read the exact API and use both
  Settings sections; anonymous and non-Super Admin API access is denied.
- [x] No browser-to-Supabase access, database changes, hosted operations, or
  unrelated route/worktree changes occur.
- [x] Actual test, lint, build, network, console, keyboard, and responsive
  results are recorded in this task list.

**Verification:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

**Dependencies:** SGEN-01 through SGEN-03  
**Files likely touched:** `tasks/superadmin-settings-general-todo.md`  
**Estimated scope:** Small

## Verification record (2026-12-03)

- `.venv\Scripts\python.exe -m unittest discover -s tests`: **406 passed**.
  Existing warning/deprecation and resource-warning output did not fail tests.
- `npm --prefix frontend test`: **293 passed**.
- Targeted ESLint for `SuperAdminSettings.jsx` and its test: **passed**.
- `npm --prefix frontend run build`: **passed**. Vite reports the existing
  Flask-served `/static/css/...` paths as runtime-resolved.
- `npm --prefix frontend run lint`: **fails on 47 existing unrelated
  violations** in shared UI components; no unrelated files or lint rules were
  changed.
- Authenticated local browser check used an in-memory Super Admin identity and
  retention fixture. The General API returned `200`, the exact seven-field
  allowlist, and `Cache-Control: no-store`; API tests verify anonymous `401`,
  non-Super-Admin `403`, and no metadata read for denied requests.
- The page opened with General active by default. Both `#general` and
  `#data-management` navigation worked; keyboard focus reached both links with
  a visible 3px outline. The six categories remained in order, and the other
  four remained non-interactive.
- No horizontal overflow was observed at 320px (mobile emulation), 768px,
  1024px, or 1440px. The console had no errors or warnings; only Vite
  connection debug output and React DevTools informational output appeared.
  Captured network requests stayed on localhost (Flask/Vite); no browser request
  went to Supabase or another external host.
- The browser exercised only local read requests. No database/schema change,
  hosted operation, staging, or commit was made.
- Follow-up from the reported screenshot: an unauthenticated GET to the
  pre-existing `http://127.0.0.1:5000/api/superadmin/settings/general` returned
  `404` without `Cache-Control`, while the current source registers that route
  and the API tests pass. The process serving port 5000 is stale or running a
  different app instance. It was not stopped; restart the correct Flask
  process, then reload Settings to verify the user's existing authenticated
  session.

## Checkpoint: General Settings complete

- [x] All approved spec criteria pass; the unrelated full-frontend-lint
  baseline is explicitly documented.
- [x] Data Management and unrelated roles/routes retain their existing
  behavior.
- [x] No database schema, hosted state, staging, or commit changes are made.
