# Implementation Plan: Super Admin General Settings

Status: spec and plan approved on 2026-12-03; implementation and verification
complete.  
Source spec: [`../docs/SPEC-settings-general.md`](../docs/SPEC-settings-general.md)  
Capability map: [`../docs/CAPABILITY-MAP-superadmin-settings.md`](../docs/CAPABILITY-MAP-superadmin-settings.md)  
Task list: [`superadmin-settings-general-todo.md`](superadmin-settings-general-todo.md)

## Overview

Implement the approved read-only General section inside the existing Super Admin
Settings page. Flask will return a narrowly allowlisted view of application
identity and runtime metadata. React will present those values alongside honest
**Not configured** states for version and app-wide date/time formats. Data
Management keeps its existing audit-retention behavior. This module needs no
database access, migration, provider, dependency, or hosted service.

Do not modify the unrelated, still-incomplete `tasks/plan.md` or
`tasks/todo.md`. This module has its own plan and checklist, consistent with the
existing Super Admin Settings task files.

## Architecture decisions

- Add only `GET /api/superadmin/settings/general`; register it in the existing
  Flask Super Admin read-role matrix. Denied callers must not receive or read
  the metadata.
- Return only the approved fields and source/status markers. Use
  `Cache-Control: no-store`, the current JSON envelope, and generic errors.
  Never return an environment dump, credentials, or unrelated runtime values.
- Preserve the current `APP_ENV` fallback and add only enough provenance to
  distinguish the existing `development` fallback from an explicit runtime
  value.
- Use the application host's operating-system timezone, not a browser or
  daycare timezone. Return **Not configured** if the host cannot provide a
  reliable name rather than deriving a guessed location.
- Use the existing product identity `iCare`; do not treat the frontend package
  version `0.0.0` as an application release. Keep version, date format, and
  time format **Not configured** unless a reliable application-wide source is
  found during implementation.
- Use the existing `lang="en"` document language as the current English default.
  Do not add localization configuration.
- Make General the default same-page Settings section. Keep Data Management
  reachable through its existing `#data-management` destination; the other
  four unbuilt categories remain non-interactive **Coming soon** labels.
- Use existing project-owned shadcn/ui components where they serve a real
  purpose: `Card` for grouped information, `Badge` for textual source labels,
  `Alert` for an unavailable state, and `Button` for retry. Use native
  definition-list elements for read-only values and native anchors for actual
  section destinations. Do not create read-only inputs or add a new component
  library.
- Keep loading/error state for General independent from the current retention
  policy request so one unavailable API does not hide the other section.
- Follow test-first and incremental implementation. Verify the source against
  the project's current Python, Flask, and React versions before relying on
  framework-specific behavior.

## Dependency graph

```text
RuntimeSettings default provenance
              |
              v
Super Admin-only read API and source tests
              |
              v
General UI, navigation, and UI states
              |
              v
Full local regression and authenticated browser verification
```

There is no database schema or persistence layer in this dependency graph.

## Task list

See [`superadmin-settings-general-todo.md`](superadmin-settings-general-todo.md)
for per-task acceptance criteria, verification commands, dependencies, and
likely files.

### Phase 1: Runtime source and API

- SGEN-01: Record whether `APP_ENV` uses the existing fallback without changing
  its effective value.
- SGEN-02: Add and test the exact read-only General metadata API and
  authorization.

### Checkpoint: Backend contract

- Focused configuration and API tests pass.
- Explicit and fallback environment sources are distinguishable.
- Anonymous and non-Super Admin access is denied; denied requests do not read
  metadata.
- No database or Supabase access is part of the endpoint.

### Phase 2: Settings UI

- SGEN-03: Add the sourced General values, loading/error/retry states, and
  same-page navigation using existing shadcn/ui primitives where useful.

### Checkpoint: UI behavior

- Existing Data Management retention controls and states remain unchanged.
- General and Data Management have real destinations; coming-soon categories
  remain non-interactive.
- Changed-page tests, targeted lint, build, and browser checks pass.

### Phase 3: Integration verification

- SGEN-04: Run the applicable full local checks and authenticated browser
  verification; record exact results.

### Checkpoint: Ready for review

- All approved spec criteria pass, or unrelated baseline failures are recorded
  without changing unrelated files or weakening checks.
- No hosted Supabase operations, migrations, commits, or staging occur.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Operating systems expose local timezone names differently. | The display could imply a fabricated or ambiguous zone. | Use the active host-reported name only when reliable; otherwise return **Not configured**. Test both available and unavailable cases. |
| `RuntimeSettings` currently does not retain whether `APP_ENV` used its fallback. | The UI could mislabel an explicitly configured value as a default. | Add a small provenance flag and test both paths without changing the effective configuration. |
| General shares a page with a live retention workflow. | A metadata error or navigation edit could regress retention. | Keep the requests and UI states independent; retain existing retention tests and browser checks. |
| Existing tests encode Data Management as the only live Settings link. | New General navigation could break assertions or accidentally activate placeholders. | Update the focused Settings assertions to require exactly General and Data Management as real destinations. |
| Repository-wide frontend lint already reports unrelated baseline errors. | Baseline findings could obscure a regression. | Require targeted lint for changed frontend files, run full lint for comparison, and record unrelated findings without editing them. |
| The worktree has extensive existing uncommitted changes. | Unrelated changes could be overwritten or mixed into this module. | Restrict edits to the task-listed files; do not stage, commit, reset, or clean. |

## Open questions

- None. The timezone source and all display fallbacks are defined in the
  approved spec.
