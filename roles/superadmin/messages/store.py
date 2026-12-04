from datetime import datetime, timedelta, timezone
import logging

from supabase import ClientOptions, create_client

from .events import MessageEventCursor
from .rules import (
    SuperAdminMessageValidationError,
    normalize_uuid,
    parse_before_message_id,
    parse_first_message_payload,
    parse_folder,
    parse_message_payload,
    parse_pagination,
    parse_search_query,
)


MEMBERSHIP_COLUMNS = "conversation_id"
CONVERSATION_PARTICIPANT_COLUMNS = "participant_a_id,participant_b_id"
MESSAGE_COLUMNS = (
    "id,conversation_id,sender_id,message_type,body,sent_at,delivered_at,seen_at"
)
MESSAGE_CURSOR_COLUMNS = "id,sent_at"
CONVERSATION_FUNCTION = "list_superadmin_message_conversations"
RECIPIENT_FUNCTION = "list_superadmin_message_recipients"
SEND_FUNCTION = "send_direct_message"
MESSAGE_EVENTS_FUNCTION = "list_superadmin_message_events"
MESSAGE_RETENTION = timedelta(days=365)
_LOGGER = logging.getLogger(__name__)


class SuperAdminMessageUnavailable(RuntimeError):
    pass


class SuperAdminMessageNotFound(RuntimeError):
    pass


class SuperAdminMessageForbidden(RuntimeError):
    pass


class SuperAdminMessageConflict(RuntimeError):
    pass


class SuperAdminMessageStore:
    def __init__(
        self,
        settings,
        client_factory=None,
        *,
        event_publisher=None,
    ):
        self._settings = settings
        self._client_factory = client_factory or _make_client
        self._event_publisher = event_publisher

    def _client(self):
        return self._client_factory(self._settings)

    def _table(self, table_name):
        return self._client().table(table_name)

    @staticmethod
    def _execute(build_request):
        try:
            response = build_request().execute()
        except Exception as exc:
            if getattr(exc, "code", None) == "23505":
                raise SuperAdminMessageConflict(
                    "This message ID conflicts with an existing message."
                ) from None
            raise SuperAdminMessageUnavailable(
                "Messages are unavailable right now."
            ) from None
        return getattr(response, "data", None)

    def list_recipients(self, profile_id, *, query, cursor, limit):
        profile_id = normalize_uuid(profile_id)
        query = parse_search_query(query)
        cursor, limit = _validated_pagination(cursor, limit)
        self._require_active_superadmin(profile_id)

        rows = self._rows(
            lambda: self._client()
            .rpc(
                RECIPIENT_FUNCTION,
                {
                    "p_profile_id": profile_id,
                    "p_search": query,
                    "p_cursor": cursor,
                    "p_limit": limit,
                },
            )
        )
        has_more = len(rows) > limit
        recipients = [
            _serialize_profile(row)
            for row in rows[:limit]
        ]
        return {
            "recipients": recipients,
            "next_cursor": str(cursor + limit) if has_more else None,
        }

    def list_conversations(
        self,
        profile_id,
        *,
        folder,
        query,
        cursor,
        limit,
    ):
        profile_id = normalize_uuid(profile_id)
        folder = parse_folder(folder)
        query = parse_search_query(query)
        cursor, limit = _validated_pagination(cursor, limit)
        self._require_active_superadmin(profile_id)

        rows = self._rows(
            lambda: self._client()
            .rpc(
                CONVERSATION_FUNCTION,
                {
                    "p_profile_id": profile_id,
                    "p_folder": folder,
                    "p_search": query,
                    "p_cursor": cursor,
                    "p_limit": limit,
                },
            )
        )
        has_more = len(rows) > limit
        conversations = [
            _serialize_conversation(row)
            for row in rows[:limit]
        ]
        return {
            "conversations": conversations,
            "next_cursor": str(cursor + limit) if has_more else None,
        }

    def search_conversations(self, profile_id, *, query, cursor, limit):
        return self.list_conversations(
            profile_id,
            folder="inbox",
            query=query,
            cursor=cursor,
            limit=limit,
        )

    def send_first_message(self, profile_id, payload):
        profile_id = normalize_uuid(profile_id)
        message = parse_first_message_payload(payload)
        self._require_active_superadmin(profile_id)
        return self._persist_message(
            profile_id,
            message["recipient_id"],
            message["client_message_id"],
            message["body"],
        )

    def send_message(self, profile_id, conversation_id, payload):
        profile_id = normalize_uuid(profile_id)
        conversation_id = normalize_uuid(conversation_id)
        message = parse_message_payload(payload)
        self._require_active_superadmin(profile_id)
        self._require_membership(profile_id, conversation_id)
        recipient_id = self._other_participant(profile_id, conversation_id)
        return self._persist_message(
            profile_id,
            recipient_id,
            message["client_message_id"],
            message["body"],
            expected_conversation_id=conversation_id,
        )

    def archive_conversation(self, profile_id, conversation_id):
        profile_id = normalize_uuid(profile_id)
        conversation_id = normalize_uuid(conversation_id)
        self._require_active_superadmin(profile_id)
        return self._set_archive_state(
            profile_id,
            conversation_id,
            archived=True,
        )

    def unarchive_conversation(self, profile_id, conversation_id):
        profile_id = normalize_uuid(profile_id)
        conversation_id = normalize_uuid(conversation_id)
        self._require_active_superadmin(profile_id)
        return self._set_archive_state(
            profile_id,
            conversation_id,
            archived=False,
        )

    def list_messages(
        self,
        profile_id,
        conversation_id,
        *,
        before,
        limit,
    ):
        profile_id = normalize_uuid(profile_id)
        conversation_id = normalize_uuid(conversation_id)
        before_id = parse_before_message_id(before)
        _cursor, limit = parse_pagination(None, str(limit))
        self._require_active_superadmin(profile_id)
        self._require_membership(profile_id, conversation_id)
        retention_cutoff = (
            datetime.now(timezone.utc) - MESSAGE_RETENTION
        ).isoformat()

        if before_id is None:
            candidates = self._query_messages(
                conversation_id,
                MESSAGE_COLUMNS,
                retention_cutoff,
                lambda query: query
                .order("sent_at", desc=True)
                .order("id", desc=True)
                .limit(limit + 1),
            )
        else:
            cursor_rows = self._rows(
                lambda: self._table("direct_messages")
                .select(MESSAGE_CURSOR_COLUMNS)
                .eq("conversation_id", conversation_id)
                .eq("id", before_id)
                .gt("sent_at", retention_cutoff)
                .limit(1)
            )
            if not cursor_rows:
                raise SuperAdminMessageNotFound()
            cursor_sent_at = cursor_rows[0].get("sent_at")
            if not isinstance(cursor_sent_at, str):
                raise SuperAdminMessageUnavailable(
                    "Messages are unavailable right now."
                )

            same_time = self._query_messages(
                conversation_id,
                MESSAGE_COLUMNS,
                retention_cutoff,
                lambda query: query
                .eq("sent_at", cursor_sent_at)
                .lt("id", before_id)
                .order("id", desc=True)
                .limit(limit + 1),
            )
            candidates = same_time
            if len(same_time) <= limit:
                remaining = limit + 1 - len(same_time)
                older = self._query_messages(
                    conversation_id,
                    MESSAGE_COLUMNS,
                    retention_cutoff,
                    lambda query: query
                    .lt("sent_at", cursor_sent_at)
                    .order("sent_at", desc=True)
                    .order("id", desc=True)
                    .limit(remaining),
                )
                candidates = same_time + older

        has_more = len(candidates) > limit
        page_descending = candidates[:limit]
        messages = [
            _serialize_message(row)
            for row in reversed(page_descending)
        ]
        return {
            "messages": messages,
            "next_before": (
                page_descending[-1]["id"] if has_more else None
            ),
        }

    def ensure_active_superadmin(self, profile_id):
        self._require_active_superadmin(normalize_uuid(profile_id))

    def list_message_events(self, profile_id, after, *, limit):
        profile_id = normalize_uuid(profile_id)
        if after is not None and not isinstance(after, MessageEventCursor):
            raise SuperAdminMessageValidationError(
                "Enter a valid message event cursor."
            )
        cursor = (
            MessageEventCursor.from_values(after.sent_at, after.message_id)
            if after is not None
            else None
        )
        _cursor, limit = parse_pagination(None, str(limit))
        self._require_active_superadmin(profile_id)

        rows = self._rows(
            lambda: self._client()
            .rpc(
                MESSAGE_EVENTS_FUNCTION,
                {
                    "p_profile_id": profile_id,
                    "p_after_sent_at": (
                        cursor.sent_at.isoformat(timespec="microseconds")
                        if cursor is not None else None
                    ),
                    "p_after_message_id": (
                        cursor.message_id if cursor is not None else None
                    ),
                    "p_limit": limit,
                },
            )
        )
        has_more = len(rows) > limit
        return {
            "events": [
                _serialize_message_event(row, id_column="message_id")
                for row in rows[:limit]
            ],
            "has_more": has_more,
        }

    def _require_active_superadmin(self, profile_id):
        is_active = self._execute(
            lambda: self._client().rpc(
                "is_active_superadmin_message_reader",
                {"p_profile_id": profile_id},
            )
        )
        if is_active is not True:
            raise SuperAdminMessageForbidden()

    def _other_participant(self, profile_id, conversation_id):
        rows = self._rows(
            lambda: self._table("direct_conversations")
            .select(CONVERSATION_PARTICIPANT_COLUMNS)
            .eq("id", conversation_id)
            .limit(1)
        )
        if not rows:
            raise SuperAdminMessageNotFound()

        try:
            participant_a_id = normalize_uuid(rows[0]["participant_a_id"])
            participant_b_id = normalize_uuid(rows[0]["participant_b_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise SuperAdminMessageUnavailable(
                "Messages are unavailable right now."
            ) from exc

        if profile_id == participant_a_id:
            return participant_b_id
        if profile_id == participant_b_id:
            return participant_a_id
        raise SuperAdminMessageNotFound()

    def _persist_message(
        self,
        profile_id,
        recipient_id,
        client_message_id,
        body,
        *,
        expected_conversation_id=None,
    ):
        rows = self._rows(
            lambda: self._client().rpc(
                SEND_FUNCTION,
                {
                    "p_sender_id": profile_id,
                    "p_recipient_id": recipient_id,
                    "p_client_message_id": client_message_id,
                    "p_body": body,
                },
            )
        )
        if len(rows) != 1:
            raise SuperAdminMessageUnavailable(
                "Messages are unavailable right now."
            )

        sent_message = _serialize_message(rows[0])
        if (
            expected_conversation_id is not None
            and sent_message["conversation_id"] != expected_conversation_id
        ):
            raise SuperAdminMessageUnavailable(
                "Messages are unavailable right now."
            )
        self._set_archive_state(
            profile_id,
            sent_message["conversation_id"],
            archived=False,
        )
        if self._event_publisher is not None:
            try:
                self._event_publisher.publish_message(
                    (profile_id, recipient_id),
                    sent_message["conversation_id"],
                    sent_message["id"],
                )
            except Exception:
                _LOGGER.warning(
                    "Could not publish a Super Admin message event"
                )
        return sent_message

    def _set_archive_state(self, profile_id, conversation_id, *, archived):
        archived_at = (
            datetime.now(timezone.utc).isoformat() if archived else None
        )
        rows = self._rows(
            lambda: self._table("direct_conversation_members")
            .update({"archived_at": archived_at})
            .eq("profile_id", profile_id)
            .eq("conversation_id", conversation_id)
            .select(MEMBERSHIP_COLUMNS)
        )
        if not rows:
            raise SuperAdminMessageNotFound()
        if len(rows) != 1:
            raise SuperAdminMessageUnavailable(
                "Messages are unavailable right now."
            )
        return {
            "conversation_id": conversation_id,
            "archived": archived,
        }

    def _require_membership(self, profile_id, conversation_id):
        rows = self._rows(
            lambda: self._table("direct_conversation_members")
            .select(MEMBERSHIP_COLUMNS)
            .eq("profile_id", profile_id)
            .eq("conversation_id", conversation_id)
            .limit(1)
        )
        if not rows:
            raise SuperAdminMessageNotFound()

    def _query_messages(
        self,
        conversation_id,
        columns,
        retention_cutoff,
        configure,
    ):
        return self._rows(
            lambda: configure(
                self._table("direct_messages")
                .select(columns)
                .eq("conversation_id", conversation_id)
                .gt("sent_at", retention_cutoff)
            )
        )

    @staticmethod
    def _rows(build_request):
        rows = SuperAdminMessageStore._execute(build_request)
        if not isinstance(rows, list) or any(
            not isinstance(row, dict) for row in rows
        ):
            raise SuperAdminMessageUnavailable(
                "Messages are unavailable right now."
            )
        return rows


def _make_client(settings):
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


def _validated_pagination(cursor, limit):
    return parse_pagination(str(cursor), str(limit))


def _serialize_profile(row):
    try:
        recipient_id = normalize_uuid(row["id"])
        username = row["username"]
        role = row["role"]
        status = row["status"]
    except (KeyError, TypeError, ValueError) as exc:
        raise SuperAdminMessageUnavailable(
            "Messages are unavailable right now."
        ) from exc
    if not all(isinstance(value, str) for value in (username, role, status)):
        raise SuperAdminMessageUnavailable(
            "Messages are unavailable right now."
        )
    return {
        "id": recipient_id,
        "username": username,
        "role": role,
        "status": status,
    }


def _serialize_conversation(row):
    try:
        conversation_id = normalize_uuid(row["conversation_id"])
        recipient = _serialize_profile(row["recipient"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SuperAdminMessageUnavailable(
            "Messages are unavailable right now."
        ) from exc
    last_message_row = row.get("last_message")
    if last_message_row is not None and not isinstance(last_message_row, dict):
        raise SuperAdminMessageUnavailable(
            "Messages are unavailable right now."
        )
    last_message = _serialize_message(last_message_row) if last_message_row else None
    return {
        "conversation_id": conversation_id,
        "created_at": row.get("created_at"),
        "last_activity_at": row.get("last_activity_at"),
        "recipient": recipient,
        "last_message": last_message,
    }


def _serialize_message(row):
    try:
        message_id = normalize_uuid(row["id"])
        conversation_id = normalize_uuid(row["conversation_id"])
        sender_id = normalize_uuid(row["sender_id"])
        message_type = row.get("type", row.get("message_type"))
        text = row.get("text", row.get("body"))
        sent_at = row["sent_at"]
    except (KeyError, TypeError, ValueError) as exc:
        raise SuperAdminMessageUnavailable(
            "Messages are unavailable right now."
        ) from exc
    if (
        message_type != "text"
        or not isinstance(text, str)
        or not isinstance(sent_at, str)
    ):
        raise SuperAdminMessageUnavailable(
            "Messages are unavailable right now."
        )
    return {
        "id": message_id,
        "conversation_id": conversation_id,
        "sender_id": sender_id,
        "type": "text",
        "text": text,
        "sent_at": sent_at,
        "delivered_at": row.get("delivered_at"),
        "seen_at": row.get("seen_at"),
    }


def _serialize_message_event(row, *, id_column="id"):
    try:
        cursor = MessageEventCursor.from_values(
            row.get("sent_at"),
            row.get(id_column),
        )
        conversation_id = normalize_uuid(row.get("conversation_id"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise SuperAdminMessageUnavailable(
            "Messages are unavailable right now."
        ) from exc
    return {
        "message_id": cursor.message_id,
        "conversation_id": conversation_id,
        "sent_at": cursor.sent_at.isoformat(timespec="microseconds"),
    }
