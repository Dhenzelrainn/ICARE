# ICARE Design System

## Purpose and scope

This document defines the visual direction for the ICARE Daycare Management
System. It applies to the Login, Student, Teacher, Admin, and Super Admin
interfaces.

The design direction is **Light Soft SaaS with Playful Educational Minimalism**.
Prioritize clear staff workflows and readable information. Let the existing
logo and educational content provide personality; keep interface decoration
subtle.

Student-facing learning experiences are for children ages 3–5. Keep choices
visual and instructions short and concrete; pair icons with text, and do not
assume independent reading. The specific reading level remains undecided.

Reading this as: a daycare management system for staff and students, with a
professional light SaaS interface and restrained educational accents;
ENERGY 2 / RHYTHM 2 / MOTION 1.

This is a visual contract. UI work must preserve existing routes,
authentication, database behavior, content, navigation destinations, role
permissions, and interactions. The approved shell-level exception is one shared
sidebar design for Super Admin, Admin, Teacher, and Student, including aligning
the Student shell to that sidebar while preserving its content and workflows.

An incremental React/Vite frontend migration is separately approved. Flask stays
authoritative for authentication, sessions, CSRF, authorization, database access,
business rules, and unavailable writes. The migration and its first-page scope
are recorded in `docs/CAPABILITY-MAP-frontend-react.md` and `docs/SPEC-react-host.md`;
the first Super Admin page scope is also defined in
`docs/SPEC-superadmin-portal.md`. Unmigrated routes continue using their existing
Flask/Jinja behavior. This exception changes the frontend implementation, not
the visual direction or backend boundary.

## Login page direction

The Login page uses an approved dark presentation that is an exception to the
light application shell. Keep this visual exception limited to Login. The
approved `auth-ui` React migration puts the presentation markup in
`frontend/src/pages/AuthLogin.jsx`; `templates/Login.html` remains the Flask
development host, and `static/css/login.css` remains the page-specific
stylesheet:

- **Background:** layered royal-blue-to-navy linear gradient with a soft mesh of
  the five logo colors (red, green, blue, yellow, purple) plus a teal glow.
- **Contrast:** a 65% navy scrim sits above the mesh and below brand text,
  maintaining at least 4.5:1 contrast against the brightest possible mesh
  blend.
- **Branding:** `static/icare-logo3.png` scaled to the card width, a prominent
  uppercase "DAYCARE MANAGEMENT SYSTEM" eyebrow centered and tightly spaced
  above it, with the Fredoka display headline kept close below the wordmark.
- **Card:** white surface with a 30px radius, soft navy shadow, a Fredoka
  "Welcome back!" title, Inter form controls, and a five-color stripe below
  the primary button in logo order.
- **Action:** the Login primary button uses `#0b4fce` (hover `#083c9e`) as the
  approved exception for this dark screen. White text on `#0b4fce` has a 6.94:1
  contrast ratio.
- **Fonts:** locally served Fredoka and Inter files under `static/fonts`; do not
  load fonts from a third-party CDN.

This Login-only treatment sets the form apart from role portals while the
existing wordmark colors carry ICARE identity on the dark canvas.
The split layout gives the wordmark and sign-in task separate visual zones.
Fredoka echoes the wordmark's rounded letter blocks, while Inter keeps the form
labels and controls readable. The card shadow lifts the white form from
the gradient, and the blue action shadow reinforces the primary submission
button. The larger card radius separates the task surface from the smaller
control corners. The person and lock glyphs identify their fields, and the
five-color stripe repeats the wordmark order.

All other role interfaces keep the light system described below.

## Brand identity

Use `static/icare_logo2.png` as the current ICARE wordmark across the system UI.
The Login page and Super Admin sidebar use `static/icare-logo3.png`. Preserve
both images unchanged and maintain their aspect ratios. Do not stretch, crop,
redraw, or recolor them.

The following HEX values are the dominant sampled pixels in the five colored
letter panels of `icare_logo2.png`. The raster artwork contains additional
shading and antialiased pixels, so keep the image itself as the source of truth.

| Logo color | HEX |
| --- | --- |
| Red | `#FC3E3D` |
| Green | `#3FC249` |
| Blue | `#3A82FC` |
| Yellow | `#FDC003` |
| Purple | `#9E36B1` |

The logo blue `#3A82FC` identifies the artwork. It is not the primary-action
blue. Keep `#004085`, the existing `--color-primary` in `app.css`, for primary
buttons and links with white text. White on `#004085` has a 10.13:1 contrast
ratio; white on `#3A82FC` has a 3.63:1 ratio and does not meet the 4.5:1
requirement for normal text. Do not substitute logo blue for the primary-action
token.

The existing `--color-brand` and `--login-*` swatches do not all match the
sampled logo colors. During approved UI implementation, align logo-color
tokens to the five exact samples while keeping the separate accessible
primary-action token. Do not make up intermediate brand shades or alter the
logo to force a match.

Do not use all five bright logo colors decoratively on every screen. Use purple
sparingly for activity emphasis, and use red, green, or yellow only for their
relevant status states. Status badges use a compact outlined pill with a pale
semantic surface and matching dark text. Active remains green. Do not use bright
logo hues as badge fills. Alerts and notices keep dark semantic text on their
pale surfaces.

`static/logo.png` has been removed. Do not restore it or leave UI references
pointing to that deleted path. Use `icare_logo2.png` for visible wordmarks. Do
not force the wide wordmark into a square favicon; use an existing approved
small mark if available, or request one before creating a replacement.

Known implementation follow-up: existing favicon references in Dashboard,
Admin, Teacher, and Super Admin still point to the removed `logo.png` path.
The unused shared `templates/base.html` also uses the deleted path for its
favicon and visible wordmark. Update stale references in an approved UI
implementation slice; do not restore the deleted file. Login no longer
references it.

## Color tokens

Use these neutral and semantic values as the starting point. They reuse colors
already present in `app.css` where possible.

| Role | HEX | Use |
| --- | --- | --- |
| Page background | `#F5F8FC` | Soft off-white application canvas |
| Surface | `#FFFFFF` | Cards, forms, navigation surfaces |
| Selected surface | `#EFF6FF` | Pale blue background for selected navigation |
| Hover surface | `#E8F0FA` | More visible hover background for navigation rows |
| Border | `#D7E1EA` | Thin separators and control boundaries |
| Heading ink | `#17324D` | Headings and high-priority text |
| Body text | `#243746` | Main readable text |
| Muted text | `#526574` | Secondary text and helper copy |
| Primary action | `#004085` | Blue buttons and links with white text |
| Primary hover | `#003366` | Hover and active emphasis |
| Focus outline | `#003366` | Visible keyboard focus |
| Success text | `#166534` | Success state text |
| Success surface | `#F0FDF4` | Pale success-state background |
| Warning text | `#854D0E` | Warning state text |
| Warning surface | `#FFFBEB` | Pale warning-state background |
| Error text | `#B42318` | Error state text |
| Error surface | `#FEF2F2` | Pale error-state background |
| Information surface | `#EFF6FF` | Pale information-state background |
| Disabled surface | `#E6EDF3` | Disabled controls |

Documented neutral, selected-state, and semantic surface tokens are allowed.
They are functional roles, not additional brand colors. Use these tokens rather
than one-off color values. New surface tokens must have a named role and meet
contrast requirements. Do not introduce arbitrary new brand colors; the five
sampled logo colors remain the complete brand palette.

Pair status text with its documented semantic surface and, when useful, the
matching logo color as a small accent. Never use color alone to communicate
state. Keep the active visual palette restrained; status colors appear only
when that status exists.

## Typography

Use Fredoka for headings and Inter for all normal text across every page,
including navigation, form controls, labels, and data values. Serve both fonts
locally from `static/fonts`; do not use Poppins, Nunito, or a third-party font
request.

Use these stacks:

- **Headings:** `"Fredoka", ui-rounded, "Segoe UI", sans-serif`
- **Normal text:** `"Inter", ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif`

The shared font stylesheet provides both local faces to Flask/Jinja and React
pages. Use Fredoka only for semantic headings (`h1`–`h6`); sidebar labels,
navigation, metric values, body copy, and controls use Inter.

| Text role | Size | Guidance |
| --- | --- | --- |
| Body | `1rem` | Line-height around `1.5` |
| Small/helper | `0.875rem` | Keep readable and high contrast |
| Section heading | `1.25rem` | Clear hierarchy without oversized type |
| Page heading | `1.5rem` to `2rem` | Use the existing fluid heading pattern |
| Compact labels | `0.875rem` to `1rem` | Sentence case; visible field labels |

Use weight to distinguish headings, labels, and values. Avoid decorative
monospace type, widely tracked uppercase labels, and oversized display text.

## Spacing and layout

Use the spacing scale already defined in `app.css`:

| Token | Value |
| --- | --- |
| `--space-1` | `4px` |
| `--space-2` | `8px` |
| `--space-3` | `12px` |
| `--space-4` | `16px` |
| `--space-6` | `24px` |
| `--space-8` | `32px` |
| `--space-12` | `48px` |

Use smaller steps to group related controls and larger steps to separate
sections. Keep content within the existing `75rem` maximum width where that
layout applies. Page structure follows each existing workflow, not a dashboard
or landing-page template.

Design for narrow screens as a distinct reflow, not a compressed desktop view.
Preserve all destinations and controls, prevent horizontal page overflow, and
keep interactive targets at least `44px` high. Tables that cannot reflow may
scroll within their own bounded container.

### Layout, Spacing & Whitespace

#### Core principle

Whitespace must be intentional, balanced, and purposeful. It should improve
readability, establish visual hierarchy, and separate related content.

Do not treat available screen space as an obligation to fill the entire
viewport. Every component must have a functional or informational purpose.

#### Content width & distribution

- Use the available content area efficiently without unnecessarily stretching
  components.
- Set component widths according to their content, purpose, and visual
  hierarchy.
- Avoid excessively narrow cards surrounded by large unused horizontal spaces.
- Avoid full-width cards when their content occupies only a small portion of
  the available width.
- Apply maximum-width constraints at the appropriate layout level rather than
  independently centering nested components.
- Do not use arbitrary fixed widths that create unbalanced layouts on different
  screen sizes.
- Use responsive grid and flex layouts to distribute content naturally.
- Tables and data-heavy interfaces may occupy the full available width when
  beneficial.
- Forms and settings interfaces should maintain comfortable, controlled content
  widths.

#### Intentional whitespace

Acceptable whitespace:

- Separation between related content groups.
- Breathing room around headings and interactive elements.
- Space that improves readability and visual hierarchy.
- Natural empty space below short page content.
- Balanced outer margins around constrained layouts.

Unacceptable whitespace:

- Large unexplained gaps between navigation and content.
- Excessive empty space inside stretched cards.
- Large horizontal gaps caused by conflicting width constraints.
- Independently centered content that appears disconnected from surrounding
  elements.
- Excessive vertical spacing between related components.
- Empty columns or containers without a functional purpose.
- Artificial spacing used to compensate for incorrect layout structure.

Do not eliminate intentional whitespace simply to increase visual density.

#### Spacing system

Follow the existing 4px-based spacing system and design tokens. In React, use
the existing Tailwind CSS spacing utilities; in Flask/Jinja pages, use the
spacing tokens defined in `app.css`.

Recommended spacing:

| Context | Spacing |
|---|---|
| Icon and text | 8px |
| Related labels and descriptions | 4–8px |
| Related form elements | 12–16px |
| Card padding | 16–24px |
| Gap between cards | 16–24px |
| Gap between major sections | 24–32px |
| Secondary navigation and content | 24–32px |
| Main page padding | 24–32px on desktop |

These values are guidelines, not rigid requirements. Adjust according to
content density, viewport size, and existing component conventions.

Avoid arbitrary spacing values unless justified by a specific design
requirement.

#### Alignment & visual hierarchy

- Maintain consistent alignment between page titles, descriptions, cards,
  tables, and forms.
- Align related components along shared horizontal and vertical axes.
- Use top-left alignment as the default for administrative interfaces.
- Center content only when appropriate, such as authentication pages, empty
  states, loading states, or focused dialogs.
- Keep labels, values, inputs, and actions consistently aligned.
- Ensure adjacent cards share a consistent starting position.
- Do not force cards to have equal heights when doing so creates unnecessary
  internal whitespace.
- Avoid disconnected or floating content containers.

#### Layout patterns

Choose layouts according to the type and amount of content.

**Dashboard pages**

- Use responsive grids for metrics, charts, and related information.
- Allocate more space to primary information than secondary information.
- Avoid oversized metric cards containing minimal data.

**Settings pages**

- Use a shared parent layout for secondary navigation and main content.
- Keep navigation and content visually connected.
- Use horizontal settings rows for simple configuration controls.
- Use multi-column layouts only when secondary information provides
  meaningful context.
- Render only the active settings category when using category-based
  navigation.

**Form pages**

- Use controlled content widths for readability.
- Group related fields into logical sections.
- Use multiple columns for related short fields when appropriate.
- Avoid unnecessarily wide inputs and excessive gaps between fields.

**Table and record pages**

- Use available width when it improves data readability.
- Size columns according to their content and importance.
- Avoid excessive row heights and unnecessary column spacing.
- Keep filters, search controls, and actions compact and aligned.

**Detail pages**

- Establish a clear primary information area.
- Use secondary columns for relevant supporting information only.
- Avoid creating additional cards solely to occupy empty space.

#### Responsive behavior

- Use responsive layouts rather than relying on a single desktop resolution.
- Allow content columns to resize or stack naturally as available space
  decreases.
- Prevent horizontal overflow, overlapping elements, clipped content, and
  unnecessary layout shifts.
- Use flexible sizing and appropriate minimum-width constraints.
- Reduce outer padding and spacing on smaller screens where appropriate.
- Preserve readable content widths on large desktop monitors.
- Do not assume that a layout that works at one viewport width will work at
  every width.

#### Prohibited layout practices

Do not:

- Stretch cards solely to fill empty screen space.
- Add unnecessary cards, statistics, illustrations, or features to occupy
  whitespace.
- Use oversized padding to make sparse content appear substantial.
- Use empty spacer elements or arbitrary margins to compensate for structural
  layout problems.
- Apply nested centering and maximum-width constraints without understanding
  their combined effects.
- Force components to occupy the full viewport height without a functional
  requirement.
- Introduce excessive visual density merely to eliminate whitespace.
- Redesign unrelated components when correcting a localized layout issue.

Fix the underlying layout structure rather than masking spacing problems with
cosmetic adjustments.

#### Visual verification

Before considering any UI implementation or layout modification complete:

- Inspect the actual rendered interface using browser-based testing.
- Verify the layout at representative desktop, tablet, and mobile viewport
  widths.
- Check alignment, content distribution, spacing consistency, and visual
  hierarchy.
- Inspect parent containers, grid definitions, flex properties, width
  constraints, margins, and padding when unexpected whitespace appears.
- Confirm that components remain readable and appropriately sized.
- Verify that the layout contains no unintended gaps, overflow, or disconnected
  content areas.
- Preserve existing functionality and the established iCare visual identity.

A layout is not considered complete merely because it compiles successfully or
passes automated functional tests. Visual correctness must also be verified.

#### Design standard

Prioritize intentional whitespace, balanced content distribution, consistent
alignment, appropriate component sizing, and responsive behavior.

Use space to support functionality and readability, not decoration or
artificial visual fullness.

Every layout decision must serve the user experience.

## Components

### Surfaces and cards

- Use white surfaces on the soft off-white page background.
- Prefer a thin neutral border. Apply the existing small shadow only when it
  clarifies elevation.
- Use cards to group related information, not as a default wrapper for every
  section.
- Keep cards compact. Avoid oversized padding, repeated decorative card grids,
  and uniform heavy shadows.

### Corners

Use the existing radius steps deliberately:

- `4px` for compact controls and tags, except for the approved outlined pill
  treatment on functional status badges
- `8px` for buttons, inputs, and standard surfaces
- `12px` for larger grouped surfaces or dialogs

Do not make every component pill-shaped.

### Buttons and links

- Primary actions use `#004085` with white text; hover uses `#003366`.
- Secondary actions use a neutral surface and border.
- Destructive actions use the error token and must remain distinguishable from
  ordinary actions.
- Keep visible hover, active, disabled, and keyboard-focus states.
- Use links for navigation and buttons for actions. Preserve existing
  destinations and behavior.

### Forms

- Keep visible labels associated with their fields.
- On the Super Admin Teachers and Students list filters, use the compact visible
  labels “Search” and “Year” instead of the longer redundant wording.
- Use consistent control heights, spacing, help text, and error placement.
- Show validation with text as well as color.
- Retain a visible focus indicator on every keyboard-operable control.

### Navigation

Keep the four role workflows visually related but functionally distinct.
Preserve each role's existing destinations and active route. The active item
must be identifiable by more than color alone. Do not add, remove, or rename
navigation items as part of styling work.

### Unified role sidebar

Super Admin, Admin, Teacher, and Student use the same sidebar design and color
treatment. The sidebar shell, header treatment, typography, spacing, icon
placement, borders, and interaction states are identical across roles. Only
navigation items, the active route, and permission-based item visibility may
differ. Do not introduce role-specific sidebar colors, gradients, or visual
variations.

The migrated Super Admin React shell is the reference implementation for this
shared sidebar standard. Reuse its shell styling for other migrated roles while
keeping each role's navigation and page-specific styling separate.

- **Desktop width:** `250px`, with the content offset aligned to the sidebar.
- **Mobile width:** `min(250px, calc(100vw - 24px))`, contained within the
  viewport. Preserve the existing mobile drawer open/close behavior and
  breakpoint.
  When the Student shell is aligned to this shared sidebar, use that same
  drawer pattern rather than introducing a separate mobile navigation design.
- **Surface:** `#FFFFFF` with a `1px` `#D7E1EA` divider. No gradient or
  role-colored background.
- **Navigation row:** at least `44px` high, with `8px 12px` padding, an `8px`
  icon-to-label gap, and the shared `0.875rem` navigation text size.
- **Section labels:** `0.875rem` and bold (`700`) to distinguish navigation
  groups from clickable destinations.
- **Icons:** `20px` for sidebar items. Use the same existing icon family,
  alignment, and visual weight in every role.
- **Active item:** `#EFF6FF` selected surface, `#3A82FC` inset `3px` leading
  indicator, `#004085` text, and `700` font weight. The indicator marks the
  current route; it is not decorative. The indicator has a verified `3.34:1`
  contrast ratio against the selected surface.
- **Inactive item:** `#526574` text on the white sidebar surface.
- **Hover and focus:** use the same `#E8F0FA` hover surface in every
  role. Keep the existing `3px` `#003366` focus outline with `3px` offset.
- **Toggle:** preserve the existing control and its open/close behavior. It
  must retain an accessible name, visible focus, and an expanded state that
  reflects whether the drawer is open. Do not add destinations or role-specific
  controls as part of styling.

### Tables and data groups

Use readable row spacing, neutral headers, and thin separators. Keep the
decision-relevant data prominent without turning every value into an equal
statistic card. Only show real project data; do not invent metrics or events.

Status badges across React and Flask pages use the same compact outlined pill:
dark semantic text and border on the corresponding pale success, warning, error,
or information surface; neutral states use muted text and the neutral surface.
Active remains green. Keep the status word visible so state is never conveyed by
color alone. The user-approved pill treatment distinguishes these functional
labels from surrounding table data without using solid fills.

On the Super Admin Teacher information screen, lead with an initials-based
identity summary and show the existing teacher ID, status, and registration date
when available. Use initials instead of an assumed profile photo, and do not add
statistics that are not present in the teacher record. Keep the unchanged
read-only Personal details, Contact details, and Address in separate surfaces.
Give Personal details the full row, then place Contact details and Address side
by side when space allows. This brings real identity information forward while
keeping the remaining fields easy to scan.

### Role-specific information density

Keep each role's content density appropriate to its existing work while
sharing the same sidebar and visual tokens:

| Role | Information density |
| --- | --- |
| Super Admin | Highest operational density for cross-role oversight, account management, records, and forms. Keep controls readable. |
| Admin | Medium-high density for teachers, students, enrollment, activities, and reports. |
| Teacher | Medium density focused on student records, attendance, reports, and progress. |
| Student | Lower density with visual learning choices, less administrative detail, and generous touch targets. |

Density changes scanning priority and spacing, not content, permissions,
destinations, or workflow.

## Component interaction standards

- Preserve existing destinations and behavior. Links navigate; buttons perform
  actions. Do not add dead controls.
- Keep visible hover, pressed, selected, disabled, and keyboard-focus states.
  Disabled controls must not appear interactive.
- Use native links and buttons, preserve logical keyboard order, and keep every
  control keyboard-operable with a visible focus indicator.
- Interactive targets are at least `44px` high. Do not rely on color alone for
  selection, validation, or status.
- Use `16px` icons for inline status and table actions, `20px` for navigation
  and standard controls, and `24px` for prominent standalone section or empty
  state icons. Align icons with their labels and use an `8px` gap.
- Decorative icons are hidden from assistive technology. Icon-only controls
  have an accessible name. Do not replace existing educational artwork with
  generic icons.

## UI states and accessibility

Apply consistent visual treatment to the states the existing interface
supports:

- **Loading:** identify what is loading and avoid motion that runs indefinitely.
- **Empty:** explain why the view is empty and show an existing relevant action
  when one is available.
- **Error:** state what failed and provide a next step only when the existing
  workflow supports it.
- **Success and warning:** pair the semantic color with readable text.
- **Disabled:** make unavailable controls visibly unavailable and noninteractive.

Styling must not introduce new state logic, routes, retry actions, or other
behavior. Request separate approval if a missing state requires new behavior.

Meet WCAG AA contrast: at least `4.5:1` for normal text and `3:1` for large
text. Keep keyboard focus visible, maintain logical keyboard access, provide
meaningful image alternatives, and do not rely on color alone.

## Motion and decoration

MOTION 1: use brief transitions for interaction feedback only. Respect
`prefers-reduced-motion`. Do not use endless pulses, parallax, decorative
orbs, unnecessary gradients, or glass effects. An exception needs a clear
product or usability purpose.

## Implementation boundaries

The existing application uses Python Flask 3.1.3, Jinja2 3.1.6, HTML, CSS, and
vanilla JavaScript. React 19 and Vite 8 are approved for the incremental
frontend migration, using JavaScript/JSX, project CSS, and the existing
shadcn/ui components. Those components use the existing Tailwind CSS
integration. Existing Bootstrap assets and Jinja templates remain in place for
pages not yet migrated.

### React component standard

For React pages, use the existing project-owned shadcn/ui components in
`frontend/src/components/ui` as the standard building blocks for buttons,
inputs, forms, menus, navigation and sidebars, dialogs, tables, and other
available interface primitives. Compose page-specific layouts from these
primitives rather than creating parallel custom versions. Add a component from
shadcn/ui only when the project does not already have a suitable one and the
approved page slice needs it.

shadcn/ui supplies component structure and interaction patterns, not a new
ICARE visual theme. Keep the existing ICARE color tokens, Fredoka/Inter
typography, spacing, corner radii, information density, and accessibility requirements.
Map component theme variables and variants to the tokens in this document;
do not let stock shadcn defaults introduce a different palette, typography, or
visual identity.

Use the shadcn/ui Sidebar primitives for the shared React role sidebar where
they can preserve its approved contract: the documented dimensions, role
destinations and permissions, active-route treatment, desktop behavior, and
mobile drawer interaction. Do not use the library as a reason to change those
behaviors or add navigation. Custom composition remains appropriate when a
component does not fit an existing workflow, provided it follows this design
contract and does not duplicate an available primitive without a reason.

Keep Flask authoritative for authentication, sessions, CSRF, authorization,
database access, business rules, and deferred writes. A migrated React page
must preserve its existing route and authorization boundary; do not add a
catch-all fallback that captures routes outside the approved migration slice.
Use the shared tokens and existing page behavior as the source of truth.

Migrated role sidebars use Lucide icons for consistent, recognizable
navigation glyphs; pair each icon with its text label and retain the existing
iCare shell, dimensions, and active-route behavior. Unconverted Jinja sidebars
retain their current icon family until their module is migrated.

Implement and verify one approved page slice at a time. Use the same sidebar
specification in all four role interfaces and preserve the current mobile
drawer behavior.
