# Spec: Admin Unavailable Pages in React

Status: Approved in conversation on 2026-11-28

Extends: [`SPEC-admin-portal.md`](SPEC-admin-portal.md)

## Objective

Move the existing Student Accounts, Enrollment, and Reports unavailable views
to React. Flask remains authoritative for exact-route matching and Admin-only
authorization. These pages continue to return HTTP `503` and make no data
requests.

## Design direction

Reading this as: an unavailable-state view in iCare's daycare staff portal, in
the established light soft SaaS style, at ENERGY 2 / RHYTHM 1 / MOTION 1.

- Follow the project-root `DESIGN.md` and reuse the existing Admin role shell,
  design tokens, heading hierarchy, error notice, and primary link styles.
- Keep the unavailable reason as the focal point. Do not add cards, metrics,
  illustrations, or controls that imply supported records or actions.
- The Airtable reference may inform only restrained hierarchy and whitespace.
  Do not copy its brand, colors, typography, or layout.

## Exact document routes

Only these existing GET routes return the React host, each with HTTP `503`:

| Route | Active navigation | Existing unavailable message |
| --- | --- | --- |
| `/admin_students_accounts` | Student Accounts | Student account lists are not available in the approved read scope. |
| `/admin_enrollment` | Enrollment | Enrollment records are not part of the approved data model. |
| `/admin/view_enrollment/<int:id>` | Enrollment | Enrollment details are not part of the approved data model. |
| `/admin/reports` | Reports | Report records and attachment access are not part of the approved read scope. |

Each React page keeps the existing unavailable heading and a working
“Return to students” link to `/admin_students`.

## Boundaries

- Preserve the existing Admin-only authorization matrix and exact Flask routes.
- Keep HTTP status `503`, page title, body classes, and route-specific message.
- Route all four development document requests through Flask; do not let Vite's
  history fallback bypass authorization.
- Add no API, data read, fixture payload, schema, or data-access logic.
- Add no forms or mutation controls. Existing account, enrollment, and report
  write handlers and their responses remain untouched.
- Keep malformed paths and trailing-slash variants outside the React route map.

## Verification

- Frontend tests cover exact route metadata, malformed paths, route-specific
  messages, the return link, and absence of forms or data requests.
- Flask tests cover anonymous redirects, wrong-role denial, Admin-only access,
  exact host titles/body classes, preserved `503` statuses, and malformed paths.
- Vite configuration tests confirm every route proxies to the configured Flask
  origin.
- Browser checks cover the four views through the protected loopback app, active
  navigation, the return link, no Fetch/XHR requests, console output, keyboard
  access, and 320, 768, 1024, and 1440 CSS-pixel widths.
