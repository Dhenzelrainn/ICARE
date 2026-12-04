"""The signed-in Super Admin's own profile, photos, password, and deactivation.

Contact values are personal data: never log them or put them in error messages.
"""

import io
import json
import re
import unicodedata
from uuid import uuid4

from flask import current_app, flash, request, session
from flask_login import current_user, logout_user
from PIL import Image, ImageOps
from werkzeug.exceptions import BadRequest, RequestEntityTooLarge

from core.api_response import api_response, reject_duplicate_keys
from core.auth import (
    AuthenticationRejected,
    AuthenticationUnavailable,
    validate_csrf_token,
)
from core.service_client import service_client
from roles.superadmin.settings.audit_retention import _reauthenticate_and_sign_out


ACCOUNT_PATH = "/api/superadmin/account"
PHOTO_PATH = f"{ACCOUNT_PATH}/photo"
COVER_PATH = f"{ACCOUNT_PATH}/cover"
PHOTO_BUCKET = "superadmin-profile-photos"
MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_REQUEST_BYTES = 2 * MAX_PHOTO_BYTES + 64 * 1024
MAX_JSON_BYTES = 8 * 1024
MIN_PASSWORD_LENGTH = 8
# Supabase Auth hashes with bcrypt, which reads only the first 72 bytes.
MAX_PASSWORD_BYTES = 72
MIN_PHOTO_SIDE = 32
MAX_PHOTO_SIDE = 8192
MAX_PHOTO_PIXELS = 40_000_000
# Longest stored side of each image.
_IMAGE_SIDES = {"photo": 1024, "cover": 1600}

_PHOTO_TYPES = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}
_NAME_FIELDS = ("first_name", "middle_name", "last_name")
_TEXT_FIELDS = (*_NAME_FIELDS, "contact_number", "contact_email")
_FORM_FIELDS = frozenset({
    "csrf_token", "version", "photo_action", "cover_action", *_TEXT_FIELDS,
})
_PHOTO_ACTIONS = frozenset({"keep", "replace", "remove"})
_VERSION_PATTERN = re.compile(r"^[0-9]{1,15}$")
_PHONE_PATTERN = re.compile(r"^\+?[0-9 ()-]+$")
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_TOO_LARGE = "Choose a photo of 5 MB or smaller."
_UNREADABLE_PHOTO = "Choose a JPEG, PNG, or WebP photo that opens correctly."
_UNAVAILABLE = "Your account is unavailable right now."
_UNSUPPORTED = "The request contains unsupported or missing fields."
_PASSWORD_UNAVAILABLE = "The password could not be changed right now."


class AccountUnavailable(RuntimeError):
    pass


class AccountForbidden(RuntimeError):
    pass


class AccountConflict(RuntimeError):
    pass


class AccountLastSuperAdmin(RuntimeError):
    pass


class AccountValidationError(ValueError):
    pass


class SuperAdminAccountStore:
    def __init__(self, settings, client_factory=None):
        self._settings = settings
        self._client_factory = client_factory or service_client

    def _client(self):
        return self._client_factory(self._settings)

    def _rpc(self, name, arguments):
        try:
            return self._client().rpc(name, arguments).execute().data
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code == "42501":
                raise AccountForbidden() from None
            if code == "P0001":
                raise AccountConflict() from None
            if code == "P0002":
                raise AccountLastSuperAdmin() from None
            raise AccountUnavailable() from None

    def _bucket(self, operation):
        try:
            return operation(self._client().storage.from_(PHOTO_BUCKET))
        except Exception:
            raise AccountUnavailable() from None

    @staticmethod
    def _account(row):
        if (
            not isinstance(row, dict)
            or set(row) != {*_TEXT_FIELDS, "photo_path", "cover_path", "version"}
            or any(not isinstance(row[field], str) for field in _TEXT_FIELDS)
            or any(
                not isinstance(row[f"{kind}_path"], (str, type(None)))
                for kind in _IMAGE_SIDES
            )
            or type(row["version"]) is not int
        ):
            raise AccountUnavailable()
        return row

    def get(self, actor_id):
        return self._account(
            self._rpc("get_superadmin_account", {"p_actor_id": actor_id})
        )

    def _upload(self, actor_id, image):
        content, mime_type, extension = image
        object_path = f"{actor_id}/{uuid4()}{extension}"
        # Queued for cleanup until the save claims it, so a failed or stale
        # save never needs to guess whether deleting it is safe.
        self._rpc(
            "stage_superadmin_photo",
            {"p_actor_id": actor_id, "p_object_path": object_path},
        )
        self._bucket(lambda bucket: bucket.upload(
            object_path,
            content,
            {"content-type": mime_type, "upsert": "false"},
        ))
        return object_path

    def save(self, actor_id, version, fields, images):
        """``images`` maps "photo" and "cover" to (action, prepared or None)."""
        arguments = {
            "p_actor_id": actor_id,
            "p_expected_version": version,
            **{f"p_{field}": fields[field] for field in _TEXT_FIELDS},
        }
        for kind, (action, image) in images.items():
            arguments[f"p_{kind}_action"] = action
            arguments[f"p_{kind}_path"] = (
                None if image is None else self._upload(actor_id, image)
            )
        account = self._account(
            self._rpc("save_superadmin_account", arguments)
        )
        self._clean_up(actor_id)
        return account

    def deactivate(self, actor_id):
        self._rpc("deactivate_superadmin_account", {"p_actor_id": actor_id})

    def _clean_up(self, actor_id):
        """Delete unreferenced photos. Whatever fails stays queued for next time."""
        try:
            paths = self._rpc(
                "list_superadmin_photo_cleanup", {"p_actor_id": actor_id}
            )
            if paths:
                self._bucket(lambda bucket: bucket.remove(paths))
                self._rpc(
                    "finish_superadmin_photo_cleanup",
                    {"p_actor_id": actor_id, "p_object_paths": paths},
                )
        except Exception:
            current_app.logger.warning("Super Admin photo cleanup was postponed")

    def read_image(self, actor_id, kind):
        path = self.get(actor_id)[f"{kind}_path"]
        if path is None:
            return None
        mime_type = next(
            (mime for mime, extension in _PHOTO_TYPES.values()
             if path.endswith(extension)),
            None,
        )
        if mime_type is None:
            raise AccountUnavailable()
        return self._bucket(lambda bucket: bucket.download(path)), mime_type


def prepare_photo(content, longest_side=_IMAGE_SIDES["photo"]):
    """Validate the decoded image and re-encode it without its metadata."""
    if not content:
        raise AccountValidationError(_UNREADABLE_PHOTO)
    try:
        image = Image.open(io.BytesIO(content), formats=list(_PHOTO_TYPES))
        image_format = image.format
        width, height = image.size
        if (
            min(width, height) < MIN_PHOTO_SIDE
            or max(width, height) > MAX_PHOTO_SIDE
            or width * height > MAX_PHOTO_PIXELS
        ):
            raise AccountValidationError(
                f"Choose a photo between {MIN_PHOTO_SIDE} and {MAX_PHOTO_SIDE} "
                "pixels on each side, up to 40 megapixels."
            )
        image.load()
        image = ImageOps.exif_transpose(image)
        transparent = image_format != "JPEG" and image.has_transparency_data
        image = image.convert("RGBA" if transparent else "RGB")
        image.info = {}
        image.thumbnail((longest_side, longest_side))
        output = io.BytesIO()
        image.save(output, image_format)
    except AccountValidationError:
        raise
    except Exception:
        raise AccountValidationError(_UNREADABLE_PHOTO) from None
    mime_type, extension = _PHOTO_TYPES[image_format]
    return output.getvalue(), mime_type, extension


def _text_values(form):
    values = {field: form[field].strip() for field in _TEXT_FIELDS}
    if any(
        unicodedata.category(character) in {"Cc", "Cs", "Zl", "Zp"}
        for value in values.values()
        for character in value
    ):
        raise AccountValidationError("Remove line breaks and control characters.")
    if any(len(values[field]) > 60 for field in _NAME_FIELDS):
        raise AccountValidationError(
            "Each part of your name must be 60 characters or fewer."
        )
    number = values["contact_number"]
    if number and (
        len(number) > 32
        or not _PHONE_PATTERN.fullmatch(number)
        or not 7 <= sum(character.isdigit() for character in number) <= 15
    ):
        raise AccountValidationError(
            "Enter a contact number with 7 to 15 digits. You may use +, spaces, "
            "parentheses, and hyphens."
        )
    email = values["contact_email"]
    if email and (len(email) > 254 or not _EMAIL_PATTERN.fullmatch(email)):
        raise AccountValidationError(
            "Enter a contact email such as name@example.com."
        )
    return values


def _parse_update():
    """Return (version, fields, images) or raise."""
    request.max_content_length = MAX_REQUEST_BYTES
    if request.args or request.mimetype != "multipart/form-data":
        raise AccountValidationError(_UNSUPPORTED)
    form, files = request.form, request.files
    try:
        validate_csrf_token()
    except BadRequest:
        raise AccountValidationError("Invalid or missing CSRF token.") from None
    if (
        set(form) != _FORM_FIELDS
        or any(len(form.getlist(name)) != 1 for name in form)
        or set(files) - set(_IMAGE_SIDES)
        or any(len(files.getlist(name)) > 1 for name in files)
        or not _VERSION_PATTERN.fullmatch(form["version"])
        or any(
            form[f"{kind}_action"] not in _PHOTO_ACTIONS
            or (form[f"{kind}_action"] == "replace") != (kind in files)
            for kind in _IMAGE_SIDES
        )
    ):
        raise AccountValidationError(_UNSUPPORTED)
    fields = _text_values(form)
    images = {}
    for kind, longest_side in _IMAGE_SIDES.items():
        image = None
        if kind in files:
            content = files[kind].stream.read(MAX_PHOTO_BYTES + 1)
            if len(content) > MAX_PHOTO_BYTES:
                raise RequestEntityTooLarge()
            image = prepare_photo(content, longest_side)
        images[kind] = (form[f"{kind}_action"], image)
    return int(form["version"]), fields, images


def _json_body(*expected_fields):
    """Return a CSRF-checked JSON body holding exactly these text values."""
    request.max_content_length = MAX_JSON_BYTES
    try:
        validate_csrf_token(
            submitted_token=request.headers.get("X-CSRF-Token", "")
        )
    except BadRequest:
        raise AccountValidationError("Invalid or missing CSRF token.") from None
    if request.args or request.mimetype != "application/json":
        raise AccountValidationError(_UNSUPPORTED)
    try:
        body = json.loads(
            request.get_data(cache=False),
            object_pairs_hook=reject_duplicate_keys,
        )
    except (ValueError, RecursionError, RequestEntityTooLarge):
        raise AccountValidationError(_UNSUPPORTED) from None
    if (
        not isinstance(body, dict)
        or set(body) != set(expected_fields)
        or any(
            not isinstance(value, str) or not 1 <= len(value) <= 1024
            for value in body.values()
        )
    ):
        raise AccountValidationError("Fill in every password field.")
    return body


def _confirm_password(password):
    """Return a refusing response, or None once the password is confirmed."""
    confirmed, error = _reauthenticate_and_sign_out(
        current_app.extensions.get("icare_auth_provider"),
        str(current_user.id),
        password,
    )
    if confirmed:
        return None
    if error.status_code == 403:
        return api_response(error="Your password is not correct.", status=403)
    return error


def _end_session(message):
    provider = current_app.extensions.get("icare_auth_provider")
    access_token = session.get("access_token")
    refresh_token = session.get("refresh_token")
    store = current_app.extensions.get("icare_activity_store")
    activity_session = session.get("activity_session_id")
    if store is not None and activity_session:
        try:
            store.close_session(
                activity_session,
                str(current_user.id),
                remote=False,
                reason="manual_logout",
            )
        except Exception:
            current_app.logger.warning("Could not record a portal logout")
    if hasattr(current_app.session_interface, "regenerate"):
        current_app.session_interface.regenerate(session)
    logout_user()
    session.clear()
    if provider and access_token and refresh_token:
        try:
            provider.sign_out(access_token, refresh_token)
        except Exception:
            pass
    flash(message, "info")
    return api_response(data={"signed_out": True})


def _public(account):
    return {
        "username": current_user.username,
        "role": current_user.role,
        **{field: account[field] for field in _TEXT_FIELDS},
        "has_photo": account["photo_path"] is not None,
        "has_cover": account["cover_path"] is not None,
        "version": account["version"],
    }


def _run(operation):
    store = current_app.extensions.get("icare_superadmin_account_store")
    if store is not None:
        try:
            return operation(store, str(current_user.id))
        except AccountForbidden:
            return api_response(error="This request is not authorized.", status=403)
        except AccountConflict:
            return api_response(
                error="Your account changed somewhere else. Reload the page, "
                "then save again.",
                status=409,
            )
        except AccountLastSuperAdmin:
            return api_response(
                error="You are the only active Super Admin. Another Super Admin "
                "must be active before you can deactivate this account.",
                status=409,
            )
        except AccountUnavailable:
            pass
    current_app.logger.warning("Super Admin account storage is unavailable")
    return api_response(error=_UNAVAILABLE, status=503)


def register_superadmin_account_routes(app):
    @app.get(ACCOUNT_PATH)
    def superadmin_account_api():
        return _run(lambda store, actor_id: api_response(
            data=_public(store.get(actor_id))
        ))

    @app.put(ACCOUNT_PATH)
    def superadmin_account_update_api():
        try:
            update = _parse_update()
        except RequestEntityTooLarge:
            return api_response(error=_TOO_LARGE, status=413)
        except AccountValidationError as exc:
            return api_response(error=str(exc), status=400)
        except BadRequest:
            return api_response(error=_UNSUPPORTED, status=400)
        return _run(lambda store, actor_id: api_response(
            data=_public(store.save(actor_id, *update))
        ))

    def serve_image(kind):
        def respond(store, actor_id):
            image = store.read_image(actor_id, kind)
            if image is None:
                return api_response(error="No image is saved.", status=404)
            content, mime_type = image
            response = current_app.response_class(content, mimetype=mime_type)
            response.headers["Cache-Control"] = "no-store"
            return response

        return _run(respond)

    @app.get(PHOTO_PATH)
    def superadmin_account_photo_api():
        return serve_image("photo")

    @app.get(COVER_PATH)
    def superadmin_account_cover_api():
        return serve_image("cover")

    @app.post(f"{ACCOUNT_PATH}/password")
    def superadmin_account_password_api():
        try:
            body = _json_body(
                "current_password", "new_password", "confirm_password"
            )
        except AccountValidationError as exc:
            return api_response(error=str(exc), status=400)
        new_password = body["new_password"]
        if (
            len(new_password) < MIN_PASSWORD_LENGTH
            or len(new_password.encode("utf-8", "replace")) > MAX_PASSWORD_BYTES
        ):
            return api_response(
                error="Use a new password of 8 to 72 characters.", status=400
            )
        if new_password != body["confirm_password"]:
            return api_response(
                error="The new passwords do not match.", status=400
            )
        if new_password == body["current_password"]:
            return api_response(
                error="Choose a password different from your current one.",
                status=400,
            )
        refused = _confirm_password(body["current_password"])
        if refused is not None:
            return refused
        provider = current_app.extensions["icare_auth_provider"]
        try:
            provider.set_password(str(current_user.id), new_password)
        except AuthenticationRejected:
            return api_response(
                error="Choose a different new password.", status=400
            )
        except AuthenticationUnavailable:
            return api_response(error=_PASSWORD_UNAVAILABLE, status=503)
        return _end_session("Password changed. Sign in with your new password.")

    @app.post(f"{ACCOUNT_PATH}/deactivate")
    def superadmin_account_deactivate_api():
        try:
            body = _json_body("password")
        except AccountValidationError as exc:
            return api_response(error=str(exc), status=400)
        refused = _confirm_password(body["password"])
        if refused is not None:
            return refused

        def deactivate(store, actor_id):
            store.deactivate(actor_id)
            return _end_session("Your account is deactivated.")

        return _run(deactivate)
