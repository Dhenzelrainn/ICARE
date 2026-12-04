import json
from uuid import UUID

from flask import current_app, jsonify, request
from flask_login import current_user
from supabase import ClientOptions, create_client
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from core.auth import validate_csrf_token


NOTIFICATION_EVENT_KEY = "settings_audit_retention_changed"
PREFERENCE_PATH = "/api/superadmin/settings/notifications"
CSRF_HEADER = "X-CSRF-Token"
MAX_JSON_BODY_BYTES = 4 * 1024


class NotificationPreferenceStoreUnavailable(RuntimeError):
    pass


class NotificationPreferenceStoreForbidden(RuntimeError):
    pass


class NotificationPreferenceStoreValidationError(RuntimeError):
    pass


def _client(settings):
    options = ClientOptions(
        auto_refresh_token=False,
        persist_session=False,
        postgrest_client_timeout=5,
    )
    options.headers["Authorization"] = (
        f"Bearer {settings.supabase_auth_admin_jwt}"
    )
    return create_client(
        settings.supabase_url,
        settings.supabase_secret_key,
        options=options,
    )


def _normalize_actor_id(actor_id):
    try:
        return str(UUID(str(actor_id)))
    except (TypeError, ValueError, AttributeError):
        raise NotificationPreferenceStoreUnavailable(
            "The authenticated profile is unavailable."
        ) from None


class SuperAdminNotificationPreferenceStore:
    def __init__(self, settings, client_factory=None):
        self._settings = settings
        self._client_factory = client_factory or _client

    def _rpc(self, name, arguments):
        try:
            response = self._client_factory(self._settings).rpc(
                name,
                arguments,
            ).execute()
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code == "42501":
                raise NotificationPreferenceStoreForbidden(
                    "The authenticated actor is not authorized."
                ) from None
            if code == "22023":
                raise NotificationPreferenceStoreValidationError(
                    "The notification preference is invalid."
                ) from None
            raise NotificationPreferenceStoreUnavailable(
                "Notification settings storage is unavailable."
            ) from None

        data = getattr(response, "data", None)
        if not isinstance(data, dict):
            raise NotificationPreferenceStoreUnavailable(
                "Notification settings storage returned an invalid response."
            )
        return data

    def get(self, actor_id):
        data = self._rpc(
            "get_superadmin_notification_preference",
            {
                "p_actor_id": _normalize_actor_id(actor_id),
                "p_event_key": NOTIFICATION_EVENT_KEY,
            },
        )
        if set(data) != {"enabled"} or type(data["enabled"]) is not bool:
            raise NotificationPreferenceStoreUnavailable(
                "Notification settings storage returned an invalid preference."
            )
        return {"enabled": data["enabled"]}

    def set(self, actor_id, enabled):
        if type(enabled) is not bool:
            raise NotificationPreferenceStoreValidationError(
                "The notification preference is invalid."
            )

        data = self._rpc(
            "set_superadmin_notification_preference",
            {
                "p_actor_id": _normalize_actor_id(actor_id),
                "p_event_key": NOTIFICATION_EVENT_KEY,
                "p_enabled": enabled,
            },
        )
        if (
            set(data) != {"enabled", "changed"}
            or type(data["enabled"]) is not bool
            or type(data["changed"]) is not bool
            or data["enabled"] is not enabled
        ):
            raise NotificationPreferenceStoreUnavailable(
                "Notification settings storage returned an invalid preference."
            )
        return {"enabled": data["enabled"]}


def _response(*, data=None, error=None, status=200):
    response = jsonify({"error": error} if error else {"data": data})
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def _is_notification_settings_api_path(path):
    return path == PREFERENCE_PATH


def _json_object_without_duplicate_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON field")
        value[key] = item
    return value


def _parse_patch_body():
    request.max_content_length = MAX_JSON_BODY_BYTES
    if request.args or request.mimetype != "application/json":
        return None, _response(
            error="The request contains unsupported or missing fields.",
            status=400,
        )

    try:
        payload = json.loads(
            request.get_data(cache=False),
            object_pairs_hook=_json_object_without_duplicate_keys,
        )
    except RequestEntityTooLarge:
        return None, _response(
            error="The preference request is too large.",
            status=413,
        )
    except (BadRequest, ValueError, UnicodeDecodeError, RecursionError):
        return None, _response(
            error="The request contains unsupported or missing fields.",
            status=400,
        )

    if not isinstance(payload, dict):
        return None, _response(
            error="The request contains unsupported or missing fields.",
            status=400,
        )

    submitted_tokens = request.headers.getlist(CSRF_HEADER)
    submitted_token = (
        submitted_tokens[0]
        if len(submitted_tokens) == 1
        else ""
    )
    try:
        validate_csrf_token(submitted_token=submitted_token)
    except BadRequest:
        return None, _response(
            error="Invalid or missing CSRF token.",
            status=400,
        )

    if set(payload) != {"event_key", "enabled"}:
        return None, _response(
            error="The preference request is invalid.",
            status=400,
        )
    if (
        payload["event_key"] != NOTIFICATION_EVENT_KEY
        or type(payload["enabled"]) is not bool
    ):
        return None, _response(
            error="The preference request is invalid.",
            status=400,
        )

    return payload, None


def _run_store(operation):
    store = current_app.extensions.get(
        "icare_superadmin_notification_preference_store"
    )
    if store is None:
        current_app.logger.warning(
            "Super Admin notification preference storage is unavailable"
        )
        return _response(
            error="Notification settings are unavailable right now.",
            status=503,
        )

    try:
        return operation(store)
    except NotificationPreferenceStoreForbidden:
        return _response(
            error="This request is not authorized.",
            status=403,
        )
    except NotificationPreferenceStoreValidationError:
        return _response(
            error="The preference request is invalid.",
            status=400,
        )
    except NotificationPreferenceStoreUnavailable:
        current_app.logger.warning(
            "Super Admin notification preference storage is unavailable"
        )
    except Exception:
        current_app.logger.warning(
            "Super Admin notification preference request could not be completed"
        )

    return _response(
        error="Notification settings are unavailable right now.",
        status=503,
    )


def _preference_response(preference):
    if (
        not isinstance(preference, dict)
        or set(preference) != {"enabled"}
        or type(preference["enabled"]) is not bool
    ):
        raise NotificationPreferenceStoreUnavailable(
            "Notification settings storage returned an invalid preference."
        )
    return _response(data={
        NOTIFICATION_EVENT_KEY: {"enabled": preference["enabled"]},
    })


def register_superadmin_notification_settings_routes(app):
    @app.after_request
    def disable_notification_settings_caching(response):
        if _is_notification_settings_api_path(request.path):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get(PREFERENCE_PATH)
    def superadmin_notification_preference_api():
        if request.args:
            return _response(
                error="The request contains unsupported fields.",
                status=400,
            )

        actor_id = str(current_user.id)
        return _run_store(
            lambda store: _preference_response(store.get(actor_id))
        )

    @app.patch(PREFERENCE_PATH)
    def superadmin_notification_preference_update_api():
        payload, error = _parse_patch_body()
        if error is not None:
            return error

        actor_id = str(current_user.id)
        return _run_store(
            lambda store: _preference_response(
                store.set(actor_id, payload["enabled"])
            )
        )
