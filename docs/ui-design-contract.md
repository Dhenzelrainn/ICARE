# iCare UI Design Contract

## Product and scope

iCare is a daycare and early-learning experience for students, teachers, admins,
and super admins. This contract guides the Flask/Jinja interface rebuild. Keep the
existing iCare logo and blue identity; improve clarity and consistency without
copying another product's branding.

The confirmed student age range is 3–5; the specific reading level remains
undecided. Keep learning choices image-led and instructions short and concrete.
Pair icon-based controls with text labels, and do not assume independent reading.

## Visual language

- **Brand accent:** `#1E90FF` (existing iCare blue), used for links, highlights,
  and illustration accents.
- **Primary action / deep blue:** `#004085`, used for filled actions and
  navigation backgrounds where white text needs strong contrast.
- **Deep ink:** `#17324D`; **body text:** `#243746`;
  **muted text:** `#526574`.
- **Canvas:** `#FFFFFF`; **soft surface:** `#F5F8FC`;
  **border:** `#D7E1EA`.
- **Focus ring:** `#003366` on light surfaces; filled dark actions need a
  contrasting focus indicator on the control as well as around it.
- **Status colors:** success `#166534`, warning `#854D0E`, danger `#B42318`.
  Status must also be conveyed with text or an icon, not color alone.
- Use a system sans-serif stack. Do not add a remote font dependency.
- Use a compact type scale: `0.875rem`, `1rem`, `1.25rem`, `1.5rem`,
  `2rem`; reserve the largest sizes for page-level headings.
- Use a 4px spacing rhythm (`0.25rem` increments), with 4px/8px/12px corner
  radii. Prefer borders and restrained shadows over stacked elevation.

Color combinations must be checked against WCAG 2.1 AA. The bright brand blue
is an accent, not an automatic choice for small white-on-blue text.

## Page and component hierarchy

- **Student and learning pages:** friendly, image-led, direct. Keep learning
  categories and the next action obvious; retain useful artwork proportions.
- **Admin, Teacher, and Super Admin:** calm, information-dense surfaces with
  clear page titles, grouped actions, readable forms, and scannable tables.
- **Shared patterns:** skip link, page shell, primary navigation, page heading,
  form labels/help/errors, buttons, cards, tables, status messages, empty/error
  states, and visible focus.
- Prefer semantic HTML and native controls. Icons supplement labels; they do not
  replace them.
- Do not show fixture content or imply that an unavailable database action
  succeeded. A current `503` remains an honest unavailable state.

## Responsive and accessibility requirements

- Verify at 320, 768, 1024, and 1440 CSS pixels; prevent horizontal page overflow.
- Reflow navigation, forms, cards, and tables for narrow screens. Tables may use
  a labeled horizontal-scroll region when a useful stacked alternative is not
  practical.
- Keep keyboard order logical and focus indicators visible. Use `:focus-visible`
  without removing the browser's focus indication.
- Associate every input with a persistent label; connect help and validation
  text programmatically where applicable.
- Respect `prefers-reduced-motion`. Do not rely on animation to communicate
  state.

## Boundaries

- Keep Flask/Jinja, existing routes, endpoint names, form names, and template
  context contracts.
- Preserve existing game rules and interactions during presentation work.
- Test fixtures are test-only; no production preview route or fake persistence.
- Database replacement/integration and frontend framework migration are out of
  scope.
