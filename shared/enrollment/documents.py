"""Enrollment document files. They are private: only the Admin ever reads one back."""
from uuid import uuid4

from flask import current_app, request, session
from flask_login import current_user
from werkzeug.exceptions import RequestEntityTooLarge

from core.api_response import api_response as _response

MAX_FILE_BYTES = 5 * 1024 * 1024
# How long a proven identity may keep adding files to one application.
GRANT_KEY = "enrollment_upload"
# The content decides the type; the file name and declared type are ignored and not kept.
SIGNATURES = (
    (b"%PDF-", "application/pdf"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
)
BAD_FILE = "Choose a PDF, JPG or PNG file of 5 MB or less."
EXPIRED = "Find the application again before sending files."


def file_type(content):
    if not 0 < len(content) <= MAX_FILE_BYTES:
        return None
    return next((mime for start, mime in SIGNATURES if content.startswith(start)), None)


def object_path(application_id):
    return f"{application_id}/{uuid4()}"


def submitted_file():
    """((code, mime, content), None), or (None, the refusal)."""
    request.max_content_length = MAX_FILE_BYTES + 64 * 1024
    try:
        files = request.files.getlist("file")
        code = request.form.get("code", "")
    except RequestEntityTooLarge:
        return None, _response(error=BAD_FILE, status=413)
    content = files[0].stream.read(MAX_FILE_BYTES + 1) if len(files) == 1 else b""
    mime = file_type(content)
    if mime is None or not code or len(code) > 60:
        return None, _response(error=BAD_FILE, status=400)
    return (code, mime, content), None


def public_view(found):
    """What the sender may see: no ids, no file references."""
    return {
        "reference": found["reference"],
        "child_name": found["child_name"],
        "documents": [
            {
                "code": item["code"], "label": item["label"], "state": item["state"],
                "reason": item["reason"], "files": len(item["files"]),
            }
            for item in found["documents"]
        ],
    }


def allow_uploads(found, now):
    actor = current_user.id if current_user.is_authenticated else None
    session[GRANT_KEY] = {
        "application": found["application_id"], "reference": found["reference"],
        "child_name": found["child_name"], "actor": actor, "at": now,
    }


def granted(actor, now, seconds):
    """The session grant for this sender, or None. A Teacher's grant is not public."""
    grant = session.get(GRANT_KEY)
    if not grant or grant["actor"] != actor or now - grant["at"] > seconds:
        current_app.logger.info("Enrollment upload without a current grant")
        return None
    return grant
