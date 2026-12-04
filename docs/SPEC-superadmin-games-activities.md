# Spec Delta: Super Admin Games & Activities Catalog

Status: approved

Extends:

- [`SPEC-react-host.md`](SPEC-react-host.md)
- [`SPEC-superadmin-ui-refresh.md`](SPEC-superadmin-ui-refresh.md)
- [`CAPABILITY-MAP-frontend-react.md`](CAPABILITY-MAP-frontend-react.md)

## Objective

Replace the Super Admin sidebar's “Coming soon” Games & Activities entry with a
working, read-only catalog of the ten existing student game categories. The
page helps Super Admins see which learning categories are already represented
in the product without implying that they can configure or manage them.

## Proposed Route and Content

- Add the exact protected `GET /super_admin/games-activities` page route.
- Register the route in the existing authorization matrix for Super Admins
  only. Keep Flask's current authentication and authorization flow authoritative.
- Render the existing React host with the title
  `Games & Activities | Super Admin | iCare`.
- Show the ten categories and their existing artwork, sourced from the same
  category list used by the Student Dashboard:
  Colors, Shapes, Letters, Animals, Fruits & Vegetables, Days & Months,
  Seasons & Weather, Opposites, Numbers, and Body Parts.
- Make the Super Admin sidebar item a real link to this route and show its
  active state on this page.
- Keep the category entries informational, not links or controls.

## Visual Direction

Use the ICARE Light Soft SaaS tokens, type, spacing, and shared sidebar
contract in the project-root `DESIGN.md`. A compact responsive image-and-label
catalog is appropriate because the existing category artwork makes the choices
easier to scan. The Nintendo reference may inform image-led categorization only;
do not reuse its colors, chrome, typography, or branding.

## Tech Stack and Structure

- Keep the existing Flask authorization boundary and React/Vite host.
- Add a focused React page under `frontend/src/pages/`.
- Keep styles in the React-scoped `frontend/src/App.css`; use existing
  project-owned components where useful.
- Add focused route, navigation, page, and Flask authorization tests alongside
  their existing suites.
- Reuse existing static artwork; do not create or modify image assets.

## Testing Strategy

Run from the repository root:

```powershell
node --test frontend/src/routes.test.js frontend/src/components/roleNavigation.test.js
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Verify that the exact route serves the React page for an authenticated
Super Admin, redirects anonymous users, rejects other roles, and leaves
lookalike paths unchanged. In the browser, verify sidebar navigation, content,
keyboard focus, console/network output, and no horizontal overflow at 320, 768,
1024, and 1440 CSS pixels.

## Boundaries

### Always

- Keep `/super_admin/gamified` as the existing Activity Records page.
- Keep all existing student game routes, mechanics, and local progress
  unchanged.
- Limit the new Flask handler to the exact `GET` page route and the existing
  Super Admin authorization policy.
- Use only the ten existing category names and artwork.
- Add no new data requests, APIs, database access, score persistence, or writes.

### Ask first

- Adding create/edit/delete, assignment, launch, or other management workflows.
- Adding data reads, APIs, database/schema changes, or score persistence.
- Showing the catalog to any role other than Super Admin.
- Changing the category list, game routes, or student-facing experience.

### Never

- Add controls that look functional but have no behavior.
- Show fabricated category metrics, progress, activity records, or status.
- Weaken the existing Flask authentication or authorization boundary.

## Success Criteria

- `/super_admin/games-activities` resolves only as an exact protected GET route.
- Only authenticated Super Admin users can render the page.
- The sidebar item navigates to the page and is visibly active there.
- All ten existing categories appear with their existing artwork at supported
  breakpoints without horizontal overflow.
- No category card presents a dead link or button, and no API or write request
  is introduced.
- Focused tests, the frontend build, and the required browser checks pass.

## Out of Scope

- The separate migration of the 170 student-facing learning-game pages.
- Activity authoring, editing, assigning, scoring, analytics, or progress
  tracking.
- Changes to the existing Super Admin Activity Records page.

## Open Questions

None. The user approved the exact route, read-only content, and scope above.
