# Project Agent Instructions

## UI and visual work

- This applies to OpenCode and every coding agent working in this repository.
- Before planning, reviewing, or changing any user-facing UI, read the
  project-root `DESIGN.md` in full. Do not rely only on a summary, prior
  conversation, or memory.
- Follow its Layout, Spacing & Whitespace guidelines across all pages,
  components, and user roles.
- Treat `DESIGN.md` as the source of truth for visual direction, brand colors,
  role-specific layouts, the unified sidebar, responsive behavior, accessibility,
  and UI implementation boundaries.
- Check proposed and completed UI work against `DESIGN.md`. If it is missing,
  unclear, or conflicts with the requested task, pause and ask rather than
  silently inventing or overriding design decisions. A clear, explicit user
  direction may update the design for that task.
- Keep UI-only work within the boundaries in `DESIGN.md`; do not change backend
  logic, database behavior, routes, authentication, business rules, content,
  navigation, or workflows unless the user explicitly expands the scope.
- Do not consider UI work complete until the rendered interface has been
  visually verified for alignment, responsive behavior, content distribution,
  and intentional whitespace.
- When a layout violates these guidelines, correct the underlying layout
  structure instead of adding cosmetic workarounds.
- Follow other applicable repository and user-level instructions as well.

## Reasoning and Execution Efficiency

- Scale investigation and reasoning depth according to task complexity and risk.
- Avoid repeatedly drafting, refining, or reviewing the same specification unless new evidence requires changes.
- Read only project files and skills directly relevant to the current task.
- Reuse previously gathered context instead of unnecessarily re-reading files.
- Prefer simple, maintainable solutions over speculative architecture and premature optimization.
- Do not introduce abstractions or infrastructure for hypothetical future requirements.
- Stop investigating once sufficient evidence exists to make a well-supported decision.
- Consolidate unresolved requirements into a single set of approval questions.
- Maintain thorough validation for security, authorization, database integrity, and destructive operations.
- Do not sacrifice correctness, security, or testing merely to reduce token consumption.
