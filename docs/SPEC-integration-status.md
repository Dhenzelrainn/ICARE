# Spec: Super Admin Integration Status — V1

Status: proposed; requires review before planning or implementation  
Module id: `integration-status`  
Capability map: [`CAPABILITY-MAP-superadmin-settings.md`](CAPABILITY-MAP-superadmin-settings.md)  
Depends on: [`SPEC-settings-platform.md`](SPEC-settings-platform.md), Flask
Super Admin authorization, and server runtime configuration.

## Objective

Give the active Super Admin a coarse, read-only view of whether the app's
Supabase and Redis integrations are configured and reachable. Help the technical
owner distinguish an absent configuration from a configured service that is
currently unavailable without exposing credentials or deployment details.

Success means the Integrations section reports truthful statuses from
server-side checks, remains useful when either dependency is unavailable, and
does not alter either service or any application setting.

## Proposed scope

- Implement only the `integration-status` module from the approved
  `docs/CAPABILITY-MAP-superadmin-settings.md` roadmap.
- Make the existing Integrations category an in-page destination within the
  exact `/super_admin/settings` route.
- Show one concise status for each of Supabase and Redis. Proposed status
  values:
  - `not_configured`: required runtime configuration is absent; do not probe.
  - `healthy`: configuration is present and its read-only health check succeeds.
  - `unavailable`: configuration is present but the bounded check fails or
    times out.
- Keep the other future categories non-interactive until their owning modules
  are separately approved and implemented.
- Keep the view read-only. Do not add credential editing, provider setup,
  database mutations, a schema migration, or browser-to-Supabase access.

## Proposed API contract

Add one Super Admin-only read endpoint:

```http
GET /api/superadmin/settings/integrations
```

Success uses the existing `{ "data": ... }` envelope and `snake_case` fields:

```json
{
  "data": {
    "supabase": { "status": "healthy" },
    "redis": { "status": "unavailable" }
  }
}
```

The only accepted status values are `not_configured`, `healthy`, and
`unavailable`. A dependency failure is returned as that dependency's status;
it does not turn an otherwise successful status response into a generic API
failure. Authentication and authorization failures retain the existing `401`
and `403` behavior. Responses use `Cache-Control: no-store`.

The response must not include URLs, hostnames, ports, key-presence details,
credentials, versions, provider messages, exception text, or stack traces.

## Proposed health-check behavior

- Read configuration from the existing server-side `RuntimeSettings`; do not
  accept a URL, key, or service identifier from the request.
- Check Redis with a read-only `PING`, using explicit connect and socket
  timeouts. Do not use the unbounded default client operation for this probe.
- Check Supabase with a documented, read-only health probe. The selected probe
  must be verified against current Supabase documentation before implementation
  and must not write data or depend on exposing a secret to the browser.
- Bound each probe to a proposed two-second timeout and run configured probes
  concurrently. Do not retry automatically or poll in the background.
- A timeout or connection/probe failure maps to `unavailable`; return no
  diagnostic detail to the browser. Log only a fixed service identifier and
  safe failure code if server-side logging is needed.
- Perform authorization before invoking any probe. A denied request must not
  contact either dependency.

## UI behavior

- The Integrations category becomes a keyboard-accessible in-page link only
  when this module is implemented. Data Management remains available and keeps
  its existing audit-retention behavior.
- Show Supabase and Redis as labeled rows or compact status groups using the
  existing shadcn/ui components and ICARE tokens.
- Pair status text with its visual treatment; do not use color alone.
- Provide an accessible loading state and a generic unavailable state if the
  status endpoint itself cannot be read. Do not invent configuration or health
  data.
- Do not show an edit action, credentials, connection strings, or a manual
  configuration form.

## Tech stack and project structure

- Flask owns the exact API route, Super Admin authorization, runtime
  configuration access, bounded probes, and response shape.
- React renders the Integrations section inside the existing Settings route and
  uses the shared same-origin API client.
- Expected implementation locations:
  - `roles/superadmin/settings/` for the server-side status service/API module
  - `app.py` and `core/auth.py` only for exact route registration and
    authorization, if required by the existing feature pattern
  - `frontend/src/pages/SuperAdminSettings.jsx` and its page stylesheet/tests
  - `tests/` for Flask API and authorization tests
- No database migration or new dependency is proposed.

## Code style

Keep the external response allowlisted and derive it from fixed server-owned
service identifiers:

```python
return jsonify({
    "data": {
        "supabase": {"status": supabase_status},
        "redis": {"status": redis_status},
    }
})
```

Only the three documented status values may reach the response. Provider
exceptions and runtime configuration values stay server-side.

## Testing strategy

- Unit-test configured, unconfigured, healthy, unavailable, and timeout outcomes
  using injected probe dependencies; tests must not require live services.
- Flask tests verify exact route behavior, Super Admin access, `401`/`403`
  denials before probes, no-store headers, exact response keys/status enums, and
  absence of URLs, credentials, or exception text.
- Frontend tests verify the Integrations destination, loading/error/status
  states, keyboard access, and absence of mutation controls or secrets.
- Browser verification uses local services only, confirms no browser-to-Supabase
  request, checks console/network output, and covers 320, 768, 1024, and
  1440 CSS-pixel widths.
- Repository verification commands:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
npm --prefix frontend test
npm --prefix frontend run lint -- <changed frontend files>
npm --prefix frontend run build
```

## Boundaries

### Always

- Keep Flask authoritative for authorization and all service checks.
- Use only server runtime configuration and fixed service targets.
- Bound network operations and return coarse, truthful statuses.
- Keep settings responses uncached and free of secrets or internal diagnostics.
- Preserve the existing Settings route, shell, Data Management workflow, and
  other role navigation.

### Ask first

- Adding dependencies, changing runtime configuration requirements, or
  introducing a new external service.
- Expanding the status view to other providers, deployment configuration, or
  service details.
- Changing authorization, existing provider behavior, or hosted service state.

### Never

- Return or log credentials, connection strings, secret values, raw provider
  errors, or stack traces.
- Let the browser contact Supabase or Redis directly.
- Perform writes, migrations, credential edits, or automatic retries as part of
  a status check.
- Report a service healthy solely because credentials are configured.

## Success criteria

- The active Super Admin can read coarse Supabase and Redis statuses from the
  Integrations section; anonymous and other roles are denied.
- Missing configuration, a successful check, and a failed/timed-out check map to
  the documented statuses.
- Each check is bounded; one unavailable dependency does not hide the other's
  status.
- The browser receives no credentials, service URLs, or provider diagnostics and
  makes no direct Supabase/Redis request.
- No database state, existing setting, route outside the Settings API, or
  unrelated navigation changes.
- Tests, lint, build, and required local responsive/browser checks pass.

## Out of scope

- Security/session policy changes, maintenance enforcement, privacy notices,
  retention policies beyond `settings-audit`, privacy requests, and notification
  providers.
- Credential or deployment-configuration editing.
- Hosted Supabase access or deployment.

## Open questions for review

1. Which documented Supabase health probe best represents the intended coarse
   status without making a data query or exposing a secret?
2. Is the proposed two-second timeout per configured probe acceptable?
3. Are the three proposed statuses (`not_configured`, `healthy`,
   `unavailable`) sufficient, with no last-checked timestamp or diagnostics?
