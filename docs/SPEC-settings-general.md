# Spec: Super Admin General Settings - V1

- **Status:** Approved for local implementation on 2026-12-03.
- **Module id:** `settings-general`
- **Capability map:** [`CAPABILITY-MAP-superadmin-settings.md`](CAPABILITY-MAP-superadmin-settings.md)
- **Depends on:** [`SPEC-settings-platform.md`](SPEC-settings-platform.md), existing Flask authorization, `RuntimeSettings`, and the React host.

## Objective

Add a useful General section to the existing Super Admin Settings page. Show
basic application identity and runtime information, plus the current language,
date format, and time format where reliable application-wide values exist.

All fields are read-only. Do not add persistence or editable preferences unless
the application already supports applying them consistently across its screens.
Keep the design limited to application-level information so it can later be
extended without introducing multi-tenancy now.

## Source inventory and display contract

| Field | Source and display |
| --- | --- |
| Application name | Show `iCare`, the existing product identity in `docs/PRODUCT.md` and current page titles. This is not an editable setting. |
| Application version | Show **Not configured**. `frontend/package.json` reports `0.0.0`, which is package metadata, not a reliable application release version. Do not present it as the app version or introduce versioning solely for this page. |
| Current environment | Show the effective `APP_ENV` value from `RuntimeSettings`. If its existing `development` fallback is in effect, identify it as **System default**. Otherwise identify it as runtime configuration. Do not expose any other environment values. |
| System timezone | Show the active timezone reported by the application host's operating system and identify it as **System default**. If the runtime cannot provide an unambiguous timezone name, show **Not configured** rather than guessing. Do not use a browser timezone or the daycare's separate `timezone_name`. |
| Language | Show **English** with **System default**, sourced from the existing `lang="en"` document language in the Flask React host and frontend document. There is no localization preference mechanism, so this stays read-only. |
| Date format | Show **Not configured**. Existing screens use a mix of browser-default, fixed-locale, and UTC formatting; there is no single application-wide format. |
| Time format | Show **Not configured** for the same reason. |

The UI must distinguish a real effective value from **Not configured** and show
the source label where a system default or runtime configuration is reported.
Do not fabricate values or infer a common date/time format from individual
screens.

## Approved behavior

- General is a working Settings section and the default section at
  `/super_admin/settings`. Data Management remains available as its existing
  working section at `#data-management`; its audit-retention behavior is
  unchanged.
- Keep the existing six-category order. General, Data Management, and
  Notifications are real same-page destinations. Security & Access, System
  Operations, and Integrations remain non-interactive **Coming soon** labels.
  Notifications behavior is specified in
  [`SPEC-settings-notifications.md`](SPEC-settings-notifications.md) and does
  not change the General section.
- General contains only the seven fields in the display contract. It has no
  forms, selects, save actions, branding controls, or daycare details.
- Keep the information grouped and scannable, using the existing Super Admin
  shell, project-owned shadcn/ui primitives, and ICARE tokens.
- Reading this as: an operational settings screen for Super Admins, in ICARE's
  light SaaS visual language, at ENERGY 2 / RHYTHM 2 / MOTION 1. Group metadata
  separately from regional display information so each source is easy to scan.
  The Airtable workflow-software reference informed content hierarchy only; do
  not copy its branding or components.

## Authorization and read boundary

- Add one exact read-only endpoint: `GET /api/superadmin/settings/general`.
- Register it in the central Flask read-role matrix for active Super Admins.
  Anonymous requests return `401`; authenticated non-Super Admin requests
  return `403`. Denied requests must not read runtime metadata.
- Use the existing `{ "data": ... }` success and `{ "error": "..." }` failure
  conventions with `snake_case` fields. The response uses `Cache-Control:
  no-store`, rejects unsupported query parameters, and returns only the seven
  approved fields and their source/status.
- Flask supplies runtime values. The browser uses the existing `requestJson`
  client and never accesses Supabase.
- This module performs no database reads or writes, adds no setting to
  `app_settings`, creates no audit event, and introduces no migration or
  dependency. The existing Settings page route and authorization remain intact.

An illustrative response shape is:

```json
{
  "data": {
    "application_name": { "value": "iCare", "source": "product_identity" },
    "application_version": { "value": null, "source": "not_configured" },
    "environment": { "value": "development", "source": "system_default" },
    "system_timezone": { "value": "host-reported-name", "source": "system_default" },
    "language": { "value": "en", "display_name": "English", "source": "document_default" },
    "date_format": { "value": null, "source": "not_configured" },
    "time_format": { "value": null, "source": "not_configured" }
  }
}
```

The example values are illustrative, not production configuration. The actual
API must return the current runtime values or the specified not-configured
state.

## UI states and accessibility

- Show a named loading state while General metadata is requested.
- If the metadata request fails, show an informative error with a working retry
  or reload action. Keep Data Management independent so its current state and
  behavior are not hidden by a General request failure.
- Render missing values as the text **Not configured**, not as blank fields,
  placeholders, or disabled-looking controls.
- Use semantic section headings and a definition list or equivalent labeled
  value structure. Keep the source label readable and do not rely on color alone.
- Preserve logical keyboard order, visible focus, screen-reader names, and
  reflow without horizontal overflow at 320, 768, 1024, and 1440 CSS pixels.

## Tech stack and project structure

- Flask remains authoritative for authentication and runtime metadata.
- React 19 and Vite render General within the existing Super Admin shell.
- Use existing project-owned components and the `requestJson` API client.
- Expected implementation locations:
  - `roles/superadmin/settings/general.py`: metadata read model and exact API
    registration.
  - `app.py` and `core/auth.py`: route registration and Super Admin read-role
    entry, following existing feature patterns.
  - `core/app_config.py`: only if minimal provenance is needed to distinguish
    `APP_ENV` from its existing fallback; do not change runtime defaults.
  - `tests/test_superadmin_general_settings_api.py` and, if needed,
    `tests/test_app_config.py`: source and authorization coverage.
  - `frontend/src/pages/SuperAdminSettings.jsx`,
    `frontend/src/pages/SuperAdminSettings.css`, and
    `frontend/src/pages/SuperAdminSettings.test.js`: the General section and
    its states.

## Code style

Follow the existing Flask JSON response and React API-client patterns. Keep the
field allowlist explicit; do not add a generic settings or environment-dump
endpoint.

```python
@app.get("/api/superadmin/settings/general")
def superadmin_general_settings_api():
    return _response(data=read_general_settings())
```

## Commands and verification

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm --prefix frontend test -- src/pages/SuperAdminSettings.test.js
Push-Location frontend
npx eslint src/pages/SuperAdminSettings.jsx src/pages/SuperAdminSettings.test.js
Pop-Location
npm --prefix frontend run build
```

No database test or migration is required because this module has no database
behavior. Verify in a local authenticated browser that the Super Admin can
read the exact endpoint, anonymous and other-role requests are denied, there
are no browser-to-Supabase requests, every navigation destination works, and
the page is keyboard-usable and responsive at the widths above.

## Testing strategy

- Flask tests verify current metadata, explicit versus default `APP_ENV`
  provenance, unavailable timezone handling, the exact response allowlist,
  `no-store`, query rejection, and that secrets are never returned.
- Authorization tests verify Super Admin access, anonymous `401`, non-Super
  Admin `403`, and no metadata access for denied requests.
- Frontend tests cover loading, ready, retry/error, source labels, all seven
  values, **Not configured** rendering, General/Data Management navigation,
  and preservation of the audit-retention module. They also assert that
  regional preferences have no interactive controls or write requests.
- Browser verification checks both General and Data Management, keyboard and
  focus behavior, console/network output, and zero horizontal overflow at the
  specified widths.

## Boundaries

### Always

- Use existing product, runtime, document-language, and operating-system
  sources. Identify defaults honestly.
- Keep all seven fields read-only in this version.
- Preserve the existing Settings route, authorization, shell, and
  Data Management behavior.
- Return only an explicit allowlist of non-secret values through Flask.
- Keep the read model application-level and free of tenant identifiers.

### Ask first

- Any database persistence, migration, or hosted Supabase access.
- Any editable language/date/time preference or change to app-wide formatting.
- Introducing an application versioning scheme or new configuration source.
- Adding organization/daycare information, branding controls, dependencies, or
  multi-tenant behavior.

### Never

- Present `0.0.0`, a guessed timezone, or a screen-specific date/time format as
  the application-wide value.
- Expose secrets, credentials, or an unrestricted environment dump.
- Use the daycare timezone as the system timezone.
- Add fake settings controls, browser-direct Supabase access, or persistence
  solely to fill the General section.

## Success criteria

- General is the default working Settings section and Data Management remains
  accessible with its behavior unchanged.
- All seven approved fields display sourced values or the explicit
  **Not configured** state, with system-default labels where specified.
- No regional preference control is shown because no consistent app-wide
  configuration mechanism exists.
- The endpoint is Super Admin-only, read-only, no-store, and returns no secret
  or unapproved runtime values.
- No database, hosted state, unrelated route, or other role workflow changes.
- Frontend tests, targeted lint, build, route authorization tests, and the
  local browser checks pass; unrelated existing baseline failures are reported,
  not modified.

## Out of scope

- Regional preference editing, localization infrastructure, or global date and
  time formatting changes.
- Creating or adopting an application release-version policy.
- Daycare profiles, contact information, or branding customization.
- Database-backed General settings, SaaS tenant management, and multi-tenancy.
- Changes to unrelated pages, routes, or role workflows.

## Open questions

- None. This proposal uses the application host's operating-system timezone as
  the requested system timezone and keeps the daycare timezone separate.
