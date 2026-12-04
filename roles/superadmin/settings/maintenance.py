from datetime import datetime, timezone
import hashlib
import json
from uuid import UUID

from flask import current_app, request
from flask_login import current_user

from core.maintenance_mode import MaintenanceWindow, parse_instant, parse_window
from .audit_retention import (
    CSRF_FIELD,
    _parse_revision,
    _reauthenticate_and_sign_out,
    _request_form,
    _response,
    log_settings_audit_security_attempt,
)
from .store import (
    SettingsStoreForbidden,
    SettingsStoreUnavailable,
    SettingsStoreValidationError,
    _client,
    _normalize_actor_id,
)


MAINTENANCE_PATH = "/api/superadmin/settings/maintenance"
_CONFLICTS = {
    "stale_revision": "The maintenance window changed. Reload it before trying again.",
    "window_active": "Maintenance is active. End it before setting a new window.",
    "mutation_id_reused": "This request was already used. Reload before trying again.",
}


def _validated_row(data):
    """Return the stored window and revision, refusing anything malformed."""
    try:
        starts, ends = data["starts_at"], data["ends_at"]
        if type(data["revision"]) is not int:
            raise ValueError
        if (starts, ends) == (None, None):
            window = MaintenanceWindow()
        else:
            window = MaintenanceWindow(parse_instant(starts), parse_instant(ends))
            if window.ends_at <= window.starts_at:
                raise ValueError
    except (KeyError, TypeError, ValueError):
        raise SettingsStoreUnavailable("Invalid maintenance window.") from None
    return window, {
        "starts_at": starts, "ends_at": ends, "revision": data["revision"]
    }


class MaintenanceStore:
    def __init__(self, settings, client_factory=None):
        self._settings = settings
        self._client_factory = client_factory or _client

    def _rpc(self, name, arguments):
        try:
            response = self._client_factory(self._settings).rpc(
                name, arguments
            ).execute()
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code == "42501":
                raise SettingsStoreForbidden("Not authorized.") from None
            if code == "22023":
                raise SettingsStoreValidationError("Invalid request.") from None
            raise SettingsStoreUnavailable("Storage is unavailable.") from None
        data = getattr(response, "data", None)
        if not isinstance(data, dict):
            raise SettingsStoreUnavailable("Invalid storage response.")
        return data

    def read_for_enforcement(self):
        return _validated_row(
            self._rpc("read_maintenance_window_for_enforcement", {})
        )[0]

    def get(self, actor_id):
        return _validated_row(self._rpc(
            "get_maintenance_window",
            {"p_actor_id": _normalize_actor_id(actor_id)},
        ))[1]

    def apply(
        self, actor_id, action, starts_at, ends_at, *,
        expected_revision, mutation_id, request_digest,
    ):
        data = self._rpc("apply_maintenance_window", {
            "p_actor_id": _normalize_actor_id(actor_id),
            "p_action": action,
            "p_starts_at": starts_at and starts_at.isoformat(),
            "p_ends_at": ends_at and ends_at.isoformat(),
            "p_expected_revision": expected_revision,
            "p_mutation_id": mutation_id,
            "p_request_digest": request_digest,
        })
        if data.get("status") == "conflict":
            return data
        if data.get("status") != "ok" or type(data.get("changed")) is not bool:
            raise SettingsStoreUnavailable("Invalid storage response.")
        return {
            **_validated_row(data)[1],
            "status": "ok",
            "changed": data["changed"],
        }


def _view(row):
    window, row = _validated_row(row)
    state = window.state(datetime.now(timezone.utc))
    return {
        "state": state,
        "window": None if state == "off" else {
            "starts_at": row["starts_at"], "ends_at": row["ends_at"]
        },
        "timezone": "Asia/Manila",
        "revision": row["revision"],
    }


def _run(operation):
    store = current_app.extensions.get("icare_maintenance_store")
    try:
        if store is None:
            raise SettingsStoreUnavailable("No store.")
        return operation(store)
    except SettingsStoreForbidden:
        log_settings_audit_security_attempt("unauthorized")
        return _response(error="This request is not authorized.", status=403)
    except SettingsStoreValidationError:
        log_settings_audit_security_attempt("invalid_input")
        return _response(error=_INVALID, status=400)
    except Exception:
        log_settings_audit_security_attempt("storage_failed")
        return _response(error="Settings are unavailable right now.", status=503)


_INVALID = (
    "The maintenance request is invalid. Check that the times are in the "
    "future and no more than 72 hours apart."
)


def _change(action=None):
    """Handle a window change; a None action means the form chooses it."""
    required = {"expected_revision", "mutation_id", "password", CSRF_FIELD}
    optional = frozenset()
    if action is None:
        required |= {"start_now", "ends_at"}
        optional = frozenset({"starts_at"})
    form, error = _request_form(frozenset(required), optional)
    if error is not None:
        return error

    starts_at = ends_at = None
    try:
        if action is None:
            action = {"true": "start_now", "false": "schedule"}.get(
                form["start_now"]
            )
            starts_at, ends_at = parse_window(
                action, form.get("starts_at"), form["ends_at"]
            )
        expected_revision = _parse_revision(form["expected_revision"])
        mutation_id = str(UUID(form["mutation_id"]))
        password = form["password"]
        if not password or len(password) > 1024:
            raise ValueError
    except (SettingsStoreValidationError, ValueError):
        log_settings_audit_security_attempt("invalid_input")
        return _response(error=_INVALID, status=400)

    actor_id = str(current_user.id)
    confirmed, error = _reauthenticate_and_sign_out(
        current_app.extensions.get("icare_auth_provider"), actor_id, password
    )
    if not confirmed:
        return error

    # The submitted values only: a server-assigned start must not change it.
    digest = hashlib.sha256(json.dumps(
        [
            actor_id, "maintenance", action,
            starts_at and starts_at.isoformat(),
            ends_at and ends_at.isoformat(),
            expected_revision,
        ],
        separators=(",", ":"),
    ).encode("utf-8")).hexdigest()

    def apply(store):
        result = store.apply(
            actor_id, action, starts_at, ends_at,
            expected_revision=expected_revision,
            mutation_id=mutation_id,
            request_digest=digest,
        )
        if result.get("status") == "conflict":
            code = result.get("code")
            log_settings_audit_security_attempt(
                "conflicting_mutation_replay"
                if code == "mutation_id_reused" else "stale_revision"
            )
            return _response(
                error=_CONFLICTS.get(code, _CONFLICTS["stale_revision"]),
                status=409,
            )
        current_app.extensions["icare_maintenance"].refresh()
        return _response(data={
            **_view({
                key: result[key]
                for key in ("starts_at", "ends_at", "revision")
            }),
            "changed": result["changed"],
        })

    return _run(apply)


def register_superadmin_maintenance_settings_routes(app):
    @app.get(MAINTENANCE_PATH)
    def superadmin_maintenance_settings_api():
        if request.args:
            log_settings_audit_security_attempt("invalid_input")
            return _response(
                error="The request contains unsupported fields.", status=400
            )
        actor_id = str(current_user.id)
        return _run(lambda store: _response(data=_view(store.get(actor_id))))

    @app.post(MAINTENANCE_PATH)
    def superadmin_maintenance_settings_update_api():
        return _change()

    @app.post(f"{MAINTENANCE_PATH}/cancel")
    def superadmin_maintenance_cancel_api():
        return _change("cancel")
