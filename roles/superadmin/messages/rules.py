import re
from uuid import UUID


DEFAULT_PAGE_SIZE = 20
PAGE_SIZE_MAX = 100
MAX_PAGE_CURSOR = 100_000
MAX_SEARCH_LENGTH = 100
MAX_MESSAGE_LENGTH = 2_000

MESSAGE_FIELDS = frozenset({"client_message_id", "type", "body"})
FIRST_MESSAGE_FIELDS = MESSAGE_FIELDS | {"recipient_id"}
_INTEGER_PATTERN = re.compile(r"[0-9]+\Z")


class SuperAdminMessageValidationError(ValueError):
    pass


def normalize_uuid(value):
    if not isinstance(value, str):
        raise SuperAdminMessageValidationError("Enter a valid ID.")
    try:
        return str(UUID(value))
    except (ValueError, AttributeError) as exc:
        raise SuperAdminMessageValidationError("Enter a valid ID.") from exc


def parse_message_payload(payload):
    if not isinstance(payload, dict) or set(payload) != MESSAGE_FIELDS:
        raise SuperAdminMessageValidationError("Enter a valid message.")

    message_type = payload["type"]
    body = payload["body"]
    if message_type != "text":
        raise SuperAdminMessageValidationError("Choose a valid message type.")
    if (
        not isinstance(body, str)
        or not body.strip()
        or len(body) > MAX_MESSAGE_LENGTH
    ):
        raise SuperAdminMessageValidationError("Enter a valid message.")

    return {
        "client_message_id": normalize_uuid(payload["client_message_id"]),
        "type": message_type,
        "body": body,
    }


def parse_first_message_payload(payload):
    if not isinstance(payload, dict) or set(payload) != FIRST_MESSAGE_FIELDS:
        raise SuperAdminMessageValidationError("Enter a valid message.")

    message = parse_message_payload(
        {key: payload[key] for key in MESSAGE_FIELDS}
    )
    return {
        "recipient_id": normalize_uuid(payload["recipient_id"]),
        **message,
    }


def parse_search_query(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise SuperAdminMessageValidationError("Enter a valid search.")
    query = value.strip()
    if len(query) > MAX_SEARCH_LENGTH:
        raise SuperAdminMessageValidationError("Search is too long.")
    return query


def parse_pagination(cursor, limit):
    cursor_value = _parse_bounded_integer(
        cursor,
        name="cursor",
        default=0,
        maximum=MAX_PAGE_CURSOR,
        allow_empty=True,
    )
    page_size = _parse_bounded_integer(
        limit,
        name="limit",
        default=DEFAULT_PAGE_SIZE,
        maximum=PAGE_SIZE_MAX,
        allow_empty=False,
    )
    if page_size == 0:
        raise SuperAdminMessageValidationError("Choose a valid page size.")
    return cursor_value, page_size


def parse_folder(value):
    if not isinstance(value, str) or value not in {"inbox", "archive"}:
        raise SuperAdminMessageValidationError("Choose a valid folder.")
    return value


def parse_before_message_id(value):
    if value in (None, ""):
        return None
    return normalize_uuid(value)


def _parse_bounded_integer(
    value,
    *,
    name,
    default,
    maximum,
    allow_empty,
):
    if value is None:
        return default
    if not isinstance(value, str):
        raise SuperAdminMessageValidationError(f"Enter a valid {name}.")
    if value == "" and allow_empty:
        return default
    if _INTEGER_PATTERN.fullmatch(value) is None:
        raise SuperAdminMessageValidationError(f"Enter a valid {name}.")
    if len(value) > len(str(maximum)):
        raise SuperAdminMessageValidationError(f"Enter a valid {name}.")

    number = int(value)
    if number > maximum:
        raise SuperAdminMessageValidationError(f"Enter a valid {name}.")
    return number
