# Implementation Plan: Super Admin UI Refresh

Source spec: [`../docs/SPEC-superadmin-ui-refresh.md`](../docs/SPEC-superadmin-ui-refresh.md)

## Overview

Refresh the 12 existing Super Admin React page views with project-owned
shadcn/ui components while preserving the ICARE design contract, all routes,
current page behavior, and Flask data boundaries. The shared React role sidebar
is included as a foundation because it is one component used by all four roles;
its visual contract and behavior must remain unchanged for every role.

The normal `npm run dev` stack is already running at
`http://127.0.0.1:5173` with Flask at `http://127.0.0.1:5000`. Use that
localhost application for browser verification. Do not use the fixture-preview
server or launch a demo mode. The registration page's existing client-only
preview behavior and preview-only content states remain unchanged.

## Architecture Decisions

- Keep Flask routes, authorization, APIs, data, fixtures, and write handlers
  unchanged. This plan changes React presentation only.
- Use existing primitives from `frontend/src/components/ui`. Keep custom
  workflow composition where a primitive cannot preserve existing behavior.
- Convert the shared `RoleShell` to shadcn/ui Sidebar primitives only if the
  current role-shell contract can be preserved. If the primitives cannot
  preserve it without changing behavior, retain custom composition and document
  that limitation rather than weakening the contract.
- Keep React-only styling in `frontend/src/App.css`, scoped to the React role
  shell. Do not edit the shared Jinja stylesheet or Jinja templates.
- Implement and verify page families in small slices, writing or updating the
  focused test before changing each slice.
- Keep the shared shell first, followed by Super Admin pages in navigation and
  workflow order. Admin, Teacher, Student, and learning-game presentation work
  is not part of this plan.

## Task List

### Phase 1: Shared React shell

- [ ] SUI-01: Convert the shared role shell to shadcn/ui Sidebar primitives

### Checkpoint: Shared shell

- [ ] Existing navigation destinations, active states, CSRF-protected logout,
  desktop collapse, mobile drawer, keyboard operation, and focus behavior pass
  for all four roles.
- [ ] Sidebar width, colors, spacing, and typography still match `DESIGN.md`.

### Phase 2: Super Admin overview and forms

- [ ] SUI-02: Refresh the Super Admin dashboard
- [ ] SUI-03: Refresh Admin Accounts
- [ ] SUI-04: Refresh the Register Admin preview workflow

### Checkpoint: Overview and forms

- [ ] Dashboard stays unavailable without approved data and shows no fixture
  values on the ordinary localhost app.
- [ ] Admin Accounts keeps its existing API, search, pagination, state, and
  read-only behavior.
- [ ] Registration preserves all five steps, validation, local lookup, local
  photo selection, and no-write behavior.

### Phase 3: Super Admin records and activities

- [ ] SUI-05: Refresh Teachers list, archived list, and detail
- [ ] SUI-06: Refresh Students list, archived list, and detail
- [ ] SUI-07: Refresh Archived Admins and Admin detail
- [ ] SUI-08: Refresh Gamified activities

### Checkpoint: Record views

- [ ] Fixture-only pages remain unavailable outside the ordinary local
  application state and issue no new data or write requests.
- [ ] Empty, unavailable, filtered, and detail states retain their existing
  meaning and navigation.

### Phase 4: Integrated verification

- [ ] SUI-09: Run the frontend, route, build, and localhost browser checks

### Checkpoint: Complete

- [ ] All 12 Super Admin route views satisfy the approved spec.
- [ ] Existing role-shell behavior passes for Super Admin, Admin, Teacher, and
  Student.
- [ ] Browser click-through, responsive checks, console review, and network
  review are recorded from `http://127.0.0.1:5173`, without using the
  fixture-preview server.
- [ ] Tests and build pass; any known unrelated full-lint baseline failures are
  reported without suppressions.

## Risks and Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| The shadcn Sidebar defaults do not match the documented 250px desktop and bounded mobile dimensions. | High | Override only through the existing provider variables and React-scoped styles. Keep the custom shell if the primitive cannot preserve the contract. |
| `RoleShell` is shared, so a shell change can regress Admin, Teacher, and Student navigation before their page refresh phases. | High | Add shared-shell assertions for all roles and verify all four navigation configurations and mobile/desktop behavior. |
| Normal localhost access requires an authorized Super Admin session to render protected views. | Medium | Keep browser checks on the normal app. If the browser has no authorized session, verify the expected auth boundary and request a local sign-in for visual route checks. Do not use fixture-preview data as a substitute. |
| Existing page CSS also serves legacy Jinja templates. | Medium | Keep new styling in React-scoped `frontend/src/App.css` and leave Jinja templates and shared legacy stylesheets untouched. |
| Full frontend lint has previously reported errors in untouched files. | Medium | Run lint on changed files, run the full command, and report the existing baseline separately. Do not weaken checks. |

## Open Questions

- None for scope or plan location. This plan uses separate files so the existing
  `tasks/plan.md` and `tasks/todo.md` remain untouched.
