from flask import current_app, jsonify, request
from flask_login import current_user
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from .rules import (
    MAX_ATTACHMENT_BYTES,
    AnnouncementValidationError,
    build_announcement_payload,
    validate_attachments,
)
from .store import (
    PAGE_SIZE_MAX,
    AnnouncementConflict,
    AnnouncementForbidden,
    AnnouncementNotFound,
    AnnouncementUnavailable,
)
from core.auth import validate_csrf_token


ANNOUNCEMENT_STATUSES = frozenset({
    "draft",
    "scheduled",
    "published",
    "expired",
    "archived",
})
DEFAULT_PAGE_SIZE = 20
MAX_MULTIPART_BODY_BYTES = 54 * 1024 * 1024
MAX_FORM_BODY_BYTES = 1024 * 1024
CREATE_FIELDS = frozenset({
    "title",
    "body",
    "publish_option",
    "scheduled_at",
    "expires_at",
    "expiration_enabled",
    "csrf_token",
})
UPDATE_FIELDS = CREATE_FIELDS
ACTION_FIELDS = frozenset({"csrf_token"})
ANNOUNCEMENT_ROLE_BODY_CLASSES = {
    "SuperAdmin": "superadmin-portal",
    "Admin": "admin-portal",
    "Teacher": "teacher-portal",
    "Student": "student-portal",
}


def _response(*, data=None, error=None, status=200):
    response = jsonify({"error": error} if error else {"data": data})
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def _with_store(operation):
    store = current_app.extensions.get("icare_announcement_store")
    if store is None:
        return _response(
            error="Announcements are unavailable right now.",
            status=503,
        )
    try:
        store.process_lifecycle()
        return operation(store)
    except AnnouncementValidationError as exc:
        return _response(error=str(exc), status=400)
    except AnnouncementNotFound:
        return _response(
            error="This announcement is no longer available.",
            status=404,
        )
    except AnnouncementForbidden:
        return _response(
            error="You cannot change this announcement.",
            status=403,
        )
    except AnnouncementConflict:
        return _response(
            error="This announcement can no longer be changed.",
            status=409,
        )
    except AnnouncementUnavailable:
        current_app.logger.warning("Announcement storage is unavailable")
        return _response(
            error="Announcements are unavailable right now.",
            status=503,
        )
    except Exception:
        current_app.logger.warning("Announcement request could not be completed")
        return _response(
            error="Announcements are unavailable right now.",
            status=503,
        )


def _pagination():
    cursor_values = request.args.getlist("cursor")
    limit_values = request.args.getlist("limit")
    if len(cursor_values) > 1 or len(limit_values) > 1:
        raise AnnouncementValidationError("Use one cursor and one page size.")

    cursor_value = cursor_values[0] if cursor_values else ""
    limit_value = limit_values[0] if limit_values else str(DEFAULT_PAGE_SIZE)
    if (
        (cursor_value and not cursor_value.isdecimal())
        or not limit_value.isdecimal()
    ):
        raise AnnouncementValidationError("Use a valid page cursor and page size.")

    cursor = int(cursor_value or "0")
    limit = int(limit_value)
    if cursor > 2_147_483_647:
        raise AnnouncementValidationError("The page cursor is too large.")
    if not 1 <= limit <= PAGE_SIZE_MAX:
        raise AnnouncementValidationError(
            f"Page size must be between 1 and {PAGE_SIZE_MAX}."
        )
    return cursor, limit


def _form_request(expected_fields, *, multipart):
    request.max_content_length = (
        MAX_MULTIPART_BODY_BYTES if multipart else MAX_FORM_BODY_BYTES
    )
    expected_mimetype = "multipart/form-data" if multipart else (
        "application/x-www-form-urlencoded"
    )
    if request.mimetype != expected_mimetype:
        return None, _response(
            error="Submit the announcement using the supported form format.",
            status=400,
        )
    try:
        validate_csrf_token()
        form = request.form
        files = request.files if multipart else None
    except RequestEntityTooLarge:
        return None, _response(
            error="The announcement request is too large.",
            status=413,
        )
    except BadRequest:
        return None, _response(
            error="The request is invalid or its CSRF token is missing.",
            status=400,
        )

    if any(len(form.getlist(name)) != 1 for name in ("csrf_token",)):
        return None, _response(error="Submit one valid CSRF token.", status=400)
    if set(form.keys()) - expected_fields:
        return None, _response(
            error="The request contains unsupported fields.",
            status=400,
        )
    if multipart and set(files.keys()) - {"attachments"}:
        return None, _response(
            error="The request contains unsupported files.",
            status=400,
        )
    return (form, files), None


def _field(form, name, *, required=False, default=""):
    values = form.getlist(name)
    if len(values) > 1:
        raise AnnouncementValidationError(
            f"Submit only one {name.replace('_', ' ')} value."
        )
    if not values:
        if required:
            raise AnnouncementValidationError(
                f"{name.replace('_', ' ').capitalize()} is required."
            )
        return default
    return values[0]


def _payload_from_form(form):
    return build_announcement_payload(
        title=_field(form, "title", required=True),
        body=_field(form, "body", required=True),
        publish_option=_field(form, "publish_option", required=True),
        scheduled_at=_field(form, "scheduled_at"),
        expires_at=_field(form, "expires_at"),
        expiration_enabled=_field(form, "expiration_enabled", default="false"),
    )


def _uploaded_attachments(files):
    uploaded = []
    for file in files.getlist("attachments"):
        content = file.stream.read(MAX_ATTACHMENT_BYTES + 1)
        uploaded.append((file.filename, file.mimetype, content))
    return validate_attachments(uploaded)


def _management_status():
    values = request.args.getlist("status")
    if len(values) > 1:
        raise AnnouncementValidationError("Choose one status filter.")
    status = values[0] if values else ""
    if status and status not in ANNOUNCEMENT_STATUSES:
        raise AnnouncementValidationError("Choose a valid announcement status.")
    return status


def register_announcement_routes(app, render_page):
    @app.after_request
    def disable_announcement_caching(response):
        if request.path.startswith(
            ("/api/announcements", "/api/superadmin/announcements")
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/super_admin/announcements")
    def superadmin_announcements_page():
        return render_page(
            "Announcements | Super Admin | iCare",
            body_class="role-shell",
        )

    @app.get("/announcements")
    def announcements_page():
        role_body_class = ANNOUNCEMENT_ROLE_BODY_CLASSES.get(
            current_user.role
        )
        if role_body_class is None:
            return _response(error="This page is unavailable.", status=403)
        return render_page(
            "Announcements | iCare",
            body_class=f"role-shell {role_body_class}",
        )

    @app.get("/api/superadmin/announcements")
    def superadmin_announcements_list_api():
        try:
            status = _management_status()
            cursor, limit = _pagination()
        except AnnouncementValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(data=store.list_management(
            status,
            cursor,
            limit,
            current_user.id,
        )))

    @app.post("/api/superadmin/announcements")
    def superadmin_announcements_create_api():
        parsed, error = _form_request(CREATE_FIELDS, multipart=True)
        if error:
            return error
        form, files = parsed
        try:
            payload = _payload_from_form(form)
            attachments = _uploaded_attachments(files)
        except AnnouncementValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(
            data=store.create(payload, attachments, current_user.id),
            status=201,
        ))

    @app.patch("/api/superadmin/announcements/<uuid:announcement_id>")
    def superadmin_announcement_update_api(announcement_id):
        parsed, error = _form_request(UPDATE_FIELDS, multipart=False)
        if error:
            return error
        form, _ = parsed
        try:
            payload = _payload_from_form(form)
        except AnnouncementValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(data=store.update(
            str(announcement_id),
            current_user.id,
            payload,
        )))

    @app.post("/api/superadmin/announcements/<uuid:announcement_id>/archive")
    def superadmin_announcement_archive_api(announcement_id):
        parsed, error = _form_request(ACTION_FIELDS, multipart=False)
        if error:
            return error

        return _with_store(lambda store: _response(data=store.archive(
            str(announcement_id),
            current_user.id,
        )))

    @app.get("/api/announcements")
    def announcements_api():
        try:
            cursor, limit = _pagination()
        except AnnouncementValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(data=store.list_audience(
            current_user.id,
            cursor,
            limit,
        )))

    @app.get("/api/announcements/unread-count")
    def announcement_unread_count_api():
        return _with_store(lambda store: _response(data={
            "count": store.unread_count(current_user.id),
        }))

    @app.post("/api/announcements/<uuid:announcement_id>/read")
    def announcement_mark_read_api(announcement_id):
        parsed, error = _form_request(ACTION_FIELDS, multipart=False)
        if error:
            return error

        return _with_store(lambda store: _response(data=store.mark_read(
            str(announcement_id),
            current_user.id,
        )))

    @app.get(
        "/api/announcements/<uuid:announcement_id>/attachments/"
        "<uuid:attachment_id>"
    )
    def announcement_attachment_api(announcement_id, attachment_id):
        return _with_store(lambda store: _response(data=store.signed_attachment(
            str(announcement_id),
            str(attachment_id),
            current_user.role,
        )))
