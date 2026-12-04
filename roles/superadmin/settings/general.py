import re
from datetime import datetime

from flask import current_app, jsonify, request
from core.app_config import RuntimeSettings


_IANA_TIMEZONE_NAME = re.compile(
    r"^[A-Za-z][A-Za-z0-9._+-]*(?:/[A-Za-z0-9._+-]+)+$"
)
_WINDOWS_TIMEZONE_NAME = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9 .()'-]* (?:Standard|Daylight) Time$"
)
_UTC_OFFSET_NAME = re.compile(
    r"^UTC[+-](?:[01]?[0-9]|2[0-3])(?::[0-5][0-9])?$"
)


def _reliable_timezone_name(name):
    if not isinstance(name, str):
        return None
    normalized_name = name.strip()
    if not normalized_name:
        return None
    if normalized_name.upper() in {"UTC", "GMT", "COORDINATED UNIVERSAL TIME"}:
        return normalized_name
    if (
        _IANA_TIMEZONE_NAME.fullmatch(normalized_name)
        or _WINDOWS_TIMEZONE_NAME.fullmatch(normalized_name)
        or _UTC_OFFSET_NAME.fullmatch(normalized_name)
    ):
        return normalized_name
    return None


def _system_timezone_name():
    try:
        local_time = datetime.now().astimezone()
        timezone = local_time.tzinfo
        if timezone is None:
            return None
        name = getattr(timezone, "key", None)
        if not isinstance(name, str) or not name.strip():
            name = timezone.tzname(local_time)
    except (OSError, OverflowError, TypeError, ValueError):
        return None
    return _reliable_timezone_name(name)


def read_general_settings(settings):
    if not isinstance(settings, RuntimeSettings):
        return None

    environment_source = (
        "system_default"
        if settings.environment_is_default
        else "runtime_configuration"
    )
    timezone_name = _system_timezone_name()
    return {
        "application_name": {
            "value": "iCare",
            "source": "product_identity",
        },
        "application_version": {
            "value": None,
            "source": "not_configured",
        },
        "environment": {
            "value": settings.environment,
            "source": environment_source,
        },
        "system_timezone": {
            "value": timezone_name,
            "source": "system_default" if timezone_name else "not_configured",
        },
        "language": {
            "value": "en",
            "display_name": "English",
            "source": "document_default",
        },
        "date_format": {
            "value": None,
            "source": "not_configured",
        },
        "time_format": {
            "value": None,
            "source": "not_configured",
        },
    }


def _response(*, data=None, error=None, status=200):
    response = jsonify({"error": error} if error else {"data": data})
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    return response


def register_superadmin_general_settings_routes(app):
    path = "/api/superadmin/settings/general"

    @app.after_request
    def prevent_general_settings_caching(response):
        if request.path == path:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get(path)
    def superadmin_general_settings_api():
        if request.args:
            return _response(
                error="The request contains unsupported query parameters.",
                status=400,
            )

        settings = current_app.extensions.get("icare_runtime_settings")
        data = read_general_settings(settings)
        if data is None:
            current_app.logger.warning(
                "Super Admin General Settings metadata is unavailable"
            )
            return _response(
                error="General settings are unavailable right now.",
                status=503,
            )
        return _response(data=data)
