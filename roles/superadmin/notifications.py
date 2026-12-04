import json
import re
from datetime import datetime, timedelta
from uuid import UUID

from flask import current_app, jsonify, request
from flask_login import current_user
from supabase import ClientOptions, create_client
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from core.auth import validate_csrf_token


NOTIFICATIONS_PATH = "/api/superadmin/notifications"
NOTIFICATION_EVENT_KEY = "settings_audit_retention_changed"
CSRF_HEADER = "X-CSRF-Token"
MAX_JSON_BODY_BYTES = 4 * 1024
MAX_CURSOR_LENGTH = 512
_CURSOR_PATTERN = re.compile(r"^v1\.[A-Za-z0-9_-]+$")
_UUID_PATTERN = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_NOTIFICATION_FIELDS = frozenset({
    "id",
    "event_key",
    "summary",
    "created_at",
    "effective_at",
    "read_at",
})


class NotificationStoreUnavailable(RuntimeError):
    pass


class NotificationStoreForbidden(RuntimeError):
    pass


class NotificationStoreValidationError(RuntimeError):
    pass


class NotificationStoreNotFound(RuntimeError):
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


def _normalize_uuid(value, *, unavailable=False):
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError, AttributeError):
        error_type = (
            NotificationStoreUnavailable
            if unavailable
            else NotificationStoreValidationError
        )
        raise error_type("The notification identifier is invalid.") from None


def _validate_timestamp(value, *, nullable=False):
    if value is None and nullable:
        return
    if not isinstance(value, str):
        raise ValueError("invalid notification timestamp")
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("invalid notification timestamp") from None
    if timestamp.utcoffset() != timedelta(0):
        raise ValueError("notification timestamp must be UTC")


class SuperAdminNotificationsStore:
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
                raise NotificationStoreForbidden(
                    "The authenticated actor is not authorized."
                ) from None
            if code == "22023":
                raise NotificationStoreValidationError(
                    "The notification request is invalid."
                ) from None
            if code == "P0002":
                raise NotificationStoreNotFound(
                    "Notification not found."
                ) from None
            raise NotificationStoreUnavailable(
                "Notification storage is unavailable."
            ) from None

        data = getattr(response, "data", None)
        if not isinstance(data, dict):
            raise NotificationStoreUnavailable(
                "Notification storage returned an invalid response."
            )
        return data

    @staticmethod
    def _validate_page(data):
        if set(data) != {"items", "next_cursor", "unread_count"}:
            raise ValueError("invalid notification page shape")

        items = data["items"]
        unread_count = data["unread_count"]
        next_cursor = data["next_cursor"]
        if (
            not isinstance(items, list)
            or len(items) > 20
            or type(unread_count) is not int
            or unread_count < 0
            or (
                next_cursor is not None
                and (
                    not isinstance(next_cursor, str)
                    or len(next_cursor) > MAX_CURSOR_LENGTH
                    or not _CURSOR_PATTERN.fullmatch(next_cursor)
                )
            )
        ):
            raise ValueError("invalid notification page values")

        for item in items:
            if not isinstance(item, dict) or set(item) != _NOTIFICATION_FIELDS:
                raise ValueError("invalid notification item shape")
            if (
                not isinstance(item["id"], str)
                or _normalize_uuid(item["id"]) != item["id"]
                or item["event_key"] != NOTIFICATION_EVENT_KEY
                or not isinstance(item["summary"], str)
                or not item["summary"]
            ):
                raise ValueError("invalid notification item values")
            _validate_timestamp(item["created_at"])
            _validate_timestamp(item["effective_at"], nullable=True)
            _validate_timestamp(item["read_at"], nullable=True)

        return data

    def list(self, actor_id, cursor):
        normalized_actor_id = _normalize_uuid(actor_id, unavailable=True)
        if cursor is not None and (
            not isinstance(cursor, str)
            or len(cursor) > MAX_CURSOR_LENGTH
            or not _CURSOR_PATTERN.fullmatch(cursor)
        ):
            raise NotificationStoreValidationError(
                "The notification cursor is invalid."
            )

        data = self._rpc(
            "list_superadmin_notifications",
            {
                "p_actor_id": normalized_actor_id,
                "p_cursor": cursor,
            },
        )
        try:
            return self._validate_page(data)
        except Exception:
            raise NotificationStoreUnavailable(
                "Notification storage returned an invalid page."
            ) from None

    def mark_read(self, actor_id, notification_id):
        normalized_actor_id = _normalize_uuid(actor_id, unavailable=True)
        normalized_notification_id = _normalize_uuid(notification_id)
        data = self._rpc(
            "mark_superadmin_notification_read",
            {
                "p_actor_id": normalized_actor_id,
                "p_notification_id": normalized_notification_id,
            },
        )
        if (
            set(data) != {"id", "read_at"}
            or data["id"] != normalized_notification_id
        ):
            raise NotificationStoreUnavailable(
                "Notification storage returned an invalid read response."
            )
        try:
            _validate_timestamp(data["read_at"])
        except (TypeError, ValueError):
            raise NotificationStoreUnavailable(
                "Notification storage returned an invalid read timestamp."
            ) from None
        return {
            "id": normalized_notification_id,
            "read_at": data["read_at"],
        }


def _response(*, data=None, error=None, status=200):
    response = jsonify({"error": error} if error else {"data": data})
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def _is_notifications_api_path(path):
    return path == NOTIFICATIONS_PATH or path.startswith(
        f"{NOTIFICATIONS_PATH}/"
    )


def _json_object_without_duplicate_keys(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON field")
        value[key] = item
    return value


def _parse_mark_read_body():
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
            error="The notification request is too large.",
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

    if set(payload) != {"read"} or type(payload["read"]) is not bool or not payload["read"]:
        return None, _response(
            error="The notification request is invalid.",
            status=400,
        )

    return payload, None


def _run_store(operation):
    store = current_app.extensions.get("icare_superadmin_notifications_store")
    if store is None:
        current_app.logger.warning(
            "Super Admin notification storage is unavailable"
        )
        return _response(
            error="Notifications are unavailable right now.",
            status=503,
        )

    try:
        return operation(store)
    except NotificationStoreNotFound:
        return _response(error="Notification not found.", status=404)
    except NotificationStoreForbidden:
        return _response(
            error="This request is not authorized.",
            status=403,
        )
    except NotificationStoreValidationError:
        return _response(
            error="The notification request is invalid.",
            status=400,
        )
    except NotificationStoreUnavailable:
        current_app.logger.warning(
            "Super Admin notification storage is unavailable"
        )
    except Exception:
        current_app.logger.warning(
            "Super Admin notification request could not be completed"
        )

    return _response(
        error="Notifications are unavailable right now.",
        status=503,
    )


def _mark_read_response(store, actor_id, notification_id):
    result = store.mark_read(actor_id, notification_id)
    if result is None:
        raise NotificationStoreNotFound("Notification not found.")
    if (
        not isinstance(result, dict)
        or set(result) != {"id", "read_at"}
        or result["id"] != notification_id
        or not isinstance(result["read_at"], str)
    ):
        raise NotificationStoreUnavailable(
            "Notification storage returned an invalid read response."
        )
    return _response(data=result)


def register_superadmin_notifications_routes(app):
    @app.after_request
    def disable_superadmin_notifications_caching(response):
        if _is_notifications_api_path(request.path):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get(NOTIFICATIONS_PATH)
    def superadmin_notifications_api():
        unsupported = set(request.args) - {"cursor"}
        cursor_values = request.args.getlist("cursor")
        if (
            unsupported
            or len(cursor_values) > 1
        ):
            return _response(
                error="The request contains unsupported query parameters.",
                status=400,
            )
        cursor = cursor_values[0] if cursor_values else None
        if cursor is not None and (
            len(cursor) > MAX_CURSOR_LENGTH
            or not _CURSOR_PATTERN.fullmatch(cursor)
        ):
            return _response(
                error="The notification request is invalid.",
                status=400,
            )

        actor_id = str(current_user.id)
        return _run_store(
            lambda store: _response(
                data=store.list(actor_id, cursor)
            )
        )

    @app.patch(f"{NOTIFICATIONS_PATH}/<notification_id>")
    def superadmin_notification_read_api(notification_id):
        if not _UUID_PATTERN.fullmatch(notification_id):
            return _response(
                error="The notification identifier is invalid.",
                status=400,
            )

        canonical_notification_id = str(UUID(notification_id))
        payload, error = _parse_mark_read_body()
        if error is not None:
            return error

        actor_id = str(current_user.id)
        return _run_store(
            lambda store: _mark_read_response(
                store,
                actor_id,
                canonical_notification_id,
            )
        )
