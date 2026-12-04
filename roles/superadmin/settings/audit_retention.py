import hashlib
import json
import re
from datetime import datetime, timedelta
from uuid import UUID

from flask import current_app, request
from flask_login import current_user
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from core.auth import (
    AuthenticationRejected,
    validate_csrf_token,
)
from core.login_attempts import LOCKED_MESSAGE, LoginAttemptsUnavailable
from .store import (
    SettingRegistration,
    SettingsStore,
    SettingsStoreForbidden as SettingsAuditForbidden,
    SettingsStoreUnavailable as SettingsAuditUnavailable,
    SettingsStoreValidationError as SettingsAuditValidationError,
    _client,
    _normalize_actor_id,
)
from core.api_response import api_response as _response


MAX_FORM_BODY_BYTES = 8 * 1024
CSRF_FIELD = "csrf_token"
PREVIEW_SALT = "settings-audit-retention-preview-v1"
RETENTION_MIN_DAYS = 180
RETENTION_MAX_DAYS = 1095
_INTEGER_PATTERN = re.compile(r"^[0-9]+$")
_MAX_POSTGRES_BIGINT = 9_223_372_036_854_775_807
_SECURITY_CODES = frozenset({
    "unauthorized",
    "csrf_invalid",
    "invalid_input",
    "reauthentication_failed",
    "reauthenticated_actor_mismatch",
    "reauth_session_signout_failed",
    "preview_expired_or_stale",
    "stale_revision",
    "conflicting_mutation_replay",
    "storage_failed",
})


def _validate_retention_setting_value(value):
    if (
        type(value) is not int
        or value < RETENTION_MIN_DAYS
        or value > RETENTION_MAX_DAYS
    ):
        raise SettingsAuditValidationError(
            "The retention request is invalid."
        )
    return value


def _validate_retention_policy(policy):
    fields = {
        "active_days",
        "pending_days",
        "pending_effective_at",
        "revision",
    }
    if not isinstance(policy, dict) or set(policy) != fields:
        raise ValueError("invalid retention policy shape")

    active_days = policy["active_days"]
    pending_days = policy["pending_days"]
    revision = policy["revision"]
    pending_effective_at = policy["pending_effective_at"]
    if (
        type(active_days) is not int
        or not RETENTION_MIN_DAYS <= active_days <= RETENTION_MAX_DAYS
        or (
            pending_days is not None
            and (
                type(pending_days) is not int
                or not RETENTION_MIN_DAYS <= pending_days <= RETENTION_MAX_DAYS
            )
        )
        or type(revision) is not int
        or revision < 0
        or revision > _MAX_POSTGRES_BIGINT
    ):
        raise ValueError("invalid retention policy value")

    if pending_days is None:
        if pending_effective_at is not None:
            raise ValueError("incomplete pending retention policy")
    else:
        if not isinstance(pending_effective_at, str):
            raise ValueError("incomplete pending retention policy")
        try:
            parsed_time = datetime.fromisoformat(pending_effective_at)
        except ValueError:
            raise ValueError("invalid pending retention timestamp") from None
        if parsed_time.utcoffset() != timedelta(0):
            raise ValueError("pending retention timestamp must be UTC-aware")

    return policy


def _validate_retention_mutation_response(response):
    if not isinstance(response, dict):
        raise ValueError("invalid retention mutation response")

    if response.get("status") == "conflict":
        if (
            set(response) != {"status", "code"}
            or response["code"] not in {
                "stale_revision",
                "mutation_id_reused",
                "stale_preview",
            }
        ):
            raise ValueError("invalid retention conflict response")
        return response

    expected_fields = {
        "status",
        "changed",
        "active_days",
        "pending_days",
        "pending_effective_at",
        "revision",
        "event_id",
    }
    if (
        response.get("status") != "ok"
        or set(response) != expected_fields
        or type(response["changed"]) is not bool
    ):
        raise ValueError("invalid retention success response")

    _validate_retention_policy({
        "active_days": response["active_days"],
        "pending_days": response["pending_days"],
        "pending_effective_at": response["pending_effective_at"],
        "revision": response["revision"],
    })

    event_id = response["event_id"]
    if response["changed"]:
        if not isinstance(event_id, str) or str(UUID(event_id)) != event_id:
            raise ValueError("a changed policy needs its committed event ID")
    elif event_id is not None:
        raise ValueError("a no-op cannot have an event ID")
    return response


def _retention_read_arguments(actor_id):
    return {"p_actor_id": actor_id}


def _retention_preview_arguments(actor_id, retention_days):
    return {
        "p_actor_id": actor_id,
        "p_retention_days": retention_days,
    }


def _retention_apply_arguments(actor_id, retention_days, context):
    return {
        "p_actor_id": actor_id,
        "p_retention_days": retention_days,
        "p_expected_revision": context["expected_revision"],
        "p_mutation_id": context["mutation_id"],
        "p_request_digest": context["request_digest"],
        "p_preview_claims": context["preview_claims"],
    }


AUDIT_RETENTION_SETTING = SettingRegistration(
    key="settings_audit.retention_days",
    read_rpc="get_settings_audit_retention",
    preview_rpc="preview_settings_audit_retention",
    apply_rpc="apply_settings_audit_retention",
    validate_value=_validate_retention_setting_value,
    read_arguments=_retention_read_arguments,
    preview_arguments=_retention_preview_arguments,
    apply_arguments=_retention_apply_arguments,
    validate_read_response=_validate_retention_policy,
    validate_apply_response=_validate_retention_mutation_response,
)


SECURITY_POLICY_KEY = "security.session_policy"
# Settings whose list summary does not depend on the stored values.
_FIXED_SUMMARIES = {
    SECURITY_POLICY_KEY: "Security policy updated.",
    "operations.maintenance_window": "Maintenance window updated.",
    "operations.privacy_notice": "Privacy Notice updated.",
    "retention.help_feedback": "Help & Feedback retention updated.",
}
_SETTING_LABELS = {
    AUDIT_RETENTION_SETTING.key: "Audit event retention",
    SECURITY_POLICY_KEY: "Session and sign-in policy",
    "operations.maintenance_window": "Maintenance mode",
    "operations.privacy_notice": "Privacy Notice",
    "retention.help_feedback": "Help & Feedback retention",
}


def _retention_summary(after_value):
    if not isinstance(after_value, dict):
        raise SettingsAuditUnavailable(
            "Settings audit storage returned an invalid event."
        )
    pending_days = after_value.get("pending_days")
    if type(pending_days) is int:
        return f"Audit event retention will change to {pending_days} days."
    active_days = after_value.get("active_days")
    if type(active_days) is not int:
        raise SettingsAuditUnavailable(
            "Settings audit storage returned an invalid event."
        )
    return f"Audit event retention changed to {active_days} days."


class SettingsAuditStore:
    def __init__(self, settings, client_factory=None):
        self._settings = settings
        self._client_factory = client_factory or _client
        self._settings_store = SettingsStore(
            settings,
            (AUDIT_RETENTION_SETTING,),
            client_factory=self._client_factory,
        )

    def _rpc(self, name, arguments, *, expected=dict, allow_none=False):
        try:
            response = self._client_factory(self._settings).rpc(
                name,
                arguments,
            ).execute()
        except Exception as exc:
            if getattr(exc, "code", None) == "42501":
                raise SettingsAuditForbidden(
                    "The authenticated actor is not authorized."
                ) from None
            if getattr(exc, "code", None) == "22023":
                raise SettingsAuditValidationError(
                    "The retention request is invalid."
                ) from None
            raise SettingsAuditUnavailable(
                "Settings audit storage is unavailable."
            ) from None

        data = getattr(response, "data", None)
        if allow_none and data is None:
            return None
        if not isinstance(data, expected):
            raise SettingsAuditUnavailable(
                "Settings audit storage returned an invalid response."
            )
        return data

    def get_policy(self, actor_id):
        return self._settings_store.get(
            AUDIT_RETENTION_SETTING.key,
            actor_id,
        )

    def preview(self, actor_id, retention_days):
        return self._settings_store.preview(
            AUDIT_RETENTION_SETTING.key,
            actor_id,
            retention_days,
        )

    def list_events_page(self, actor_id, cursor, limit):
        cursor_values = cursor or {}
        rows = self._rpc(
            "list_settings_audit_events",
            {
                "p_actor_id": _normalize_actor_id(actor_id),
                "p_cursor_at": cursor_values.get("occurred_at"),
                "p_cursor_source": cursor_values.get("source"),
                "p_cursor_id": cursor_values.get("id"),
                "p_limit": limit,
            },
            expected=list,
        )
        events = []
        for row in rows:
            summary = _FIXED_SUMMARIES.get(row.get("setting_key"))
            if summary is None:
                summary = _retention_summary(row.get("after_value"))
            events.append({
                "id": str(row["id"]),
                "source": "settings",
                "kind": "settings.changed",
                "occurred_at": row["occurred_at"],
                "actor_name": row["actor_name"],
                "actor_role": row["actor_role"],
                "setting_key": row["setting_key"],
                "summary": summary,
                "can_revoke": False,
            })
        return events

    def event_details(self, actor_id, event_id):
        details = self._rpc(
            "get_settings_audit_event",
            {
                "p_actor_id": _normalize_actor_id(actor_id),
                "p_event_id": str(UUID(str(event_id))),
            },
            allow_none=True,
        )
        if details is None:
            return None
        if not isinstance(details, dict):
            raise SettingsAuditUnavailable(
                "Settings audit storage returned invalid details."
            )
        label = _SETTING_LABELS.get(
            details.get("setting_key", AUDIT_RETENTION_SETTING.key)
        )
        if label is None:
            raise SettingsAuditUnavailable(
                "Settings audit storage returned invalid details."
            )
        return {**details, "setting_label": label}

    def apply(
        self,
        actor_id,
        *,
        retention_days,
        expected_revision,
        mutation_id,
        request_digest,
        preview_claims,
    ):
        return self._settings_store.apply(
            AUDIT_RETENTION_SETTING.key,
            actor_id,
            retention_days,
            context={
                "expected_revision": expected_revision,
                "mutation_id": mutation_id,
                "request_digest": request_digest,
                "preview_claims": preview_claims,
            },
        )


def log_settings_audit_security_attempt(code):
    safe_code = code if code in _SECURITY_CODES else "storage_failed"
    current_app.logger.warning(
        "settings_audit_security_attempt code=%s",
        safe_code,
    )


def is_settings_audit_api_path(path):
    return (
        path == "/api/superadmin/settings/audit-retention"
        or path == "/api/superadmin/settings/audit-retention/preview"
        or path == "/api/superadmin/settings/security"
        or path.startswith("/api/superadmin/settings/retention/")
        or path == "/api/superadmin/settings/maintenance"
        or path == "/api/superadmin/settings/maintenance/cancel"
        or path == "/api/superadmin/settings/privacy-notice"
        or path.startswith("/api/superadmin/settings/privacy-notice/")
        or path == "/api/superadmin/activity"
        or path.startswith("/api/superadmin/activity/")
    )


def _parse_integer(value, *, minimum, maximum):
    if type(value) is int:
        parsed = value
    elif isinstance(value, str) and _INTEGER_PATTERN.fullmatch(value):
        parsed = int(value)
    else:
        raise SettingsAuditValidationError("Enter a whole number.")

    if parsed < minimum or parsed > maximum:
        raise SettingsAuditValidationError("The whole number is out of range.")
    return parsed


def _parse_retention_days(value):
    return _parse_integer(
        value,
        minimum=RETENTION_MIN_DAYS,
        maximum=RETENTION_MAX_DAYS,
    )


def _parse_revision(value):
    return _parse_integer(
        value,
        minimum=0,
        maximum=_MAX_POSTGRES_BIGINT,
    )


def _request_form(
    required_fields, optional_fields=frozenset(), max_bytes=MAX_FORM_BODY_BYTES
):
    request.max_content_length = max_bytes
    if request.args or request.mimetype != "application/x-www-form-urlencoded":
        log_settings_audit_security_attempt("invalid_input")
        return None, _response(
            error="The request contains unsupported or missing fields.",
            status=400,
        )

    try:
        form = request.form
        validate_csrf_token()
        names = set(form.keys())
        if (
            not required_fields <= names
            or names - required_fields - optional_fields
            or any(len(form.getlist(name)) != 1 for name in names)
        ):
            log_settings_audit_security_attempt("invalid_input")
            return None, _response(
                error="The request contains unsupported or missing fields.",
                status=400,
            )
    except RequestEntityTooLarge:
        log_settings_audit_security_attempt("invalid_input")
        return None, _response(
            error="The request is too large.",
            status=413,
        )
    except BadRequest:
        log_settings_audit_security_attempt("csrf_invalid")
        return None, _response(
            error="Invalid or missing CSRF token.",
            status=400,
        )

    return {name: form[name] for name in names}, None


def _serializer():
    return URLSafeTimedSerializer(
        current_app.secret_key,
        salt=PREVIEW_SALT,
    )


def _make_request_digest(actor_id, retention_days, expected_revision, receipt):
    payload = json.dumps(
        [actor_id, retention_days, expected_revision, receipt or ""],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _load_preview_receipt(receipt, actor_id, retention_days, revision):
    if not receipt:
        return None, None
    if len(receipt) > 4096:
        return None, _response(
            error="The impact preview is no longer current.",
            status=409,
        )
    try:
        claims = _serializer().loads(receipt, max_age=300)
    except (BadSignature, SignatureExpired):
        log_settings_audit_security_attempt("preview_expired_or_stale")
        return None, _response(
            error="The impact preview is no longer current.",
            status=409,
        )

    if (
        not isinstance(claims, dict)
        or claims.get("actor_id") != actor_id
        or type(claims.get("requested_days")) is not int
        or claims.get("requested_days") != retention_days
        or type(claims.get("revision")) is not int
        or claims.get("revision") != revision
    ):
        log_settings_audit_security_attempt("preview_expired_or_stale")
        return None, _response(
            error="The impact preview is no longer current.",
            status=409,
        )
    return claims, None


def _run_store(operation):
    store = current_app.extensions.get("icare_settings_audit_store")
    if store is None:
        log_settings_audit_security_attempt("storage_failed")
        return _response(
            error="Settings are unavailable right now.",
            status=503,
        )

    try:
        return operation(store)
    except SettingsAuditForbidden:
        log_settings_audit_security_attempt("unauthorized")
        return _response(error="This request is not authorized.", status=403)
    except SettingsAuditValidationError:
        log_settings_audit_security_attempt("invalid_input")
        return _response(error="The retention request is invalid.", status=400)
    except SettingsAuditUnavailable:
        log_settings_audit_security_attempt("storage_failed")
        return _response(
            error="Settings are unavailable right now.",
            status=503,
        )
    except Exception:
        log_settings_audit_security_attempt("storage_failed")
        return _response(
            error="Settings are unavailable right now.",
            status=503,
        )


def _reauthenticate_and_sign_out(provider, actor_id, password):
    if provider is None:
        log_settings_audit_security_attempt("reauthentication_failed")
        return False, _response(
            error="Password confirmation is unavailable.",
            status=503,
        )
    attempts = current_app.extensions["icare_login_attempts"]
    policy = current_app.extensions["icare_security_policy"].current()
    locked_response = False, _response(error=LOCKED_MESSAGE, status=429)
    try:
        if attempts.is_locked(current_user.username):
            log_settings_audit_security_attempt("reauthentication_failed")
            return locked_response
        try:
            result = provider.authenticate_credentials(
                current_user.username,
                password,
            )
        except AuthenticationRejected:
            log_settings_audit_security_attempt("reauthentication_failed")
            if attempts.record_failure(
                current_user.username,
                policy.max_failed_attempts,
                policy.lockout_minutes * 60,
            ):
                return locked_response
            return False, _response(
                error="Password confirmation failed.",
                status=403,
            )
    except Exception:
        log_settings_audit_security_attempt("reauthentication_failed")
        return False, _response(
            error="Password confirmation is unavailable.",
            status=503,
        )

    try:
        attempts.clear(current_user.username)
    except LoginAttemptsUnavailable:
        # The password was right; a stale failure count must not block this.
        current_app.logger.warning("Could not clear failed sign-in attempts")

    actor_matches = result.user.id == actor_id
    try:
        provider.sign_out_local(
            result.tokens.access_token,
            result.tokens.refresh_token,
        )
    except Exception:
        log_settings_audit_security_attempt(
            "reauth_session_signout_failed"
        )
        return False, _response(
            error="Password confirmation could not be completed.",
            status=503,
        )

    if not actor_matches:
        log_settings_audit_security_attempt(
            "reauthenticated_actor_mismatch"
        )
        return False, _response(
            error="Password confirmation failed.",
            status=403,
        )
    return True, None


def register_settings_audit_routes(app):
    @app.get("/api/superadmin/activity/settings/<uuid:event_id>")
    def superadmin_settings_audit_event_details_api(event_id):
        actor_id = str(current_user.id)

        def view(store):
            details = store.event_details(actor_id, str(event_id))
            if details is None:
                return _response(
                    error="Activity details are no longer available.",
                    status=404,
                )
            return _response(data=details)

        return _run_store(view)

    @app.get("/api/superadmin/settings/audit-retention")
    def superadmin_audit_retention_api():
        if request.args:
            log_settings_audit_security_attempt("invalid_input")
            return _response(
                error="The request contains unsupported fields.",
                status=400,
            )
        actor_id = str(current_user.id)
        return _run_store(
            lambda store: _response(data=store.get_policy(actor_id))
        )

    @app.post("/api/superadmin/settings/audit-retention/preview")
    def superadmin_audit_retention_preview_api():
        values, error = _request_form(
            frozenset({"retention_days", CSRF_FIELD})
        )
        if error is not None:
            return error

        try:
            retention_days = _parse_retention_days(values["retention_days"])
        except SettingsAuditValidationError:
            log_settings_audit_security_attempt("invalid_input")
            return _response(
                error="Enter a whole number from 180 through 1,095.",
                status=400,
            )

        actor_id = str(current_user.id)

        def preview(store):
            claims = store.preview(actor_id, retention_days)
            required = {
                "actor_id",
                "current_days",
                "requested_days",
                "baseline_days",
                "affected_count",
                "held_count",
                "affected_digest",
                "held_digest",
                "effective_at",
                "cutoff_at",
                "revision",
                "previewed_at",
            }
            if not isinstance(claims, dict) or not required <= set(claims):
                raise SettingsAuditUnavailable(
                    "Settings audit storage returned an invalid preview."
                )
            if (
                claims["actor_id"] != actor_id
                or claims["requested_days"] != retention_days
                or type(claims["revision"]) is not int
                or type(claims["affected_count"]) is not int
                or type(claims["held_count"]) is not int
            ):
                raise SettingsAuditUnavailable(
                    "Settings audit storage returned an invalid preview."
                )
            receipt = _serializer().dumps(claims)
            return _response(data={
                "current_days": claims["current_days"],
                "requested_days": claims["requested_days"],
                "affected_count": claims["affected_count"],
                "held_count": claims["held_count"],
                "effective_at": claims["effective_at"],
                "cutoff_at": claims["cutoff_at"],
                "revision": claims["revision"],
                "previewed_at": claims["previewed_at"],
                "preview_receipt": receipt,
            })

        return _run_store(preview)

    @app.post("/api/superadmin/settings/audit-retention")
    def superadmin_audit_retention_update_api():
        required = frozenset({
            "retention_days",
            "password",
            "expected_revision",
            "mutation_id",
            CSRF_FIELD,
        })
        values, error = _request_form(
            required,
            optional_fields=frozenset({"preview_receipt"}),
        )
        if error is not None:
            return error

        try:
            retention_days = _parse_retention_days(values["retention_days"])
            expected_revision = _parse_revision(values["expected_revision"])
            mutation_id = str(UUID(values["mutation_id"]))
        except (SettingsAuditValidationError, TypeError, ValueError):
            log_settings_audit_security_attempt("invalid_input")
            return _response(
                error="The retention request is invalid.",
                status=400,
            )

        password = values["password"]
        if not password or len(password) > 1024:
            log_settings_audit_security_attempt("invalid_input")
            return _response(
                error="The retention request is invalid.",
                status=400,
            )

        actor_id = str(current_user.id)
        receipt = values.get("preview_receipt", "")
        claims, error = _load_preview_receipt(
            receipt,
            actor_id,
            retention_days,
            expected_revision,
        )
        if error is not None:
            return error

        provider = current_app.extensions.get("icare_auth_provider")
        reauthenticated, error = _reauthenticate_and_sign_out(
            provider,
            actor_id,
            password,
        )
        if not reauthenticated:
            return error

        request_digest = _make_request_digest(
            actor_id,
            retention_days,
            expected_revision,
            receipt,
        )

        def apply(store):
            result = store.apply(
                actor_id,
                retention_days=retention_days,
                expected_revision=expected_revision,
                mutation_id=mutation_id,
                request_digest=request_digest,
                preview_claims=claims,
            )
            if result.get("status") == "conflict":
                code = result.get("code")
                if code == "stale_revision":
                    log_settings_audit_security_attempt("stale_revision")
                elif code == "mutation_id_reused":
                    log_settings_audit_security_attempt(
                        "conflicting_mutation_replay"
                    )
                else:
                    log_settings_audit_security_attempt(
                        "preview_expired_or_stale"
                    )
                return _response(
                    error=(
                        "The retention policy changed. Refresh the policy "
                        "and preview before trying again."
                    ),
                    status=409,
                )
            if result.get("status") != "ok":
                raise SettingsAuditUnavailable(
                    "Settings audit storage returned an invalid mutation."
                )
            return _response(data={
                "changed": result.get("changed") is True,
                "active_days": result.get("active_days"),
                "pending_days": result.get("pending_days"),
                "pending_effective_at": result.get("pending_effective_at"),
                "revision": result.get("revision"),
                "event_id": result.get("event_id"),
            })

        return _run_store(apply)
