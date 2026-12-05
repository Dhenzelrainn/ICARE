import hashlib
import hmac
import re
import secrets
import time

from flask import current_app, jsonify, request, session
from flask_login import current_user

from core.api_response import api_response as _response
from core.auth import validate_csrf_token
from shared.mailer import MailUnavailable
from . import documents, places, validation
from .store import EnrollmentRejected, EnrollmentUnavailable, TooManyCodes


PUBLIC_FIELDS = (
    "school_year", "age_cutoff_on", "eligibility_contact", "programs", "privacy_version",
    "documents",
)
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
CODE_PATTERN = re.compile(r"[0-9]{6}")
BAD_CODE = "That code is not correct or has expired."
# How long a verified email stays good for sending an application.
VERIFIED_SECONDS = 60 * 60
VERIFY_AGAIN = "Verify your email again before sending."
BAD_APPLICATION = "Check the highlighted fields, then send again."
MALFORMED = "The application could not be read. Reload the page and try again."
LIST_UNAVAILABLE = "The barangay list could not be checked. Try again in a moment."
BAD_EMAIL = "Enter a valid email address."
BAD_ATTESTATION = "Confirm that the guardian is here and agrees to send this."
# Database refusals: the field to correct, if any, and the message.
SUBMIT_REJECTIONS = {
    "age_ineligible": ("birth_date", "Your child is outside the age range for this school year."),
    "privacy_consent_required": ("privacy_consent", validation.BAD_CONSENT),
    "invalid_application": (None, "The application was not accepted. Check your answers and try again."),
    "staff_email": (
        "guardian_email", "Use the guardian’s own email, not a staff email. It can be left blank."
    ),
}
def _run(operation):
    store = current_app.extensions.get("icare_enrollment_store")
    try:
        if store is None:
            raise EnrollmentUnavailable()
        return operation(store)
    except EnrollmentUnavailable:
        current_app.logger.warning("Enrollment storage is unavailable")
        return _response(error="Enrollment is unavailable right now.", status=503)


def _closed():
    return _response(error="Enrollment is closed.", status=403)


def _submitted_text(field):
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {field} or not isinstance(body[field], str):
        return None
    return body[field].strip()


def _code_hash(email, code):
    # Keyed, so a database reader cannot try all six-digit codes.
    return hmac.new(
        current_app.secret_key.encode(), f"{email}:{code}".encode(), hashlib.sha256
    ).hexdigest()


def _submitted_birth_date():
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {"birth_date"}:
        return None
    return validation.birth_date(body["birth_date"])


def _invalid(error, field_errors):
    response = jsonify({"error": error, "field_errors": field_errors})
    response.headers["Cache-Control"] = "no-store"
    return response, 400


def _valid_email(email):
    return len(email) <= 254 and EMAIL_PATTERN.fullmatch(email) is not None


def _checked_application(body):
    """(application, None) when every field is valid, else (None, the refusal)."""
    checked = validation.validate_application(body)
    if checked is None:
        return None, _response(error=MALFORMED, status=400)
    application, errors = checked
    if "barangay" not in errors:
        try:
            if application["barangay"] not in places.barangays():
                errors["barangay"] = "Choose a barangay from the list."
        except places.PlacesUnavailable as exc:
            current_app.logger.warning("Barangay list is unavailable: %s", exc)
            # Not the applicant's mistake, so other errors are reported first.
            if not errors:
                return None, _response(error=LIST_UNAVAILABLE, status=503)
    if errors:
        return None, _invalid(BAD_APPLICATION, errors)
    return application, None


NOT_FOUND = "No application awaiting documents matches those details."
UPLOAD_REFUSALS = {
    "upload_closed": (409, "This application no longer accepts documents."),
    "document_not_needed": (409, "That document is not needed."),
    "too_many_files": (409, "Two files are already waiting for review."),
    "not_teacher": (403, "Unauthorized."),
}


def _opened(store, reference, **who):
    """Lets this session add files to one application and describes it, or None."""
    found = store.find_follow_up(reference, **who)
    if found is None:
        return None
    documents.allow_uploads(found, time.time())
    return documents.public_view(found)


def _listed(store, keys, **who):
    found = store.list_follow_ups(**who)
    return _response(data={"applications": [
        {key: row[key] for key in keys} for row in found["applications"]
    ]})


def _upload(actor_id):
    grant = documents.granted(actor_id, time.time(), VERIFIED_SECONDS)
    if grant is None:
        return _response(error=documents.EXPIRED, status=401)
    submitted, refusal = documents.submitted_file()
    if refusal is not None:
        return refusal
    code, mime, content = submitted

    def add(store):
        try:
            states = store.add_document(
                grant["application"], code, documents.object_path(grant["application"]),
                mime, content, actor_id=actor_id,
            )
        except EnrollmentRejected as exc:
            if exc.code not in UPLOAD_REFUSALS:
                raise EnrollmentUnavailable() from exc
            status, message = UPLOAD_REFUSALS[exc.code]
            return _response(error=message, status=status)
        return _response(data=documents.public_view({**grant, "documents": states}))

    return _run(add)


def _submit(store, email, application, **assisted):
    try:
        result = store.submit(email, application, **assisted)
    except EnrollmentRejected as exc:
        if exc.code == "enrollment_closed":
            return _closed()
        if exc.code == "not_teacher":
            return _response(error="Unauthorized.", status=403)
        if exc.code not in SUBMIT_REJECTIONS:
            raise EnrollmentUnavailable() from exc
        field, message = SUBMIT_REJECTIONS[exc.code]
        if field is None:
            return _response(error=message, status=400)
        return _invalid(message, {field: message})
    data = {
        key: result[key]
        for key in (
            "reference", "status", "program", "already_received", "missing_documents",
        )
    }
    # Files follow the application. A match found under another email gets no access.
    who = (
        {"actor_id": assisted["assisted_by"], "birth_date": application["birth_date"]}
        if assisted else {"email": email}
    )
    try:
        opened = _opened(store, result["reference"], **who)
    except (EnrollmentRejected, EnrollmentUnavailable):
        # The application is saved; the files can follow later.
        current_app.logger.warning("Enrollment documents could not be opened after submission")
        opened = None
    data["documents"] = opened["documents"] if opened else []
    return _response(data=data)


def register_enrollment_routes(app, react_page_response, limiter):
    @app.get("/enroll")
    def enrollment_page():
        return react_page_response("Daycare Enrollment | iCare", body_class="public-page")

    # The same form. Only a signed-in Teacher gets this page and its submit API.
    @app.get("/enroll/assisted")
    def teacher_assisted_enrollment_page():
        return react_page_response("Assisted Enrollment | iCare", body_class="public-page")

    @app.get("/api/public/enrollment")
    def enrollment_portal_api():
        def read(store):
            settings = store.open_enrollment()
            if settings is None:
                return _response(data={"open": False})
            return _response(data={
                "open": True,
                **{field: settings.get(field) for field in PUBLIC_FIELDS},
            })

        return _run(read)

    @app.get("/api/public/enrollment/barangays")
    @limiter.limit("60 per minute")
    def enrollment_barangays_api():
        try:
            return _response(data=places.barangays())
        except places.PlacesUnavailable as exc:
            current_app.logger.warning("Barangay list is unavailable: %s", exc)
            return _response(error="The list could not be loaded.", status=503)

    # The birth date travels in the body so it stays out of URLs and logs.
    @app.post("/api/public/enrollment/eligibility")
    @limiter.limit("30 per minute")
    def enrollment_eligibility_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        birth_date = _submitted_birth_date()
        if birth_date is None:
            return _invalid("Enter a valid date of birth.", {"birth_date": validation.BAD_DATE})

        def check(store):
            assessment = store.check_eligibility(birth_date)
            if assessment is None:
                return _closed()
            return _response(data=assessment)

        return _run(check)

    @app.get("/enroll/follow-up")
    def enrollment_follow_up_page():
        return react_page_response("Send Documents | iCare", body_class="public-page")

    @app.get("/enroll/assisted/follow-up")
    def teacher_enrollment_follow_up_page():
        return react_page_response("Send Documents | iCare", body_class="public-page")

    # The email session proves the guardian; the reference alone opens nothing.
    @app.post("/api/public/enrollment/follow-up")
    @limiter.limit("20 per hour")
    def enrollment_follow_up_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        verified = session.get("enrollment_verified")
        if not verified or time.time() - verified["at"] > VERIFIED_SECONDS:
            return _response(error=VERIFY_AGAIN, status=401)
        reference = _submitted_text("reference")
        if not reference or len(reference) > 40:
            return _response(error=NOT_FOUND, status=404)

        def find(store):
            opened = _opened(store, reference, email=verified["email"])
            if opened is None:
                return _response(error=NOT_FOUND, status=404)
            return _response(data=opened)

        return _run(find)

    @app.post("/api/public/enrollment/follow-up/list")
    @limiter.limit("20 per hour")
    def enrollment_follow_up_list_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        verified = session.get("enrollment_verified")
        if not verified or time.time() - verified["at"] > VERIFIED_SECONDS:
            return _response(error=VERIFY_AGAIN, status=401)
        keys = ("reference", "child_name", "birth_date", "missing_documents")
        return _run(lambda store: _listed(store, keys, email=verified["email"]))

    # The name and birth date travel in the body so they stay out of URLs and logs.
    @app.post("/api/teacher/enrollment/follow-up/list")
    @limiter.limit("30 per hour")
    def teacher_enrollment_follow_up_list_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        body = request.get_json(silent=True)
        name = body.get("child_name") if isinstance(body, dict) else None
        name = name.strip() if isinstance(name, str) else ""
        # Single letters alone, such as "a e", would match almost every child.
        if (
            len(name) > 100
            or max(map(len, name.split()), default=0) < 2
            or validation.birth_date(body.get("birth_date")) is None
        ):
            return _response(
                error="Enter at least 2 letters of the name and a valid date of birth.",
                status=400,
            )
        keys = ("reference", "child_name", "birth_date", "guardian_name", "missing_documents")
        return _run(lambda store: _listed(
            store, keys, actor_id=current_user.id,
            child_name=name, birth_date=body["birth_date"],
        ))

    @app.post("/api/public/enrollment/documents")
    @limiter.limit("60 per hour")
    def enrollment_document_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        return _upload(None)

    @app.post("/api/teacher/enrollment/follow-up")
    @limiter.limit("30 per hour")
    def teacher_enrollment_follow_up_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        body = request.get_json(silent=True)
        if (
            not isinstance(body, dict)
            or set(body) != {"reference", "birth_date"}
            or not isinstance(body["reference"], str)
            or len(body["reference"]) > 40
            or validation.birth_date(body["birth_date"]) is None
        ):
            return _response(error=NOT_FOUND, status=404)

        def find(store):
            opened = _opened(
                store, body["reference"].strip(),
                actor_id=current_user.id, birth_date=body["birth_date"],
            )
            if opened is None:
                return _response(error=NOT_FOUND, status=404)
            return _response(data=opened)

        return _run(find)

    @app.post("/api/teacher/enrollment/documents")
    @limiter.limit("120 per hour")
    def teacher_enrollment_document_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        return _upload(current_user.id)

    # The response is the same for every address, so it reveals no applicant.
    @app.post("/api/public/enrollment/email-code")
    @limiter.limit("5 per 15 minutes")
    def enrollment_email_code_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        email = (_submitted_text("email") or "").lower()
        if not _valid_email(email):
            return _invalid(BAD_EMAIL, {"email": BAD_EMAIL})

        # Follow-up codes also work after intake closes.
        follow_up = {"follow_up": True} if request.args.get("follow_up") == "1" else {}

        def send(store):
            mailer = current_app.extensions.get("icare_mailer")
            if mailer is None:
                raise EnrollmentUnavailable()
            code = f"{secrets.randbelow(10**6):06d}"
            try:
                challenge_id = store.create_email_challenge(
                    email, _code_hash(email, code), **follow_up
                )
                if challenge_id is None:
                    return _closed()
                mailer.send(
                    email,
                    "Your iCare enrollment code",
                    f"Your iCare enrollment code is {code}.\n\n"
                    "It works once and expires in 10 minutes. "
                    "If you did not ask for it, ignore this message.\n",
                )
            except TooManyCodes:
                return _response(
                    error="Too many codes were requested. Try again later.", status=429
                )
            except MailUnavailable as exc:
                current_app.logger.warning("Enrollment code was not sent: %s", exc)
                return _response(error="The code could not be sent right now.", status=503)
            session.pop("enrollment_verified", None)
            session["enrollment_challenge"] = {"id": challenge_id, "email": email, **follow_up}
            return _response(data={"sent": True})

        return _run(send)

    @app.post("/api/public/enrollment/email-code/verify")
    @limiter.limit("20 per 15 minutes")
    def enrollment_email_verify_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        code = _submitted_text("code") or ""
        challenge = session.get("enrollment_challenge")
        if not CODE_PATTERN.fullmatch(code) or not challenge:
            return _invalid(BAD_CODE, {"code": BAD_CODE})

        def verify(store):
            verified = store.verify_email_code(
                challenge["id"], _code_hash(challenge["email"], code),
                **({"follow_up": True} if challenge.get("follow_up") else {})
            )
            if verified is None:
                return _closed()
            if not verified:
                return _invalid(BAD_CODE, {"code": BAD_CODE})
            session.pop("enrollment_challenge", None)
            # Submission must also check how old this is.
            session["enrollment_verified"] = {"email": challenge["email"], "at": time.time()}
            return _response(data={"verified": True})

        return _run(verify)

    @app.post("/api/public/enrollment/applications")
    @limiter.limit("20 per hour")
    def enrollment_submit_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        verified = session.get("enrollment_verified")
        if not verified or time.time() - verified["at"] > VERIFIED_SECONDS:
            return _response(error=VERIFY_AGAIN, status=401)
        application, refusal = _checked_application(request.get_json(silent=True))
        if refusal is not None:
            return refusal

        # The email is the verified one, never one from the body.
        return _run(lambda store: _submit(store, verified["email"], application))

    # Staff attestation stands in for the email code. The Teacher comes from the session.
    @app.post("/api/teacher/enrollment/applications")
    @limiter.limit("60 per hour")
    def teacher_enrollment_submit_api():
        validate_csrf_token(request.headers.get("X-CSRF-Token", ""))
        body = request.get_json(silent=True)
        if (
            not isinstance(body, dict)
            or not isinstance(body.get("guardian_email"), str)
            or type(body.get("guardian_attested")) is not bool
        ):
            return _response(error=MALFORMED, status=400)
        body = dict(body)
        email = body.pop("guardian_email").strip().lower()
        attested = body.pop("guardian_attested")
        errors = {}
        if email and not _valid_email(email):
            errors["guardian_email"] = BAD_EMAIL
        if not attested:
            errors["guardian_attested"] = BAD_ATTESTATION
        if errors:
            return _invalid(BAD_APPLICATION, errors)
        application, refusal = _checked_application(body)
        if refusal is not None:
            return refusal

        return _run(lambda store: _submit(
            store, email or None, application, assisted_by=current_user.id
        ))
