from dataclasses import dataclass, field
import os
import re
import secrets
from typing import Mapping
from urllib.parse import urlsplit


class AppConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True)
class RuntimeSettings:
    environment: str
    secret_key: str = field(repr=False)
    debug: bool
    supabase_url: str | None
    supabase_publishable_key: str | None
    supabase_secret_key: str | None = field(repr=False)
    supabase_auth_admin_jwt: str | None = field(repr=False)
    redis_url: str | None = field(repr=False)
    trusted_hosts: tuple[str, ...]
    environment_is_default: bool = False

    @classmethod
    def from_environment(
        cls,
        environ: Mapping[str, str] | None = None,
    ) -> "RuntimeSettings":
        values = environ if environ is not None else os.environ
        environment_is_default = "APP_ENV" not in values
        environment = values.get("APP_ENV", "development").strip().lower()
        if environment not in {"development", "test", "production"}:
            raise AppConfigurationError(
                "APP_ENV must be development, test, or production"
            )

        flask_secret_key = values.get("FLASK_SECRET_KEY", "").strip()
        if flask_secret_key and _is_placeholder(flask_secret_key):
            raise AppConfigurationError(
                "FLASK_SECRET_KEY must not contain an example placeholder"
            )
        if not flask_secret_key:
            if environment == "production":
                raise AppConfigurationError(
                    "FLASK_SECRET_KEY is required in production"
                )
            flask_secret_key = secrets.token_urlsafe(32)
        if len(flask_secret_key) < 32:
            raise AppConfigurationError(
                "FLASK_SECRET_KEY must contain at least 32 characters"
            )

        debug_value = values.get("FLASK_DEBUG", "").strip().lower()
        if debug_value not in {"", "0", "1", "false", "true", "no", "yes"}:
            raise AppConfigurationError(
                "FLASK_DEBUG must be a boolean value"
            )
        debug = debug_value in {"1", "true", "yes"}
        if environment == "production" and debug:
            raise AppConfigurationError("FLASK_DEBUG must be disabled in production")

        trusted_hosts = _parse_trusted_hosts(
            values.get("FLASK_TRUSTED_HOSTS", "")
        )
        if environment == "production" and not trusted_hosts:
            raise AppConfigurationError(
                "FLASK_TRUSTED_HOSTS is required in production"
            )

        redis_url = _optional_value(values, "REDIS_URL")
        if environment == "production" and not redis_url:
            raise AppConfigurationError(
                "REDIS_URL is required for server-side sessions in production"
            )
        if redis_url:
            _validate_redis_url(redis_url, environment)

        supabase_url = _optional_value(values, "SUPABASE_URL")
        publishable_key = _optional_value(values, "SUPABASE_PUBLISHABLE_KEY")
        supabase_secret_key = _optional_value(values, "SUPABASE_SECRET_KEY")
        auth_admin_jwt = _optional_value(values, "SUPABASE_AUTH_ADMIN_JWT")
        supabase_values = (
            supabase_url,
            publishable_key,
            supabase_secret_key,
            auth_admin_jwt,
        )

        if any(supabase_values) and not all(supabase_values):
            raise AppConfigurationError(
                "SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, SUPABASE_SECRET_KEY, "
                "and SUPABASE_AUTH_ADMIN_JWT must be configured together"
            )
        if environment == "production" and not all(supabase_values):
            raise AppConfigurationError(
                "Supabase URL, publishable key, secret key, and Auth Admin JWT "
                "are required in production"
            )

        if all(supabase_values):
            _validate_supabase_url(supabase_url, environment)
            if (
                _is_placeholder(publishable_key)
                or _is_placeholder(supabase_secret_key)
                or _is_placeholder(auth_admin_jwt)
            ):
                raise AppConfigurationError(
                    "Supabase credentials must not contain example placeholders"
                )
            if not publishable_key.startswith("sb_publishable_"):
                raise AppConfigurationError(
                    "SUPABASE_PUBLISHABLE_KEY must be a publishable key"
                )
            if not supabase_secret_key.startswith("sb_secret_"):
                raise AppConfigurationError(
                    "SUPABASE_SECRET_KEY must be a secret key"
                )
            if publishable_key == supabase_secret_key:
                raise AppConfigurationError(
                    "SUPABASE_SECRET_KEY must differ from the publishable key"
                )
            if (
                not auth_admin_jwt.startswith("eyJ")
                or auth_admin_jwt.count(".") != 2
            ):
                raise AppConfigurationError(
                    "SUPABASE_AUTH_ADMIN_JWT must be a JWT"
                )

        return cls(
            environment=environment,
            secret_key=flask_secret_key,
            debug=debug,
            supabase_url=supabase_url,
            supabase_publishable_key=publishable_key,
            supabase_secret_key=supabase_secret_key,
            supabase_auth_admin_jwt=auth_admin_jwt,
            redis_url=redis_url,
            trusted_hosts=trusted_hosts,
            environment_is_default=environment_is_default,
        )

    @property
    def supabase_configured(self) -> bool:
        return all(
            (
                self.supabase_url,
                self.supabase_publishable_key,
                self.supabase_secret_key,
                self.supabase_auth_admin_jwt,
            )
        )

    @property
    def flask_config(self) -> dict[str, object]:
        return {
            "SECRET_KEY": self.secret_key,
            "APP_ENV": self.environment,
            "DEBUG": self.debug,
            "SUPABASE_URL": self.supabase_url,
            "SUPABASE_PUBLISHABLE_KEY": self.supabase_publishable_key,
            "SUPABASE_CONFIGURED": self.supabase_configured,
            "SESSION_COOKIE_NAME": "icare_session",
            "SESSION_COOKIE_HTTPONLY": True,
            "SESSION_COOKIE_SECURE": self.environment == "production",
            "SESSION_COOKIE_SAMESITE": "Lax",
            "TRUSTED_HOSTS": list(self.trusted_hosts) or None,
        }


def _optional_value(environ: Mapping[str, str], name: str) -> str | None:
    value = environ.get(name, "").strip()
    return value or None


def _is_placeholder(value: str) -> bool:
    lowered = value.lower()
    return any(
        marker in lowered
        for marker in ("replace_with", "your_", "change_me", "placeholder")
    )


def _parse_trusted_hosts(value: str) -> tuple[str, ...]:
    hosts = tuple(
        host.strip().lower() for host in value.split(",") if host.strip()
    )
    for host in hosts:
        hostname = host[1:] if host.startswith(".") else host
        labels = hostname.split(".")
        if not hostname or any(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) is None
            for label in labels
        ):
            raise AppConfigurationError(
                "FLASK_TRUSTED_HOSTS must contain hostnames, not URLs or paths"
            )
    return hosts


def _validate_supabase_url(url: str, environment: str) -> None:
    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise AppConfigurationError("SUPABASE_URL is invalid") from exc

    is_local = hostname in {"localhost", "127.0.0.1", "::1"}
    if not hostname or parsed.scheme not in {"http", "https"}:
        raise AppConfigurationError("SUPABASE_URL must be an absolute HTTP(S) URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise AppConfigurationError(
            "SUPABASE_URL must not include credentials, a query, or a fragment"
        )
    if parsed.path not in {"", "/"}:
        raise AppConfigurationError("SUPABASE_URL must not include a path")
    if parsed.scheme != "https" and not (
        is_local and environment in {"development", "test"}
    ):
        raise AppConfigurationError(
            "Remote SUPABASE_URL values must use HTTPS"
        )
    if port is not None and not 1 <= port <= 65535:
        raise AppConfigurationError("SUPABASE_URL contains an invalid port")


def _validate_redis_url(url: str, environment: str) -> None:
    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise AppConfigurationError("REDIS_URL is invalid") from exc

    if parsed.scheme not in {"redis", "rediss"} or not hostname:
        raise AppConfigurationError(
            "REDIS_URL must be an absolute redis:// or rediss:// URL"
        )
    if parsed.query or parsed.fragment:
        raise AppConfigurationError(
            "REDIS_URL must not include a query or fragment"
        )
    if parsed.path not in {"", "/"} and re.fullmatch(r"/[0-9]+", parsed.path) is None:
        raise AppConfigurationError(
            "REDIS_URL path must be a numeric database index"
        )
    if port is not None and not 1 <= port <= 65535:
        raise AppConfigurationError("REDIS_URL contains an invalid port")
    if environment == "production" and parsed.scheme != "rediss":
        raise AppConfigurationError("Production REDIS_URL must use TLS")
