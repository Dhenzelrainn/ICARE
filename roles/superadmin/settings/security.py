import hashlib
import json
from uuid import UUID

from flask import current_app, request
from flask_login import current_user

from core.session_policy import POLICY_BOUNDS, SecurityPolicy
from .audit_retention import (
    CSRF_FIELD,
    _parse_integer,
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


SECURITY_SETTINGS_PATH = "/api/superadmin/settings/security"


def _validated_policy(data):
    """Return the policy fields, refusing anything outside the approved bounds."""
    if not isinstance(data, dict) or any(
        type(data.get(name)) is not int or not low <= data[name] <= high
        for name, (low, high) in POLICY_BOUNDS.items()
    ) or type(data.get("revision")) is not int:
        raise SettingsStoreUnavailable("Invalid security policy.")
    return {name: data[name] for name in (*POLICY_BOUNDS, "revision")}


class SecurityPolicyStore:
    # Not a SettingsStore registration: that contract requires a preview RPC,
    # which this setting does not have. The apply RPC still audits atomically.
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
        policy = _validated_policy(
            self._rpc("read_security_policy_for_enforcement", {})
        )
        del policy["revision"]
        return SecurityPolicy(**policy)

    def get(self, actor_id):
        return _validated_policy(self._rpc(
            "get_security_policy",
            {"p_actor_id": _normalize_actor_id(actor_id)},
        ))

    def apply(
        self, actor_id, values, *, expected_revision, mutation_id, request_digest
    ):
        data = self._rpc("apply_security_policy", {
            "p_actor_id": _normalize_actor_id(actor_id),
            **{f"p_{name}": value for name, value in values.items()},
            "p_expected_revision": expected_revision,
            "p_mutation_id": mutation_id,
            "p_request_digest": request_digest,
        })
        if data.get("status") == "conflict":
            return data
        if data.get("status") != "ok" or type(data.get("changed")) is not bool:
            raise SettingsStoreUnavailable("Invalid storage response.")
        return {
            **_validated_policy(data),
            "status": "ok",
            "changed": data["changed"],
            "event_id": data.get("event_id"),
        }


def _run(operation):
    store = current_app.extensions.get("icare_security_policy_store")
    try:
        if store is None:
            raise SettingsStoreUnavailable("No store.")
        return operation(store)
    except SettingsStoreForbidden:
        log_settings_audit_security_attempt("unauthorized")
        return _response(error="This request is not authorized.", status=403)
    except SettingsStoreValidationError:
        log_settings_audit_security_attempt("invalid_input")
        return _response(error="The security request is invalid.", status=400)
    except Exception:
        log_settings_audit_security_attempt("storage_failed")
        return _response(
            error="Settings are unavailable right now.", status=503
        )


def register_superadmin_security_settings_routes(app):
    @app.get(SECURITY_SETTINGS_PATH)
    def superadmin_security_settings_api():
        if request.args:
            log_settings_audit_security_attempt("invalid_input")
            return _response(
                error="The request contains unsupported fields.", status=400
            )
        actor_id = str(current_user.id)
        return _run(lambda store: _response(data=store.get(actor_id)))

    @app.post(SECURITY_SETTINGS_PATH)
    def superadmin_security_settings_update_api():
        form, error = _request_form(frozenset({
            *POLICY_BOUNDS,
            "expected_revision",
            "mutation_id",
            "password",
            CSRF_FIELD,
        }))
        if error is not None:
            return error

        try:
            values = {
                name: _parse_integer(form[name], minimum=low, maximum=high)
                for name, (low, high) in POLICY_BOUNDS.items()
            }
            expected_revision = _parse_revision(form["expected_revision"])
            mutation_id = str(UUID(form["mutation_id"]))
            password = form["password"]
            if not password or len(password) > 1024:
                raise ValueError
        except (SettingsStoreValidationError, ValueError):
            log_settings_audit_security_attempt("invalid_input")
            return _response(
                error="The security request is invalid.", status=400
            )

        actor_id = str(current_user.id)
        confirmed, error = _reauthenticate_and_sign_out(
            current_app.extensions.get("icare_auth_provider"),
            actor_id,
            password,
        )
        if not confirmed:
            return error

        digest = hashlib.sha256(json.dumps(
            [actor_id, *values.values(), expected_revision],
            separators=(",", ":"),
        ).encode("utf-8")).hexdigest()

        def apply(store):
            result = store.apply(
                actor_id,
                values,
                expected_revision=expected_revision,
                mutation_id=mutation_id,
                request_digest=digest,
            )
            if result.get("status") == "conflict":
                log_settings_audit_security_attempt(
                    "stale_revision"
                    if result.get("code") == "stale_revision"
                    else "conflicting_mutation_replay"
                )
                return _response(
                    error=(
                        "The security policy changed. Reload it before "
                        "trying again."
                    ),
                    status=409,
                )
            current_app.extensions["icare_security_policy"].refresh()
            return _response(data={
                key: value for key, value in result.items() if key != "status"
            })

        return _run(apply)
