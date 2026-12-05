"""Admin enrollment settings. The database function decides what is valid."""

from uuid import UUID

from flask import current_app, make_response, request
from flask_login import current_user

from core.api_response import api_response as _response
from core.auth import validate_csrf_token
from shared.enrollment.store import EnrollmentUnavailable, EnrollmentRejected


# Provisional list from the enrollment spec; the Admin chooses which are required.
REQUIREMENTS = (
    ("birth_certificate", "Birth Certificate (PSA or Local Civil Registrar)", "document"),
    ("immunization_card", "Immunization Card", "document"),
    ("health_record", "Health Record", "document"),
    ("proof_of_residency", "Proof of Residency", "document"),
    ("physical_appearance", "Physical Appearance", "verification"),
    ("guardian_interview", "Guardian Interview", "verification"),
)
TEXT_FIELDS = (
    "name", "starts_on", "ends_on", "age_cutoff_on", "opens_at", "closes_at",
    "eligibility_contact",
)
FLAG_FIELDS = ("enabled", "confirmed")
ROW_FIELDS = {
    "programs": {"name", "min_age_months", "max_age_months"},
    "batches": {"id", "section", "name", "session_period", "capacity"},
}
ROW_LIMITS = {"programs": 10, "batches": 20}
REJECTIONS = {
    "not_admin": (403, "Unauthorized."),
    "not_found": (404, "That record no longer exists. Refresh the page."),
    "stale_settings": (409, "These settings were changed elsewhere. Refresh the page."),
    "another_year_open": (409, "Another school year is already open in that period."),
    "duplicate_name": (409, "A school year or batch with that name already exists."),
    "not_confirmed": (400, "Confirm the municipality's rules before opening enrollment."),
    "program_required": (400, "Add at least one age program before opening enrollment."),
    "overlapping_programs": (400, "Age programs cannot share the same months."),
    "invalid_settings": (400, "Check the dates, age ranges and capacities, then save again."),
    "already_decided": (409, "This application was already decided. Refresh the page."),
    "stale_application": (409, "This application changed. Refresh the page."),
    "invalid_batch": (400, "Choose a batch from the list."),
    "no_slots": (409, "That batch is full. Choose another."),
    "reason_required": (400, "Write a reason of up to 500 characters."),
    "invalid_application": (400, "Check the decision and try again."),
}
FILE_NAMES = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}
UNAVAILABLE = "Enrollment settings are unavailable right now."


def _is_uuid(value):
    try:
        return isinstance(value, str) and str(UUID(value)) == value.lower()
    except ValueError:
        return False


def _rows_ok(settings, field):
    rows = settings[field]
    return (
        isinstance(rows, list)
        and len(rows) <= ROW_LIMITS[field]
        and all(
            isinstance(row, dict)
            and set(row) == ROW_FIELDS[field]
            and all(
                value is None or type(value) is int
                or (isinstance(value, str) and len(value) <= 100)
                for value in row.values()
            )
            for row in rows
        )
    )


def _submitted():
    """(school_year_id, revision, settings) for the database, or None."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {"school_year_id", "revision", "settings"}:
        return None
    year, revision, settings = body["school_year_id"], body["revision"], body["settings"]
    codes = {code for code, _, _ in REQUIREMENTS}
    if (
        not (year is None or _is_uuid(year))
        or type(revision) is not int
        or not 0 <= revision < 2**31
        or not isinstance(settings, dict)
        or set(settings) != {*TEXT_FIELDS, *FLAG_FIELDS, *ROW_FIELDS, "requirements"}
        or not all(
            isinstance(settings[field], str) and len(settings[field]) <= 200
            for field in TEXT_FIELDS
        )
        or not all(isinstance(settings[field], bool) for field in FLAG_FIELDS)
        or not all(_rows_ok(settings, field) for field in ROW_FIELDS)
        or not isinstance(settings["requirements"], list)
        or not all(
            isinstance(code, str) and code in codes for code in settings["requirements"]
        )
    ):
        return None
    required = set(settings["requirements"])
    return year, revision, {
        **settings,
        "requirements": [
            {"code": code, "label": label, "kind": kind, "is_required": code in required}
            for code, label, kind in REQUIREMENTS
        ],
    }


def _decision():
    """(revision, decision, batch_id, reason) for the database, or None."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {"revision", "decision", "batch_id", "reason"}:
        return None
    revision, decision = body["revision"], body["decision"]
    batch_id, reason = body["batch_id"], body["reason"]
    if type(revision) is not int or not 0 < revision < 2**31 or not isinstance(reason, str):
        return None
    reason = reason.strip()
    if decision == "approve" and _is_uuid(batch_id) and not reason:
        return revision, decision, batch_id, reason
    if decision == "reject" and batch_id is None and 0 < len(reason) <= 500:
        return revision, decision, batch_id, reason
    return None


def _run(operation):
    store = current_app.extensions.get("icare_enrollment_store")
    try:
        if store is None:
            raise EnrollmentUnavailable()
        return operation(store)
    except EnrollmentRejected as exc:
        status, message = REJECTIONS[exc.code]
        return _response(error=message, status=status)
    except EnrollmentUnavailable:
        current_app.logger.warning("Enrollment settings storage is unavailable")
        return _response(error=UNAVAILABLE, status=503)


def register_admin_enrollment_routes(app):
    @app.get("/api/admin/enrollment/settings")
    def admin_enrollment_settings_api():
        def read(store):
            return _response(data={
                **store.admin_settings(current_user.id),
                "requirement_options": [
                    {"code": code, "label": label, "kind": kind}
                    for code, label, kind in REQUIREMENTS
                ],
            })

        return _run(read)

    @app.post("/api/admin/enrollment/settings")
    def admin_enrollment_settings_save_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        submitted = _submitted()
        if submitted is None:
            return _response(error=REJECTIONS["invalid_settings"][1], status=400)

        return _run(
            lambda store: _response(data=store.save_settings(current_user.id, *submitted))
        )

    @app.get("/api/admin/enrollment/applications")
    def admin_enrollment_applications_api():
        return _run(
            lambda store: _response(data=store.list_applications(current_user.id))
        )

    @app.get("/api/admin/enrollment/applications/<uuid:application_id>")
    def admin_enrollment_application_api(application_id):
        return _run(
            lambda store: _response(
                data=store.get_application(current_user.id, str(application_id))
            )
        )

    # Streamed through Flask, so no storage address ever reaches a browser.
    @app.get("/api/admin/enrollment/documents/<uuid:document_id>")
    def admin_enrollment_document_api(document_id):
        def read(store):
            record, content = store.read_document(current_user.id, str(document_id))
            mime = record["mime_type"]
            response = make_response(content)
            response.headers["Content-Type"] = mime
            # Images open in the tab; a PDF downloads, as the page policy blocks its viewer.
            kind = "attachment" if mime == "application/pdf" else "inline"
            response.headers["Content-Disposition"] = (
                f'{kind}; filename="{record["code"]}.{FILE_NAMES[mime]}"'
            )
            response.headers["Cache-Control"] = "no-store"
            return response

        return _run(read)

    @app.post("/api/admin/enrollment/applications/<uuid:application_id>/documents")
    def admin_enrollment_document_review_api(application_id):
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        body = request.get_json(silent=True)
        if (
            not isinstance(body, dict)
            or set(body) != {"code", "decision", "reason"}
            or not all(isinstance(value, str) for value in body.values())
            or body["decision"] not in ("accept", "return")
            or len(body["reason"]) > 500
        ):
            return _response(error=REJECTIONS["invalid_application"][1], status=400)

        def review(store):
            store.review_document(
                current_user.id, str(application_id),
                body["code"], body["decision"], body["reason"].strip(),
            )
            return _response(data={"saved": True})

        return _run(review)

    @app.post("/api/admin/enrollment/applications/<uuid:application_id>/decision")
    def admin_enrollment_decision_api(application_id):
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        decision = _decision()
        if decision is None:
            return _response(error=REJECTIONS["invalid_application"][1], status=400)

        return _run(lambda store: _response(
            data=store.decide(current_user.id, str(application_id), *decision)
        ))
