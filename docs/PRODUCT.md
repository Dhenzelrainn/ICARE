# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The product serves one public standalone daycare in the user's barangay.
Municipal staff use the Admin role to oversee that daycare; Teachers manage
their assigned students, and Students use the early-learning activities. The
Super Admin role is reserved for the technical owner, not routine municipal
operations.

## Product Purpose

iCare combines the administration of one public daycare, including student and
teacher records, enrollment, attendance, reports, and progress, with
interactive early-learning games. Success means municipal staff and Teachers
can handle the daycare's approved workflows while Students can use the learning
activities in the same product.

## Positioning

iCare brings role-based management for one public daycare and student-facing
early-learning games together in one web product.

## Operating Context

Municipal Admin users oversee the single daycare's approved operations.
Teachers work with their assigned students, attendance, reports, and progress.
Students use category-based learning games. The Super Admin role is reserved
for technical ownership; its operational data permissions require review before
the remaining AUTH read work.

## Capabilities and Constraints

- The existing application uses Flask and Jinja. Preserve its routes, form
  contracts, role permissions, and workflows unless a change is explicitly
  approved.
- The implementation plan uses Supabase authentication and role-based read
  access. The separately approved school-structure, teacher-assignment,
  student-placement, and attendance writes are not yet implemented; unrelated
  write workflows and game-score persistence remain deferred.
- The product is not a multi-daycare platform. Do not add daycare onboarding,
  tenant switching, or cross-daycare management.
- The frontend rebuild comes before the remaining AUTH work. Use test-only
  fixtures for the visual rebuild; review the already-applied local schema and
  Super Admin read permissions before resuming AUTH implementation.
- Test fixtures must remain test-only. Do not present sample data as production
  data or claim an unavailable operation succeeded.
- Support responsive use and meet WCAG 2.1 AA.
- The intended student age range is 3–5. Reading level and child-data retention
  and reader policies remain undecided; do not assume them.

## Brand Commitments

Preserve the iCare name, existing logo, and blue identity.

## Evidence on Hand

The repository includes the iCare wordmark at `static/icare_logo2.png` and
educational category artwork under `static/`. Keep fixtures test-only and do not
invent customer evidence or product outcomes.

## Product Principles

- Keep staff management workflows and student learning activities within the
  same product.
- Preserve existing role boundaries, routes, and workflow contracts.
- Represent data and operation outcomes honestly; never fabricate production
  records or successful writes.

## Accessibility & Inclusion

Meet WCAG 2.1 AA and support responsive layouts. The specific student reading
level has not been established.
