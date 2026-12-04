"""Boundary validation and the only RPCs the Privacy Notice may call.

Error messages never include provider detail or notice text.
"""

import hashlib
import json

from .store import (
    SettingsStoreForbidden,
    SettingsStoreUnavailable,
    SettingsStoreValidationError,
    _client,
    _normalize_actor_id,
)


MAX_BODY_LENGTH = 20_000


def normalize_body(value):
    """Return the plain text to store, with one kind of line ending."""
    if not isinstance(value, str):
        raise ValueError("The notice must be text.")
    body = value.replace("\r\n", "\n").replace("\r", "\n")
    if not body.strip() or len(body) > MAX_BODY_LENGTH or "\x00" in body:
        raise ValueError("Enter a notice of 1 to 20,000 characters.")
    body.encode("utf-8")  # Lone surrogates raise a ValueError subclass.
    return body


def request_digest(actor_id, action, body, expected_revision):
    return hashlib.sha256(json.dumps(
        [actor_id, "privacy_notice", action, body, expected_revision],
        separators=(",", ":"),
    ).encode("utf-8")).hexdigest()


def _fields(data, **types):
    """Keep exactly the named fields, each of the named type."""
    if not isinstance(data, dict) or any(
        type(data.get(name)) is not kind for name, kind in types.items()
    ):
        raise SettingsStoreUnavailable("Invalid storage response.")
    return {name: data[name] for name in types}


def _publication(data):
    return _fields(data, version=int, published_at=str, body=str)


class PrivacyNoticeStore:
    def __init__(self, settings, client_factory=None):
        self._settings = settings
        self._client_factory = client_factory or _client

    def _rpc(self, name, arguments):
        try:
            response = self._client_factory(self._settings).rpc(
                name, arguments
            ).execute()
        except Exception as exc:
            code = getattr(exc, "code", None)
            if code == "42501":
                raise SettingsStoreForbidden("Not authorized.") from None
            if code == "22023":
                raise SettingsStoreValidationError("Invalid request.") from None
            raise SettingsStoreUnavailable("Storage is unavailable.") from None
        return getattr(response, "data", None)

    def read_public(self):
        data = self._rpc("read_public_privacy_notice", {})
        return None if data is None else _publication(data)

    def get(self, actor_id):
        data = self._rpc(
            "get_privacy_notice",
            {"p_actor_id": _normalize_actor_id(actor_id)},
        )
        revision = _fields(data, revision=int)["revision"]
        draft = data.get("draft_body")
        published = data.get("published")
        if draft is not None and not isinstance(draft, str):
            raise SettingsStoreUnavailable("Invalid storage response.")
        return {
            "revision": revision,
            "draft_body": draft,
            "published": None if published is None else _publication(published),
        }

    def list_versions(self, actor_id, before_version, limit):
        data = self._rpc("list_privacy_notice_versions", {
            "p_actor_id": _normalize_actor_id(actor_id),
            "p_before_version": before_version,
            "p_limit": limit,
        })
        if not isinstance(data, list):
            raise SettingsStoreUnavailable("Invalid storage response.")
        return [_fields(row, version=int, published_at=str) for row in data]

    def get_version(self, actor_id, version):
        data = self._rpc("get_privacy_notice_version", {
            "p_actor_id": _normalize_actor_id(actor_id),
            "p_version": version,
        })
        return None if data is None else _publication(data)

    def _write(self, name, actor_id, arguments, result_types):
        data = self._rpc(name, {
            "p_actor_id": _normalize_actor_id(actor_id),
            **{f"p_{key}": value for key, value in arguments.items()},
        })
        if isinstance(data, dict) and data.get("status") == "conflict":
            return data
        if not isinstance(data, dict) or data.get("status") != "ok":
            raise SettingsStoreUnavailable("Invalid storage response.")
        return {"status": "ok", **_fields(data, **result_types)}

    def save_draft(self, actor_id, body, **context):
        return self._write(
            "save_privacy_notice_draft", actor_id,
            {"body": body, **context},
            {"changed": bool, "revision": int},
        )

    def publish(self, actor_id, **context):
        return self._write(
            "publish_privacy_notice", actor_id, context,
            {"changed": bool, "revision": int, "version": int},
        )
