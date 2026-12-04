"""Privacy Notice: Super Admin management and the public current notice."""

import time
from uuid import UUID

from flask import current_app, request
from flask_login import current_user

from .audit_retention import (
    CSRF_FIELD,
    _parse_integer,
    _parse_revision,
    _reauthenticate_and_sign_out,
    _request_form,
    _response,
    log_settings_audit_security_attempt,
)
from .privacy_notice_store import normalize_body, request_digest
from .store import (
    SettingsStoreForbidden,
    SettingsStoreUnavailable,
    SettingsStoreValidationError,
)


SETTINGS_PATH = "/api/superadmin/settings/privacy-notice"
PUBLIC_PATH = "/api/public/privacy-notice"
PAGE_PATH = "/privacy-notice"
HISTORY_PAGE_SIZE = 20
# 20,000 characters, each at most 12 bytes once URL-encoded, plus the fields.
MAX_DRAFT_REQUEST_BYTES = 256 * 1024
_INVALID = "The Privacy Notice request is invalid."
_CONFLICTS = {
    "stale_revision": "The Privacy Notice changed elsewhere. Nothing was saved.",
    "no_draft": "There is no saved draft to publish. Reload before trying again.",
    "mutation_id_reused": "This request was already used. Reload before trying again.",
}


class PublicNoticeCache:
    """Bounds how often anonymous traffic can reach storage, per worker."""

    def __init__(self, ttl=10, clock=time.monotonic):
        self._ttl = ttl
        self._clock = clock
        self.clear()

    def clear(self):
        self._entry = (None, 0.0, None)

    def read(self, store):
        cached_store, expires, value = self._entry
        now = self._clock()
        if cached_store is store and now < expires:
            return value
        value = store.read_public()  # A failure raises and is not cached.
        self._entry = (store, now + self._ttl, value)
        return value


def _invalid():
    log_settings_audit_security_attempt("invalid_input")
    return _response(error=_INVALID, status=400)


def _run(operation):
    store = current_app.extensions.get("icare_privacy_notice_store")
    try:
        if store is None:
            raise SettingsStoreUnavailable("No store.")
        return operation(store)
    except SettingsStoreForbidden:
        log_settings_audit_security_attempt("unauthorized")
        return _response(error="This request is not authorized.", status=403)
    except SettingsStoreValidationError:
        return _invalid()
    except Exception:
        log_settings_audit_security_attempt("storage_failed")
        return _response(error="Settings are unavailable right now.", status=503)


def _write_result(result):
    if result.get("status") == "conflict":
        code = result.get("code")
        log_settings_audit_security_attempt(
            "conflicting_mutation_replay"
            if code == "mutation_id_reused" else "stale_revision"
        )
        return _response(
            error=_CONFLICTS.get(code, _CONFLICTS["stale_revision"]), status=409
        )
    return _response(data={
        key: value for key, value in result.items() if key != "status"
    })


def register_privacy_notice_routes(app, react_page_response):
    app.extensions["icare_privacy_notice_cache"] = PublicNoticeCache()

    @app.get(PAGE_PATH)
    def privacy_notice_page():
        return react_page_response(
            "Privacy Notice | ICARE", body_class="public-page"
        )

    @app.get(PUBLIC_PATH)
    def public_privacy_notice_api():
        def read(store):
            published = current_app.extensions[
                "icare_privacy_notice_cache"
            ].read(store)
            if published is None:
                return _response(
                    error="No Privacy Notice has been published yet.",
                    status=404,
                )
            return _response(data={**published, "title": "Privacy Notice"})

        return _run(read)

    @app.get(SETTINGS_PATH)
    def superadmin_privacy_notice_api():
        if request.args:
            return _invalid()
        actor_id = str(current_user.id)
        return _run(lambda store: _response(data=store.get(actor_id)))

    @app.post(f"{SETTINGS_PATH}/draft")
    def superadmin_privacy_notice_draft_api():
        form, error = _request_form(
            frozenset({"body", "expected_revision", "mutation_id", CSRF_FIELD}),
            max_bytes=MAX_DRAFT_REQUEST_BYTES,
        )
        if error is not None:
            return error
        try:
            body = normalize_body(form["body"])
            revision = _parse_revision(form["expected_revision"])
            mutation_id = str(UUID(form["mutation_id"]))
        except (SettingsStoreValidationError, ValueError):
            return _invalid()

        actor_id = str(current_user.id)
        return _run(lambda store: _write_result(store.save_draft(
            actor_id, body,
            expected_revision=revision,
            mutation_id=mutation_id,
            request_digest=request_digest(actor_id, "draft", body, revision),
        )))

    @app.post(f"{SETTINGS_PATH}/publish")
    def superadmin_privacy_notice_publish_api():
        form, error = _request_form(frozenset(
            {"expected_revision", "mutation_id", "password", CSRF_FIELD}
        ))
        if error is not None:
            return error
        try:
            revision = _parse_revision(form["expected_revision"])
            mutation_id = str(UUID(form["mutation_id"]))
            password = form["password"]
            if not password or len(password) > 1024:
                raise ValueError
        except (SettingsStoreValidationError, ValueError):
            return _invalid()

        actor_id = str(current_user.id)
        confirmed, error = _reauthenticate_and_sign_out(
            current_app.extensions.get("icare_auth_provider"), actor_id, password
        )
        if not confirmed:
            return error
        def publish(store):
            result = store.publish(
                actor_id,
                expected_revision=revision,
                mutation_id=mutation_id,
                request_digest=request_digest(actor_id, "publish", "", revision),
            )
            current_app.extensions["icare_privacy_notice_cache"].clear()
            return _write_result(result)

        return _run(publish)

    @app.get(f"{SETTINGS_PATH}/versions")
    def superadmin_privacy_notice_versions_api():
        cursor = request.args.get("cursor")
        if set(request.args) - {"cursor"} or len(request.args.getlist("cursor")) > 1:
            return _invalid()
        try:
            before = None if cursor is None else _parse_integer(
                cursor, minimum=1, maximum=2**31 - 1
            )
        except SettingsStoreValidationError:
            return _invalid()
        actor_id = str(current_user.id)

        def read(store):
            rows = store.list_versions(actor_id, before, HISTORY_PAGE_SIZE + 1)
            page = rows[:HISTORY_PAGE_SIZE]
            return _response(data={
                "versions": page,
                "next_cursor": page[-1]["version"] if len(rows) > len(page) else None,
            })

        return _run(read)

    @app.get(f"{SETTINGS_PATH}/versions/<version_id>")
    def superadmin_privacy_notice_version_api(version_id):
        try:
            version = _parse_integer(version_id, minimum=1, maximum=2**31 - 1)
        except SettingsStoreValidationError:
            return _invalid()
        if request.args:
            return _invalid()
        actor_id = str(current_user.id)

        def read(store):
            published = store.get_version(actor_id, version)
            if published is None:
                return _response(error="That version does not exist.", status=404)
            return _response(data=published)

        return _run(read)
