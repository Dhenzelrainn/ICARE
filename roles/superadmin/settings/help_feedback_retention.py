import hashlib
import json
from uuid import UUID

from flask import current_app, request
from flask_login import current_user
from itsdangerous import BadSignature, URLSafeTimedSerializer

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


HELP_FEEDBACK_RETENTION_PATH = "/api/superadmin/settings/retention/help-feedback"
# Approved range for Admin and Teacher reports; the database enforces it too.
MIN_DAYS = 90
MAX_DAYS = 365
PREVIEW_SALT = "help-feedback-retention-preview-v1"
PREVIEW_MAX_AGE_SECONDS = 300
_POLICY_FIELDS = (
    "active_days",
    "pending_days",
    "pending_effective_at",
    "revision",
)
_CHANGED_MESSAGE = (
    "The retention policy or affected reports changed. Preview the change again."
)


def _validated_policy(data):
    pending = data.get("pending_days")
    if (
        any(name not in data for name in _POLICY_FIELDS)
        or type(data["active_days"]) is not int
        or type(data["revision"]) is not int
        or (pending is not None and type(pending) is not int)
        or (pending is None) != (data["pending_effective_at"] is None)
    ):
        raise SettingsStoreUnavailable("Invalid retention policy.")
    return {name: data[name] for name in _POLICY_FIELDS}


class HelpFeedbackRetentionStore:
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

    def get(self, actor_id):
        return _validated_policy(self._rpc(
            "get_help_feedback_retention",
            {"p_actor_id": _normalize_actor_id(actor_id)},
        ))

    def preview(self, actor_id, days):
        claims = self._rpc("preview_help_feedback_retention", {
            "p_actor_id": _normalize_actor_id(actor_id),
            "p_retention_days": days,
        })
        if (
            claims.get("requested_days") != days
            or type(claims.get("revision")) is not int
            or type(claims.get("affected_count")) is not int
            or type(claims.get("current_days")) is not int
            or not isinstance(claims.get("effective_at"), str)
        ):
            raise SettingsStoreUnavailable("Invalid storage preview.")
        return claims

    def apply(
        self, actor_id, days, *, expected_revision, mutation_id,
        request_digest, preview_claims,
    ):
        data = self._rpc("apply_help_feedback_retention", {
            "p_actor_id": _normalize_actor_id(actor_id),
            "p_retention_days": days,
            "p_expected_revision": expected_revision,
            "p_mutation_id": mutation_id,
            "p_request_digest": request_digest,
            "p_preview_claims": preview_claims,
        })
        if data.get("status") == "conflict":
            return data
        if data.get("status") != "ok" or type(data.get("changed")) is not bool:
            raise SettingsStoreUnavailable("Invalid storage response.")
        return {
            **_validated_policy(data),
            "status": "ok",
            "changed": data["changed"],
        }


def _serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt=PREVIEW_SALT)


def _run(operation):
    store = current_app.extensions.get("icare_help_feedback_retention_store")
    try:
        if store is None:
            raise SettingsStoreUnavailable("No store.")
        return operation(store)
    except SettingsStoreForbidden:
        log_settings_audit_security_attempt("unauthorized")
        return _response(error="This request is not authorized.", status=403)
    except SettingsStoreValidationError:
        log_settings_audit_security_attempt("invalid_input")
        return _response(error="The retention request is invalid.", status=400)
    except Exception:
        log_settings_audit_security_attempt("storage_failed")
        return _response(
            error="Settings are unavailable right now.", status=503
        )


def _parse_days(value):
    return _parse_integer(value, minimum=MIN_DAYS, maximum=MAX_DAYS)


def _invalid():
    log_settings_audit_security_attempt("invalid_input")
    return _response(error="The retention request is invalid.", status=400)


def _stale():
    log_settings_audit_security_attempt("preview_expired_or_stale")
    return _response(error=_CHANGED_MESSAGE, status=409)


def register_help_feedback_retention_routes(app):
    @app.get(HELP_FEEDBACK_RETENTION_PATH)
    def superadmin_help_feedback_retention_api():
        if request.args:
            return _invalid()
        actor_id = str(current_user.id)
        return _run(lambda store: _response(data=store.get(actor_id)))

    @app.post(HELP_FEEDBACK_RETENTION_PATH + "/preview")
    def superadmin_help_feedback_retention_preview_api():
        form, error = _request_form(
            frozenset({"retention_days", CSRF_FIELD})
        )
        if error is not None:
            return error
        try:
            days = _parse_days(form["retention_days"])
        except SettingsStoreValidationError:
            return _invalid()
        actor_id = str(current_user.id)

        def preview(store):
            claims = store.preview(actor_id, days)
            return _response(data={
                **{
                    name: claims[name]
                    for name in (
                        "current_days", "requested_days", "affected_count",
                        "effective_at", "revision",
                    )
                },
                "preview_receipt": _serializer().dumps(claims),
            })

        return _run(preview)

    @app.post(HELP_FEEDBACK_RETENTION_PATH)
    def superadmin_help_feedback_retention_update_api():
        form, error = _request_form(frozenset({
            "retention_days",
            "expected_revision",
            "mutation_id",
            "preview_receipt",
            "password",
            CSRF_FIELD,
        }))
        if error is not None:
            return error
        try:
            days = _parse_days(form["retention_days"])
            expected_revision = _parse_revision(form["expected_revision"])
            mutation_id = str(UUID(form["mutation_id"]))
            password = form["password"]
            receipt = form["preview_receipt"]
            if not password or len(password) > 1024 or len(receipt) > 4096:
                raise ValueError
        except (SettingsStoreValidationError, ValueError):
            return _invalid()

        actor_id = str(current_user.id)
        try:
            claims = _serializer().loads(
                receipt, max_age=PREVIEW_MAX_AGE_SECONDS
            )
        except BadSignature:
            return _stale()
        if (
            not isinstance(claims, dict)
            or claims.get("actor_id") != actor_id
            or claims.get("dataset") != "help_feedback"
            or claims.get("requested_days") != days
            or claims.get("revision") != expected_revision
        ):
            return _stale()

        confirmed, error = _reauthenticate_and_sign_out(
            current_app.extensions.get("icare_auth_provider"),
            actor_id,
            password,
        )
        if not confirmed:
            return error

        digest = hashlib.sha256(json.dumps(
            [actor_id, days, expected_revision, receipt],
            separators=(",", ":"),
        ).encode("utf-8")).hexdigest()

        def apply(store):
            result = store.apply(
                actor_id,
                days,
                expected_revision=expected_revision,
                mutation_id=mutation_id,
                request_digest=digest,
                preview_claims=claims,
            )
            if result.get("status") == "conflict":
                if result.get("code") == "mutation_id_reused":
                    log_settings_audit_security_attempt(
                        "conflicting_mutation_replay"
                    )
                    return _response(error=_CHANGED_MESSAGE, status=409)
                return _stale()
            return _response(data={
                key: value for key, value in result.items() if key != "status"
            })

        return _run(apply)
