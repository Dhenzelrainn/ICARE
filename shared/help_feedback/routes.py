import re
from uuid import UUID

from flask import current_app, jsonify, request
from flask_login import current_user
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from core.auth import validate_csrf_token
from .rules import (
    HelpFeedbackValidationError,
    build_report_payload,
    validate_report_status,
)
from .store import (
    PAGE_SIZE_MAX,
    HelpFeedbackNotFound,
    HelpFeedbackUnavailable,
)


DEFAULT_PAGE_SIZE = 20
MAX_PAGE_CURSOR = 2_147_483_647
MAX_FORM_BODY_BYTES = 16 * 1024
CREATE_FIELDS = frozenset({
    "category",
    "title",
    "description",
    "csrf_token",
})
STATUS_FIELDS = frozenset({"status", "csrf_token"})
REPORT_ID_PATTERN = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
ROLE_BODY_CLASSES = {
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
    store = current_app.extensions.get("icare_help_feedback_store")
    if store is None:
        return _response(
            error="Help & Feedback is unavailable right now.",
            status=503,
        )
    try:
        return operation(store)
    except HelpFeedbackNotFound:
        return _response(
            error="This report is no longer available.",
            status=404,
        )
    except HelpFeedbackUnavailable:
        current_app.logger.warning("Help & Feedback storage is unavailable")
        return _response(
            error="Help & Feedback is unavailable right now.",
            status=503,
        )
    except Exception:
        current_app.logger.warning("Help & Feedback request could not be completed")
        return _response(
            error="Help & Feedback is unavailable right now.",
            status=503,
        )


def _parse_list_params():
    allowed = {"status", "cursor", "limit"}
    if set(request.args.keys()) - allowed:
        raise HelpFeedbackValidationError(
            "The request contains unsupported query parameters."
        )

    status_values = request.args.getlist("status")
    if len(status_values) > 1:
        raise HelpFeedbackValidationError("Choose one status filter.")
    status = status_values[0] if status_values else ""
    if status:
        validate_report_status(status)

    cursor = _parse_page_number(
        request.args.getlist("cursor"),
        default="0",
        maximum=MAX_PAGE_CURSOR,
        label="page cursor",
    )
    limit = _parse_page_number(
        request.args.getlist("limit"),
        default=str(DEFAULT_PAGE_SIZE),
        maximum=PAGE_SIZE_MAX,
        label="page size",
    )
    if limit < 1:
        raise HelpFeedbackValidationError(
            f"Page size must be between 1 and {PAGE_SIZE_MAX}."
        )
    return status, cursor, limit


def _parse_page_number(values, *, default, maximum, label):
    if len(values) > 1:
        raise HelpFeedbackValidationError(f"Use one {label}.")
    value = values[0] if values else default
    if not value or re.fullmatch(r"[0-9]+", value) is None:
        raise HelpFeedbackValidationError(f"Use a valid {label}.")
    number = int(value)
    if number > maximum:
        raise HelpFeedbackValidationError(f"The {label} is too large.")
    return number


def _form_request(expected_fields):
    request.max_content_length = MAX_FORM_BODY_BYTES
    if request.args:
        return None, _response(
            error="The request contains unsupported fields.",
            status=400,
        )
    if request.mimetype != "application/x-www-form-urlencoded":
        return None, _response(
            error="Submit the report using the supported form format.",
            status=400,
        )

    try:
        form = request.form
        if set(form.keys()) - expected_fields:
            return None, _response(
                error="The request contains unsupported fields.",
                status=400,
            )
        if any(len(form.getlist(name)) != 1 for name in expected_fields):
            return None, _response(
                error="Submit each required field exactly once.",
                status=400,
            )
        validate_csrf_token()
    except RequestEntityTooLarge:
        return None, _response(
            error="The report request is too large.",
            status=413,
        )
    except BadRequest:
        return None, _response(
            error="The request is invalid or its CSRF token is missing.",
            status=400,
        )
    return form, None


def _report_id(value):
    if not isinstance(value, str) or REPORT_ID_PATTERN.fullmatch(value) is None:
        raise HelpFeedbackValidationError("Use a valid report ID.")
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise HelpFeedbackValidationError("Use a valid report ID.") from exc


def register_help_feedback_routes(app, render_page):
    @app.after_request
    def disable_help_feedback_caching(response):
        if request.path == "/help-feedback" or request.path.startswith(
            ("/api/help-feedback/", "/api/superadmin/help-feedback/")
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/help-feedback")
    def help_feedback_page():
        role_class = ROLE_BODY_CLASSES.get(current_user.role)
        return render_page(
            "Help & Feedback | iCare",
            body_class=f"role-shell {role_class}",
        )

    @app.get("/api/help-feedback/reports")
    def help_feedback_reports_api():
        try:
            status, cursor, limit = _parse_list_params()
        except HelpFeedbackValidationError as exc:
            return _response(error=str(exc), status=400)

        reporter_id = (
            None if current_user.role == "SuperAdmin" else current_user.id
        )
        return _with_store(lambda store: _response(data=store.list_reports(
            status=status,
            cursor=cursor,
            limit=limit,
            reporter_id=reporter_id,
        )))

    @app.post("/api/help-feedback/reports")
    def help_feedback_create_api():
        form, error = _form_request(CREATE_FIELDS)
        if error:
            return error
        try:
            payload = build_report_payload(
                category=form["category"],
                title=form["title"],
                description=form["description"],
            )
        except HelpFeedbackValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(
            data={
                "report": store.create_report(payload, current_user.id),
            },
            status=201,
        ))

    @app.post(
        "/api/superadmin/help-feedback/reports/<report_id>/status"
    )
    def superadmin_help_feedback_status_api(report_id):
        form, error = _form_request(STATUS_FIELDS)
        if error:
            return error
        try:
            canonical_id = _report_id(report_id)
            status = validate_report_status(form["status"])
        except HelpFeedbackValidationError as exc:
            return _response(error=str(exc), status=400)

        return _with_store(lambda store: _response(data={
            "report": store.set_status(canonical_id, status),
        }))
