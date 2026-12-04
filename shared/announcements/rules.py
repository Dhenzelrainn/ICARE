from datetime import datetime, timezone
from pathlib import PurePosixPath
import re
from zoneinfo import ZoneInfo

from werkzeug.utils import secure_filename


MANILA_TIMEZONE = ZoneInfo("Asia/Manila")
MAX_TITLE_LENGTH = 160
MAX_BODY_LENGTH = 10_000
MAX_ANNOUNCEMENT_ATTACHMENTS = 5
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
MAX_ANNOUNCEMENT_ATTACHMENT_BYTES = 50 * 1024 * 1024

ALLOWED_ATTACHMENT_TYPES = {
    ".jpg": ("image/jpeg", "jpeg"),
    ".jpeg": ("image/jpeg", "jpeg"),
    ".png": ("image/png", "png"),
    ".webp": ("image/webp", "webp"),
    ".pdf": ("application/pdf", "pdf"),
}


class AnnouncementValidationError(ValueError):
    pass


def parse_manila_datetime(value):
    if (
        not isinstance(value, str)
        or re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", value) is None
    ):
        raise AnnouncementValidationError("Enter a valid Manila date and time.")
    try:
        local_value = datetime.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError as exc:
        raise AnnouncementValidationError(
            "Enter a valid Manila date and time."
        ) from exc
    return local_value.replace(tzinfo=MANILA_TIMEZONE).astimezone(timezone.utc)


def build_announcement_payload(
    *,
    title,
    body,
    publish_option,
    scheduled_at,
    expires_at,
    expiration_enabled,
    now=None,
):
    title = _required_text(title, "Title", MAX_TITLE_LENGTH)
    body = _required_text(body, "Message", MAX_BODY_LENGTH)
    if publish_option not in {"draft", "scheduled", "publish_now"}:
        raise AnnouncementValidationError("Choose a valid publishing option.")

    now = _utc_now(now)
    scheduled = None
    published = None
    if publish_option == "scheduled":
        scheduled = parse_manila_datetime(scheduled_at)
        if scheduled <= now:
            raise AnnouncementValidationError(
                "Scheduled publication must be in the future."
            )
        status = "scheduled"
    elif publish_option == "publish_now":
        published = now
        status = "published"
    else:
        status = "draft"

    expiration_enabled = _parse_boolean(expiration_enabled)
    expiration = None
    if expiration_enabled:
        expiration = parse_manila_datetime(expires_at)
        effective_publish_time = scheduled or published
        if effective_publish_time is not None and expiration <= effective_publish_time:
            raise AnnouncementValidationError(
                "Expiration must be later than the publication time."
            )
        if published is not None and expiration <= now:
            raise AnnouncementValidationError(
                "Expiration must be in the future."
            )
    elif expires_at not in ("", None):
        raise AnnouncementValidationError(
            "Clear the expiration time or enable expiration."
        )

    return {
        "title": title,
        "body": body,
        "status": status,
        "scheduled_at": _iso_utc(scheduled),
        "published_at": _iso_utc(published),
        "expires_at": _iso_utc(expiration),
    }


def validate_attachments(uploaded_files):
    if not isinstance(uploaded_files, (list, tuple)):
        raise AnnouncementValidationError("Choose valid attachments.")
    if len(uploaded_files) > MAX_ANNOUNCEMENT_ATTACHMENTS:
        raise AnnouncementValidationError(
            f"Choose no more than {MAX_ANNOUNCEMENT_ATTACHMENTS} attachments."
        )

    validated = []
    total_size = 0
    for item in uploaded_files:
        try:
            filename, declared_mime, content = item
        except (TypeError, ValueError) as exc:
            raise AnnouncementValidationError(
                "Choose valid attachments."
            ) from exc

        if not isinstance(filename, str) or not filename.strip():
            raise AnnouncementValidationError("Each attachment needs a filename.")
        if not isinstance(declared_mime, str):
            raise AnnouncementValidationError("Each attachment needs a file type.")
        if not isinstance(content, bytes) or not content:
            raise AnnouncementValidationError("Each attachment must contain a file.")

        basename = PurePosixPath(filename.replace("\\", "/")).name
        extension = PurePosixPath(basename).suffix.lower()
        expected = ALLOWED_ATTACHMENT_TYPES.get(extension)
        if expected is None:
            raise AnnouncementValidationError(
                "Use JPG, PNG, WebP, or PDF attachments."
            )

        expected_mime, signature = expected
        if declared_mime.strip().lower() != expected_mime:
            raise AnnouncementValidationError(
                "The attachment file type does not match its filename."
            )

        size_bytes = len(content)
        if size_bytes > MAX_ATTACHMENT_BYTES:
            raise AnnouncementValidationError(
                "Each attachment must be 10 MiB or smaller."
            )
        if not _matches_signature(signature, content):
            raise AnnouncementValidationError(
                "The attachment content does not match its file type."
            )

        total_size += size_bytes
        safe_name = secure_filename(basename) or f"attachment{extension}"
        validated.append({
            "filename": safe_name,
            "mime_type": expected_mime,
            "size_bytes": size_bytes,
            "content": content,
        })

    if total_size > MAX_ANNOUNCEMENT_ATTACHMENT_BYTES:
        raise AnnouncementValidationError(
            "Attachments must total 50 MiB or less."
        )
    return validated


def _required_text(value, label, maximum):
    if not isinstance(value, str):
        raise AnnouncementValidationError(f"{label} is required.")
    value = value.strip()
    if not value:
        raise AnnouncementValidationError(f"{label} is required.")
    if len(value) > maximum:
        raise AnnouncementValidationError(
            f"{label} must be {maximum} characters or fewer."
        )
    return value


def _parse_boolean(value):
    if value is True or value == "true":
        return True
    if value is False or value == "false" or value in ("", None):
        return False
    raise AnnouncementValidationError("Choose a valid expiration setting.")


def _utc_now(value):
    if value is None:
        return datetime.now(timezone.utc)
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("The reference time must include a timezone.")
    return value.astimezone(timezone.utc)


def _iso_utc(value):
    return value.isoformat() if value is not None else None


def _matches_signature(file_type, content):
    if file_type == "jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if file_type == "png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if file_type == "webp":
        return (
            len(content) >= 12
            and content.startswith(b"RIFF")
            and content[8:12] == b"WEBP"
        )
    if file_type == "pdf":
        return content.startswith(b"%PDF-")
    return False
