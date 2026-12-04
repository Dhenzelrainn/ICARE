import time
from flask import Response, current_app, jsonify, request, session, stream_with_context
from flask_login import current_user
from werkzeug.exceptions import BadRequest, HTTPException, RequestEntityTooLarge

from core.auth import validate_csrf_token
from core.session_policy import expiry_reason
from .events import (
    MESSAGE_EVENT_STREAM_MAX_LIFETIME_SECONDS,
    MessageEventCursor,
    iter_message_event_stream,
)
from .rules import (
    SuperAdminMessageValidationError,
    parse_before_message_id,
    parse_first_message_payload,
    parse_folder,
    parse_message_payload,
    parse_pagination,
    parse_search_query,
)
from .store import (
    SuperAdminMessageConflict,
    SuperAdminMessageForbidden,
    SuperAdminMessageNotFound,
    SuperAdminMessageUnavailable,
)


MAX_FORM_BODY_BYTES = 32 * 1024
CSRF_FIELD = "csrf_token"
FIRST_MESSAGE_FIELDS = frozenset({
    "recipient_id",
    "client_message_id",
    "type",
    "body",
    CSRF_FIELD,
})
MESSAGE_FIELDS = frozenset({
    "client_message_id",
    "type",
    "body",
    CSRF_FIELD,
})
ACTION_FIELDS = frozenset({CSRF_FIELD})


def _response(*, data=None, error=None, status=200):
    response = jsonify({"error": error} if error else {"data": data})
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def _with_store(operation):
    store = current_app.extensions.get("icare_superadmin_message_store")
    if store is None:
        return _response(
            error="Messages are unavailable right now.",
            status=503,
        )
    try:
        return operation(store)
    except SuperAdminMessageValidationError as exc:
        return _response(error=str(exc), status=400)
    except SuperAdminMessageNotFound:
        return _response(
            error="This conversation is no longer available.",
            status=404,
        )
    except SuperAdminMessageForbidden:
        return _response(error="This request is not authorized.", status=403)
    except SuperAdminMessageConflict:
        return _response(
            error="This message ID was already used with different content.",
            status=409,
        )
    except SuperAdminMessageUnavailable:
        current_app.logger.warning("Super Admin message storage is unavailable")
        return _response(
            error="Messages are unavailable right now.",
            status=503,
        )
    except Exception:
        current_app.logger.warning(
            "Super Admin message request could not be completed"
        )
        return _response(
            error="Messages are unavailable right now.",
            status=503,
        )


def _query_values(allowed):
    if set(request.args.keys()) - allowed:
        raise SuperAdminMessageValidationError(
            "The request contains unsupported query parameters."
        )

    values = {}
    for name in allowed:
        entries = request.args.getlist(name)
        if len(entries) > 1:
            raise SuperAdminMessageValidationError(
                f"Use one {name} value."
            )
        values[name] = entries[0] if entries else None
    return values


def _form_values(expected_fields):
    request.max_content_length = MAX_FORM_BODY_BYTES
    if request.args:
        return None, _response(
            error="The request contains unsupported fields.",
            status=400,
        )
    if request.mimetype != "application/x-www-form-urlencoded":
        return None, _response(
            error="Submit the message using the supported form format.",
            status=400,
        )

    try:
        form = request.form
        if set(form.keys()) != expected_fields:
            return None, _response(
                error="The request contains unsupported or missing fields.",
                status=400,
            )
        if any(len(form.getlist(name)) != 1 for name in expected_fields):
            return None, _response(
                error="Submit each field exactly once.",
                status=400,
            )
        validate_csrf_token()
    except RequestEntityTooLarge:
        return None, _response(
            error="The message request is too large.",
            status=413,
        )
    except BadRequest:
        return None, _response(
            error="The request is invalid or its CSRF token is missing.",
            status=400,
        )
    return {name: form[name] for name in expected_fields}, None


def _validated_pagination(values):
    return parse_pagination(values.get("cursor"), values.get("limit"))


def _is_message_api_path(path):
    api_root = "/api/superadmin/messages"
    return path == api_root or path.startswith(f"{api_root}/")


def register_superadmin_message_routes(app, render_page):
    @app.after_request
    def disable_superadmin_message_caching(response):
        if (
            request.path == "/super_admin/messages"
            or _is_message_api_path(request.path)
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(HTTPException)
    def format_superadmin_message_http_error(error):
        if _is_message_api_path(request.path):
            return _response(
                error="The message request could not be completed.",
                status=error.code or 500,
            )
        return error

    @app.get("/super_admin/messages")
    def superadmin_messages_page():
        return render_page("Messages | Super Admin | iCare")

    @app.get("/api/superadmin/messages/events")
    def superadmin_messages_events_api():
        try:
            values = _query_values({"cursor"})
            cursor_value = request.headers.get("Last-Event-ID")
            if cursor_value is None:
                cursor_value = values["cursor"]
            cursor = (
                MessageEventCursor.parse(cursor_value)
                if cursor_value is not None else None
            )
        except SuperAdminMessageValidationError as exc:
            return _response(error=str(exc), status=400)
        except ValueError:
            return _response(
                error="Enter a valid message event cursor.",
                status=400,
            )

        store = current_app.extensions.get("icare_superadmin_message_store")
        broker = current_app.extensions.get(
            "icare_superadmin_message_event_broker"
        )
        if store is None or broker is None:
            return _response(
                error="Messages are unavailable right now.",
                status=503,
            )

        profile_id = current_user.id
        try:
            store.ensure_active_superadmin(profile_id)
            pubsub = broker.subscribe(profile_id)
        except SuperAdminMessageForbidden:
            return _response(
                error="This request is not authorized.",
                status=403,
            )
        except SuperAdminMessageUnavailable:
            current_app.logger.warning(
                "Super Admin message storage is unavailable"
            )
            return _response(
                error="Messages are unavailable right now.",
                status=503,
            )
        except Exception:
            current_app.logger.warning(
                "Super Admin message stream could not be started"
            )
            return _response(
                error="Messages are unavailable right now.",
                status=503,
            )

        def revalidate_identity():
            user = current_user
            return (
                user.is_authenticated
                and user.id == profile_id
                and user.role == "SuperAdmin"
                and expiry_reason(
                    session,
                    current_app.extensions["icare_security_policy"].current(),
                    time.time(),
                ) is None
            )

        response = Response(
            stream_with_context(iter_message_event_stream(
                store,
                pubsub,
                profile_id,
                cursor,
                revalidate=revalidate_identity,
                max_lifetime_seconds=current_app.config.get(
                    "MESSAGE_EVENT_STREAM_MAX_LIFETIME_SECONDS",
                    MESSAGE_EVENT_STREAM_MAX_LIFETIME_SECONDS,
                ),
            )),
            mimetype="text/event-stream",
        )
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Accel-Buffering"] = "no"
        return response

    @app.get("/api/superadmin/messages/recipients")
    def superadmin_messages_recipients_api():
        try:
            values = _query_values({"q", "cursor", "limit"})
            query = parse_search_query(values["q"])
            cursor, limit = _validated_pagination(values)
        except SuperAdminMessageValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(data=store.list_recipients(
            current_user.id,
            query=query,
            cursor=cursor,
            limit=limit,
        )))

    @app.get("/api/superadmin/messages/conversations")
    def superadmin_messages_conversations_api():
        try:
            values = _query_values({"folder", "cursor", "limit"})
            folder = parse_folder(values["folder"])
            cursor, limit = _validated_pagination(values)
        except SuperAdminMessageValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(
            data=store.list_conversations(
                current_user.id,
                folder=folder,
                query="",
                cursor=cursor,
                limit=limit,
            )
        ))

    @app.get("/api/superadmin/messages/conversations/search")
    def superadmin_messages_conversation_search_api():
        try:
            values = _query_values({"q", "cursor", "limit"})
            query = parse_search_query(values["q"])
            cursor, limit = _validated_pagination(values)
        except SuperAdminMessageValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(
            data=store.search_conversations(
                current_user.id,
                query=query,
                cursor=cursor,
                limit=limit,
            )
        ))

    @app.get(
        "/api/superadmin/messages/conversations/"
        "<uuid:conversation_id>/messages"
    )
    def superadmin_messages_history_api(conversation_id):
        try:
            values = _query_values({"before", "limit"})
            before = parse_before_message_id(values["before"])
            _, limit = parse_pagination(None, values["limit"])
        except SuperAdminMessageValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(
            data=store.list_messages(
                current_user.id,
                str(conversation_id),
                before=before,
                limit=limit,
            )
        ))

    @app.post("/api/superadmin/messages/conversations")
    def superadmin_messages_create_api():
        form, error = _form_values(FIRST_MESSAGE_FIELDS)
        if error:
            return error
        try:
            payload = parse_first_message_payload({
                name: form[name]
                for name in FIRST_MESSAGE_FIELDS - {CSRF_FIELD}
            })
        except SuperAdminMessageValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(
            data=store.send_first_message(current_user.id, payload)
        ))

    @app.post(
        "/api/superadmin/messages/conversations/"
        "<uuid:conversation_id>/messages"
    )
    def superadmin_messages_send_api(conversation_id):
        form, error = _form_values(MESSAGE_FIELDS)
        if error:
            return error
        try:
            payload = parse_message_payload({
                name: form[name]
                for name in MESSAGE_FIELDS - {CSRF_FIELD}
            })
        except SuperAdminMessageValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(
            data=store.send_message(
                current_user.id,
                str(conversation_id),
                payload,
            )
        ))

    @app.post(
        "/api/superadmin/messages/conversations/"
        "<uuid:conversation_id>/archive"
    )
    def superadmin_messages_archive_api(conversation_id):
        _, error = _form_values(ACTION_FIELDS)
        if error:
            return error

        return _with_store(lambda store: _response(
            data=store.archive_conversation(
                current_user.id,
                str(conversation_id),
            )
        ))

    @app.post(
        "/api/superadmin/messages/conversations/"
        "<uuid:conversation_id>/unarchive"
    )
    def superadmin_messages_unarchive_api(conversation_id):
        _, error = _form_values(ACTION_FIELDS)
        if error:
            return error

        return _with_store(lambda store: _response(
            data=store.unarchive_conversation(
                current_user.id,
                str(conversation_id),
            )
        ))
