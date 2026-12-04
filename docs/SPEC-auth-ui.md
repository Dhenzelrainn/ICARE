# Spec: ICARE React Auth UI, V1

Status: approved in conversation on 2026-11-27

Module id: `auth-ui`

Capability map: [`CAPABILITY-MAP-frontend-react.md`](CAPABILITY-MAP-frontend-react.md)

## Objective

Move the Login presentation to React while preserving Flask as the only
authentication boundary. Staff and students continue to sign in through the
existing page using the same fields, CSRF token, error messages, and role
redirects.

## Tech Stack

- Flask serves the existing `/` and `/login` document routes and handles form
  submission.
- React 19 and Vite 8 render the Login presentation.
- Use JavaScript, JSX, and regular CSS. Add no dependencies.

## Commands

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_auth_ui.py"
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_auth.py"
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

## Project Structure

- `templates/Login.html`: Flask development document host with CSRF and flash
  context.
- `frontend/src/pages/AuthLogin.jsx`: React Login presentation.
- `frontend/src/features/loginPageData.js`: reads the CSRF and flash data
  supplied by the Flask document.
- `frontend/src/loginStyles.test.js`: guards contrast between brand text and
  the color mesh.
- `static/css/login.css`: existing Login-only visual treatment.
- `tests/test_auth_ui.py` and frontend `*.test.js` files: host and presentation
  contract coverage.

## Code Style

Keep authentication submission as a native same-origin form. React supplies
the CSRF value from the Flask host; it does not send credentials through
`fetch`.

```jsx
<form action="/login" method="post">
  <input type="hidden" name="csrf_token" value={csrfToken} />
  <input name="username" autoComplete="username" required />
  <input name="password" autoComplete="current-password" required />
</form>
```

## Testing Strategy

- Python tests verify the development and production Login hosts, safe flash
  serialization, CSRF availability, and unchanged authentication behavior.
- Node tests verify exact public path mapping, Vite login/logout proxying, host
  context parsing, and rendered form/accessibility contracts.
- Run the production build and lint.
- Browser-check the local fixture Login page, password toggle, keyboard focus,
  console, network, and layouts at 320, 768, 1024, and 1440 CSS pixels.

## Boundaries

- **Always:** Keep the existing Login visual direction, route aliases, field
  names, native POST, CSRF, accessible flash messages, and local fonts.
- **Ask first:** Change authentication behavior, session handling, rate limits,
  CSRF rules, role redirects, or the Login visual direction.
- **Never:** Add a client-side authentication API, store credentials or tokens
  in browser storage, expose server secrets, or enable account creation or
  password reset as part of this module.

## Success Criteria

- `/` and `/login` render the React Login page through their existing Flask
  route.
- The form submits only `csrf_token`, `username`, and `password` to `/login`.
- Flask continues to own credential validation, rate limiting, session
  rotation, generic errors, and role redirects.
- Both development and production hosts supply the CSRF token and display
  flash messages safely.
- Brand text keeps at least 4.5:1 contrast against the color mesh.
- The password visibility control is keyboard-operable and exposes its state.
- Python tests, frontend tests, lint, build, and required local browser checks
  pass.

## Out of Scope (Deferred)

- Password reset, account creation, social sign-in, and new authentication
  endpoints.
- Changes to logout behavior, session policy, rate limits, role permissions, or
  Supabase integration.
