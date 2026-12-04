from dataclasses import dataclass
import re
from typing import Callable
from uuid import UUID

from supabase import ClientOptions, create_client


_MAX_POSTGRES_BIGINT = 9_223_372_036_854_775_807
_DIGEST_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_CONTEXT_FIELDS = frozenset({
    "expected_revision",
    "mutation_id",
    "request_digest",
    "preview_claims",
})


class SettingRegistrationError(ValueError):
    pass


class SettingsStoreUnavailable(RuntimeError):
    pass


class SettingsStoreForbidden(RuntimeError):
    pass


class SettingsStoreValidationError(RuntimeError):
    pass


def _client(settings):
    options = ClientOptions(
        auto_refresh_token=False,
        persist_session=False,
        postgrest_client_timeout=5,
    )
    options.headers["Authorization"] = (
        f"Bearer {settings.supabase_auth_admin_jwt}"
    )
    return create_client(
        settings.supabase_url,
        settings.supabase_secret_key,
        options=options,
    )


def _normalize_actor_id(actor_id):
    try:
        return str(UUID(str(actor_id)))
    except (TypeError, ValueError, AttributeError):
        raise SettingsStoreValidationError(
            "The authenticated actor is invalid."
        ) from None


@dataclass(frozen=True)
class SettingRegistration:
    key: str
    read_rpc: str
    preview_rpc: str
    apply_rpc: str
    validate_value: Callable
    read_arguments: Callable
    preview_arguments: Callable
    apply_arguments: Callable
    validate_read_response: Callable
    validate_apply_response: Callable

    def __post_init__(self):
        if not isinstance(self.key, str) or not self.key:
            raise SettingRegistrationError("A setting registration needs a key.")
        if any(
            not isinstance(name, str) or not name
            for name in (self.read_rpc, self.preview_rpc, self.apply_rpc)
        ):
            raise SettingRegistrationError(
                "A setting registration needs explicit RPC names."
            )
        if not all(callable(value) for value in (
            self.validate_value,
            self.read_arguments,
            self.preview_arguments,
            self.apply_arguments,
            self.validate_read_response,
            self.validate_apply_response,
        )):
            raise SettingRegistrationError(
                "A setting registration needs its feature-owned validators."
            )


class SettingsStore:
    """Dispatch registered settings through their feature-owned RPC boundary."""

    def __init__(self, settings, registrations, *, client_factory=None):
        self._settings = settings
        self._client_factory = client_factory or _client
        self._registrations = {}
        for registration in registrations:
            if not isinstance(registration, SettingRegistration):
                raise SettingRegistrationError(
                    "Settings must be registered with SettingRegistration."
                )
            if registration.key in self._registrations:
                raise SettingRegistrationError(
                    f"Duplicate setting registration: {registration.key}"
                )
            self._registrations[registration.key] = registration

    def _registration(self, key):
        if not isinstance(key, str):
            raise SettingsStoreValidationError("The setting key is invalid.")
        registration = self._registrations.get(key)
        if registration is None:
            raise SettingsStoreValidationError("The setting key is not registered.")
        return registration

    @staticmethod
    def _validated_value(registration, value):
        try:
            return registration.validate_value(value)
        except SettingsStoreValidationError:
            raise
        except Exception:
            raise SettingsStoreValidationError(
                "The setting value is invalid."
            ) from None

    def _rpc(self, name, arguments):
        try:
            response = self._client_factory(self._settings).rpc(
                name,
                arguments,
            ).execute()
        except Exception as exc:
            if getattr(exc, "code", None) == "42501":
                raise SettingsStoreForbidden(
                    "The authenticated actor is not authorized."
                ) from None
            if getattr(exc, "code", None) == "22023":
                raise SettingsStoreValidationError(
                    "The setting value is invalid."
                ) from None
            raise SettingsStoreUnavailable(
                "Settings storage is unavailable."
            ) from None

        data = getattr(response, "data", None)
        if not isinstance(data, dict):
            raise SettingsStoreUnavailable(
                "Settings storage returned an invalid response."
            )
        return data

    def get(self, key, actor_id):
        registration = self._registration(key)
        actor_id = _normalize_actor_id(actor_id)
        data = self._rpc(
            registration.read_rpc,
            registration.read_arguments(actor_id),
        )
        try:
            return registration.validate_read_response(data)
        except Exception:
            raise SettingsStoreUnavailable(
                "Settings storage returned an invalid setting."
            ) from None

    def preview(self, key, actor_id, value):
        registration = self._registration(key)
        actor_id = _normalize_actor_id(actor_id)
        value = self._validated_value(registration, value)
        return self._rpc(
            registration.preview_rpc,
            registration.preview_arguments(actor_id, value),
        )

    @staticmethod
    def _validated_context(context):
        if not isinstance(context, dict) or set(context) != _CONTEXT_FIELDS:
            raise SettingsStoreValidationError(
                "The setting mutation context is invalid."
            )

        revision = context["expected_revision"]
        if (
            type(revision) is not int
            or revision < 0
            or revision > _MAX_POSTGRES_BIGINT
        ):
            raise SettingsStoreValidationError(
                "The setting mutation context is invalid."
            )

        try:
            mutation_id = str(UUID(str(context["mutation_id"])))
        except (TypeError, ValueError, AttributeError):
            raise SettingsStoreValidationError(
                "The setting mutation context is invalid."
            ) from None

        request_digest = context["request_digest"]
        if (
            not isinstance(request_digest, str)
            or not _DIGEST_PATTERN.fullmatch(request_digest)
        ):
            raise SettingsStoreValidationError(
                "The setting mutation context is invalid."
            )

        preview_claims = context["preview_claims"]
        if preview_claims is not None and not isinstance(preview_claims, dict):
            raise SettingsStoreValidationError(
                "The setting mutation context is invalid."
            )

        return {
            "expected_revision": revision,
            "mutation_id": mutation_id,
            "request_digest": request_digest,
            "preview_claims": preview_claims,
        }

    def apply(self, key, actor_id, value, *, context):
        registration = self._registration(key)
        actor_id = _normalize_actor_id(actor_id)
        value = self._validated_value(registration, value)
        context = self._validated_context(context)
        result = self._rpc(
            registration.apply_rpc,
            registration.apply_arguments(actor_id, value, context),
        )

        try:
            return registration.validate_apply_response(result)
        except Exception:
            raise SettingsStoreUnavailable(
                "Settings storage returned an invalid mutation."
            ) from None
