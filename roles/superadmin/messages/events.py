from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
import time

from .rules import normalize_uuid


CHANNEL_PREFIX = "icare:superadmin-messages:user:"
MAX_EVENT_CURSOR_LENGTH = 100
MAX_REDIS_EVENT_BYTES = 512
MESSAGE_EVENT_PAGE_SIZE = 100
MESSAGE_EVENT_STREAM_MAX_LIFETIME_SECONDS = 60
MESSAGE_EVENT_STREAM_REVALIDATE_SECONDS = 30
MESSAGE_EVENT_STREAM_POLL_SECONDS = 5
MESSAGE_EVENT_STREAM_HEARTBEAT_SECONDS = 15
_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, order=True)
class MessageEventCursor:
    sent_at: datetime
    message_id: str

    @classmethod
    def from_values(cls, sent_at, message_id):
        timestamp = _parse_timestamp(sent_at)
        normalized_message_id = normalize_uuid(message_id)
        return cls(timestamp, normalized_message_id)

    @classmethod
    def parse(cls, value):
        if (
            not isinstance(value, str)
            or not value
            or len(value) > MAX_EVENT_CURSOR_LENGTH
            or value.count("~") != 1
        ):
            raise ValueError("Invalid message event cursor.")
        sent_at, message_id = value.split("~", 1)
        return cls.from_values(sent_at, message_id)

    def to_header(self):
        timestamp = self.sent_at.astimezone(timezone.utc).isoformat(
            timespec="microseconds"
        )
        return f"{timestamp}~{self.message_id}"


def _parse_timestamp(value):
    if isinstance(value, datetime):
        timestamp = value
    elif isinstance(value, str):
        try:
            timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Invalid message event timestamp.") from exc
    else:
        raise ValueError("Invalid message event timestamp.")
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("Message event timestamps must include a timezone.")
    return timestamp.astimezone(timezone.utc)


def profile_channel(profile_id):
    return f"{CHANNEL_PREFIX}{normalize_uuid(profile_id)}"


def parse_redis_event(payload):
    if (
        not isinstance(payload, (bytes, str))
        or len(payload) > MAX_REDIS_EVENT_BYTES
    ):
        raise ValueError("Invalid message event.")
    try:
        event = json.loads(payload)
        if not isinstance(event, dict) or set(event) != {
            "conversation_id",
            "message_id",
        }:
            raise ValueError
        return {
            "conversation_id": normalize_uuid(event["conversation_id"]),
            "message_id": normalize_uuid(event["message_id"]),
        }
    except (TypeError, ValueError, UnicodeDecodeError) as exc:
        raise ValueError("Invalid message event.") from exc


def format_sse_message(event):
    conversation_id = normalize_uuid(event["conversation_id"])
    message_id = normalize_uuid(event["message_id"])
    cursor = MessageEventCursor.from_values(event["sent_at"], message_id)
    data = json.dumps(
        {
            "conversation_id": conversation_id,
            "message_id": message_id,
        },
        separators=(",", ":"),
        sort_keys=True,
    )
    return (
        f"id: {cursor.to_header()}\n"
        "event: message\n"
        f"data: {data}\n\n"
    )


def _iter_message_event_pages(store, profile_id, cursor):
    while True:
        page = store.list_message_events(
            profile_id,
            cursor,
            limit=MESSAGE_EVENT_PAGE_SIZE,
        )
        events = page["events"]
        if not events:
            return

        previous_cursor = cursor
        for event in events:
            event_cursor = MessageEventCursor.from_values(
                event["sent_at"],
                event["message_id"],
            )
            if cursor is not None and event_cursor <= cursor:
                continue
            cursor = event_cursor
            yield event, event_cursor

        if not page["has_more"] or cursor == previous_cursor:
            return


def iter_message_event_stream(
    store,
    pubsub,
    profile_id,
    after,
    *,
    revalidate,
    max_lifetime_seconds=MESSAGE_EVENT_STREAM_MAX_LIFETIME_SECONDS,
    revalidate_interval_seconds=MESSAGE_EVENT_STREAM_REVALIDATE_SECONDS,
    poll_timeout_seconds=MESSAGE_EVENT_STREAM_POLL_SECONDS,
    heartbeat_interval_seconds=MESSAGE_EVENT_STREAM_HEARTBEAT_SECONDS,
    clock=time.monotonic,
):
    profile_id = normalize_uuid(profile_id)
    if isinstance(after, str):
        after = MessageEventCursor.parse(after)
    cursor = after
    started_at = clock()
    last_revalidated_at = started_at
    last_heartbeat_at = started_at

    try:
        try:
            store.ensure_active_superadmin(profile_id)
            for event, event_cursor in _iter_message_event_pages(
                store,
                profile_id,
                cursor,
            ):
                cursor = event_cursor
                yield format_sse_message(event)
        except Exception:
            _LOGGER.warning("Super Admin message catch-up is unavailable")
            return

        while clock() - started_at < max_lifetime_seconds:
            now = clock()
            if now - last_revalidated_at >= revalidate_interval_seconds:
                try:
                    is_authorized = revalidate()
                    if is_authorized is False:
                        return
                    store.ensure_active_superadmin(profile_id)
                except Exception:
                    _LOGGER.warning(
                        "Super Admin message stream authorization expired"
                    )
                    return
                last_revalidated_at = now

            remaining_lifetime = max_lifetime_seconds - (now - started_at)
            until_revalidation = (
                revalidate_interval_seconds - (now - last_revalidated_at)
            )
            until_heartbeat = (
                heartbeat_interval_seconds - (now - last_heartbeat_at)
            )
            timeout = max(
                0.1,
                min(
                    poll_timeout_seconds,
                    remaining_lifetime,
                    until_revalidation,
                    until_heartbeat,
                ),
            )
            try:
                message = pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=timeout,
                )
            except Exception:
                _LOGGER.warning("Super Admin message stream disconnected")
                return

            now = clock()
            if isinstance(message, dict) and message.get("type") == "message":
                try:
                    parse_redis_event(message.get("data"))
                except ValueError:
                    continue
                try:
                    for event, event_cursor in _iter_message_event_pages(
                        store,
                        profile_id,
                        cursor,
                    ):
                        cursor = event_cursor
                        yield format_sse_message(event)
                except Exception:
                    _LOGGER.warning(
                        "Super Admin message catch-up is unavailable"
                    )
                    return
                continue

            if now - last_heartbeat_at >= heartbeat_interval_seconds:
                last_heartbeat_at = now
                yield ": keep-alive\n\n"
    finally:
        try:
            pubsub.close()
        except Exception:
            _LOGGER.warning("Could not close a Super Admin message stream")


class SuperAdminMessageEventBroker:
    def __init__(self, redis_client):
        self._redis = redis_client

    def publish_message(self, profile_ids, conversation_id, message_id):
        try:
            channel_ids = tuple(dict.fromkeys(
                normalize_uuid(profile_id) for profile_id in profile_ids
            ))
            payload = json.dumps(
                {
                    "conversation_id": normalize_uuid(conversation_id),
                    "message_id": normalize_uuid(message_id),
                },
                separators=(",", ":"),
                sort_keys=True,
            )
        except (TypeError, ValueError):
            _LOGGER.warning("Could not publish a message event")
            return False

        succeeded = True
        for profile_id in channel_ids:
            try:
                self._redis.publish(profile_channel(profile_id), payload)
            except Exception:
                _LOGGER.warning("Could not publish a message event")
                succeeded = False
        return succeeded

    def subscribe(self, profile_id):
        pubsub = self._redis.pubsub()
        pubsub.subscribe(profile_channel(profile_id))
        return pubsub
