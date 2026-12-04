import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from roles.superadmin.messages.events import MessageEventCursor
from roles.superadmin.messages.store import (
    SuperAdminMessageConflict,
    SuperAdminMessageForbidden,
    SuperAdminMessageNotFound,
    SuperAdminMessageStore,
    SuperAdminMessageUnavailable,
)


SUPERADMIN_ID = "11111111-1111-4111-8111-111111111111"
CONVERSATION_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
OTHER_CONVERSATION_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
RECIPIENT_ID = "22222222-2222-4222-8222-222222222222"
CLIENT_MESSAGE_ID = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"


def profile(
    profile_id,
    username,
    role,
    status,
    *,
    daycare_id=None,
):
    return {
        "id": profile_id,
        "username": username,
        "role": role,
        "status": status,
        "daycare_id": daycare_id,
    }


def message(
    message_id,
    sent_at,
    body,
    *,
    conversation_id=CONVERSATION_ID,
    sender_id=SUPERADMIN_ID,
):
    return {
        "id": message_id,
        "conversation_id": conversation_id,
        "sender_id": sender_id,
        "message_type": "text",
        "body": body,
        "sent_at": sent_at,
        "delivered_at": None,
        "seen_at": None,
    }


class FakeQuery:
    def __init__(self, table, columns):
        self.table = table
        self.columns = columns
        self.filters = []
        self.orders = []
        self.row_limit = None
        self.update_payload = None

    def eq(self, column, value):
        self.filters.append(("eq", column, value))
        return self

    def lt(self, column, value):
        self.filters.append(("lt", column, value))
        return self

    def gt(self, column, value):
        self.filters.append(("gt", column, value))
        return self

    def select(self, columns):
        self.columns = columns
        return self

    def update(self, payload):
        self.update_payload = payload
        return self

    def order(self, column, desc=False):
        self.orders.append((column, desc))
        return self

    def limit(self, count):
        self.row_limit = count
        return self

    def execute(self):
        rows = list(self.table.rows)
        for operator, column, value in self.filters:
            if operator == "eq":
                rows = [row for row in rows if row.get(column) == value]
            elif operator == "lt":
                rows = [row for row in rows if row.get(column) < value]
            else:
                rows = [row for row in rows if row.get(column) > value]

        for column, descending in reversed(self.orders):
            rows.sort(
                key=lambda row: row.get(column) or "",
                reverse=descending,
            )
        if self.row_limit is not None:
            rows = rows[: self.row_limit]

        if self.update_payload is not None:
            for row in rows:
                row.update(self.update_payload)

        columns = self.columns.split(",")
        return SimpleNamespace(
            data=[
                row.copy()
                if columns == ["*"]
                else {column: row.get(column) for column in columns}
                for row in rows
            ]
        )


class FakeTable:
    def __init__(self, client, name, rows):
        self.client = client
        self.name = name
        self.rows = list(rows)

    def select(self, columns):
        return FakeQuery(self, columns)

    def update(self, payload):
        return FakeQuery(self, "*").update(payload)


class FakePostgrestError(Exception):
    def __init__(self, code):
        super().__init__("database request failed")
        self.code = code


class ResponseLostAfterCommit:
    def __init__(self, persisted_message):
        self.persisted_message = persisted_message


class FakeRpcQuery:
    def __init__(self, client, function, params):
        self.client = client
        self.function = function
        self.params = params

    def execute(self):
        self.client.rpc_calls.append((self.function, self.params))
        if self.function == "send_direct_message":
            self.client.send_requests.append(self.params)
            result = self.client.send_responses.pop(0)
            if isinstance(result, ResponseLostAfterCommit):
                self.client.tables["direct_messages"].rows.append(
                    result.persisted_message
                )
                raise RuntimeError("connection dropped after commit")
            if isinstance(result, Exception):
                raise result
            data = result
        elif self.function == "is_active_superadmin_message_reader":
            data = any(
                row["id"] == self.params["p_profile_id"]
                and row["role"] == "SuperAdmin"
                and row["status"] == "active"
                for row in self.client.profiles
            )
        elif self.function == "list_superadmin_message_recipients":
            rows = [
                row
                for row in self.client.profiles
                if row["id"] != self.params["p_profile_id"]
                and self.params["p_search"].casefold()
                in row["username"].casefold()
            ]
            rows.sort(key=lambda row: (row["username"].casefold(), row["id"]))
            start = self.params["p_cursor"]
            stop = start + self.params["p_limit"] + 1
            data = [
                {key: row[key] for key in ("id", "username", "role", "status")}
                for row in rows[start:stop]
            ]
        elif self.function == "list_superadmin_message_conversations":
            rows = [
                row
                for row in self.client.conversations
                if row["profile_id"] == self.params["p_profile_id"]
                and row["archived"]
                == (self.params["p_folder"] == "archive")
                and self.params["p_search"].casefold()
                in row["recipient"]["username"].casefold()
            ]
            rows.sort(
                key=lambda row: (
                    row["last_activity_at"],
                    row["conversation_id"],
                ),
                reverse=True,
            )
            start = self.params["p_cursor"]
            stop = start + self.params["p_limit"] + 1
            data = [
                {key: value for key, value in row.items() if key != "profile_id"}
                for row in rows[start:stop]
            ]
        elif self.function == "list_superadmin_message_events":
            result = self.client.event_responses.pop(0)
            if isinstance(result, Exception):
                raise result
            data = result
        else:
            raise AssertionError(f"Unexpected RPC: {self.function}")
        return SimpleNamespace(data=data)


class FakeClient:
    def __init__(
        self,
        *,
        profiles=(),
        conversations=(),
        direct_conversations=(),
        memberships=(),
        messages=(),
        send_responses=(),
        event_responses=(),
    ):
        self.profiles = list(profiles)
        self.conversations = list(conversations)
        self.send_responses = list(send_responses)
        self.event_responses = list(event_responses)
        self.send_requests = []
        self.rpc_calls = []
        self.table_accesses = []
        self.tables = {
            "direct_conversations": FakeTable(
                self, "direct_conversations", direct_conversations
            ),
            "direct_conversation_members": FakeTable(
                self, "direct_conversation_members", memberships
            ),
            "direct_messages": FakeTable(self, "direct_messages", messages),
        }

    def table(self, name):
        self.table_accesses.append(name)
        return self.tables[name]

    def rpc(self, function, params):
        return FakeRpcQuery(self, function, params)


class SuperAdminMessageStoreTests(unittest.TestCase):
    def make_store(
        self,
        *,
        profiles=(),
        conversations=(),
        direct_conversations=(),
        memberships=(),
        messages=(),
        send_responses=(),
        event_responses=(),
        event_publisher=None,
    ):
        client = FakeClient(
            profiles=profiles,
            conversations=conversations,
            direct_conversations=direct_conversations,
            memberships=memberships,
            messages=messages,
            send_responses=send_responses,
            event_responses=event_responses,
        )
        settings = SimpleNamespace(
            supabase_url="http://127.0.0.1:54321",
            supabase_secret_key="local-test-key",
            supabase_auth_admin_jwt="local-test-jwt",
        )
        store = SuperAdminMessageStore(
            settings,
            lambda _settings: client,
            event_publisher=event_publisher,
        )
        return store, client

    def test_event_catchup_uses_authenticated_membership_and_stable_cursor(self):
        first_event = {
            "message_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
            "conversation_id": CONVERSATION_ID,
            "sent_at": "2026-12-01T12:00:01.000000+00:00",
        }
        second_event = {
            "message_id": "ffffffff-ffff-4fff-8fff-ffffffffffff",
            "conversation_id": OTHER_CONVERSATION_ID,
            "sent_at": "2026-12-01T12:00:02.000000+00:00",
        }
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            event_responses=[[first_event, second_event]],
        )
        cursor = MessageEventCursor.from_values(
            "2026-12-01T12:00:00.000000+00:00",
            "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        )

        page = store.list_message_events(
            SUPERADMIN_ID,
            cursor,
            limit=1,
        )

        self.assertEqual(page, {"events": [first_event], "has_more": True})
        self.assertEqual(
            client.rpc_calls,
            [(
                "is_active_superadmin_message_reader",
                {"p_profile_id": SUPERADMIN_ID},
            ), (
                "list_superadmin_message_events",
                {
                    "p_profile_id": SUPERADMIN_ID,
                    "p_after_sent_at": "2026-12-01T12:00:00.000000+00:00",
                    "p_after_message_id":
                        "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
                    "p_limit": 1,
                },
            )],
        )
        self.assertNotIn("body", page["events"][0])

    def test_new_event_stream_can_establish_a_persisted_baseline(self):
        latest_event = {
            "message_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
            "conversation_id": CONVERSATION_ID,
            "sent_at": "2026-12-01T12:00:01.000000+00:00",
        }
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            event_responses=[[latest_event]],
        )

        page = store.list_message_events(
            SUPERADMIN_ID,
            None,
            limit=100,
        )

        self.assertEqual(page, {"events": [latest_event], "has_more": False})
        self.assertEqual(
            client.rpc_calls[-1],
            (
                "list_superadmin_message_events",
                {
                    "p_profile_id": SUPERADMIN_ID,
                    "p_after_sent_at": None,
                    "p_after_message_id": None,
                    "p_limit": 100,
                },
            ),
        )

    def test_send_publishes_to_both_profiles_only_after_persisting(self):
        sent = message(
            "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
            "2026-12-01T12:00:00+00:00",
            "Persisted before publishing.",
        )

        class RecordingPublisher:
            def __init__(self):
                self.calls = []
                self.rpc_calls_at_publish = None

            def publish_message(self, profile_ids, conversation_id, message_id):
                self.calls.append(
                    (tuple(profile_ids), conversation_id, message_id)
                )
                self.rpc_calls_at_publish = list(client.rpc_calls)

        publisher = RecordingPublisher()
        store, client = self.make_store(
            profiles=[
                self.active_superadmin(),
                profile(RECIPIENT_ID, "portal.account", "Teacher", "inactive"),
            ],
            memberships=[{
                "profile_id": SUPERADMIN_ID,
                "conversation_id": CONVERSATION_ID,
                "archived_at": None,
            }],
            send_responses=[[sent]],
            event_publisher=publisher,
        )

        result = store.send_first_message(
            SUPERADMIN_ID,
            {
                "recipient_id": RECIPIENT_ID,
                "client_message_id": CLIENT_MESSAGE_ID,
                "type": "text",
                "body": "Persisted before publishing.",
            },
        )

        self.assertEqual(result["id"], sent["id"])
        self.assertEqual(
            publisher.calls,
            [((SUPERADMIN_ID, RECIPIENT_ID), CONVERSATION_ID, sent["id"])],
        )
        self.assertEqual(
            [name for name, _params in publisher.rpc_calls_at_publish],
            [
                "is_active_superadmin_message_reader",
                "send_direct_message",
            ],
        )

    def test_redis_publish_failure_does_not_undo_a_committed_send(self):
        sent = message(
            "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
            "2026-12-01T12:00:00+00:00",
            "Persisted despite Redis failure.",
        )

        class FailingPublisher:
            def publish_message(self, *_args):
                raise RuntimeError("Redis credentials and host")

        store, client = self.make_store(
            profiles=[
                self.active_superadmin(),
                profile(RECIPIENT_ID, "portal.account", "Teacher", "active"),
            ],
            memberships=[{
                "profile_id": SUPERADMIN_ID,
                "conversation_id": CONVERSATION_ID,
                "archived_at": None,
            }],
            send_responses=[[sent]],
            event_publisher=FailingPublisher(),
        )

        result = store.send_first_message(
            SUPERADMIN_ID,
            {
                "recipient_id": RECIPIENT_ID,
                "client_message_id": CLIENT_MESSAGE_ID,
                "type": "text",
                "body": "Persisted despite Redis failure.",
            },
        )

        self.assertEqual(result["id"], sent["id"])
        self.assertTrue(any(
            name == "send_direct_message"
            for name, _params in client.rpc_calls
        ))

    def active_superadmin(self):
        return profile(SUPERADMIN_ID, "root.admin", "SuperAdmin", "active")

    def test_first_send_allows_inactive_and_archived_recipients(self):
        for recipient_status in ("inactive", "archived"):
            with self.subTest(recipient_status=recipient_status):
                sent = message(
                    "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
                    "2026-12-01T12:00:00+00:00",
                    "Please review the update.",
                )
                old_sender_archive = "2026-11-30T10:00:00+00:00"
                old_recipient_archive = "2026-11-29T10:00:00+00:00"
                store, client = self.make_store(
                    profiles=[
                        self.active_superadmin(),
                        profile(
                            RECIPIENT_ID,
                            "portal.account",
                            "Teacher",
                            recipient_status,
                        ),
                    ],
                    direct_conversations=[
                        {
                            "id": CONVERSATION_ID,
                            "participant_a_id": SUPERADMIN_ID,
                            "participant_b_id": RECIPIENT_ID,
                        }
                    ],
                    memberships=[
                        {
                            "profile_id": SUPERADMIN_ID,
                            "conversation_id": CONVERSATION_ID,
                            "archived_at": old_sender_archive,
                        },
                        {
                            "profile_id": RECIPIENT_ID,
                            "conversation_id": CONVERSATION_ID,
                            "archived_at": old_recipient_archive,
                        },
                    ],
                    send_responses=[[sent]],
                )

                result = store.send_first_message(
                    SUPERADMIN_ID,
                    {
                        "recipient_id": RECIPIENT_ID,
                        "client_message_id": CLIENT_MESSAGE_ID,
                        "type": "text",
                        "body": "Please review the update.",
                    },
                )

                self.assertEqual(result["text"], "Please review the update.")
                self.assertEqual(
                    client.send_requests,
                    [
                        {
                            "p_sender_id": SUPERADMIN_ID,
                            "p_recipient_id": RECIPIENT_ID,
                            "p_client_message_id": CLIENT_MESSAGE_ID,
                            "p_body": "Please review the update.",
                        }
                    ],
                )
                memberships = client.tables[
                    "direct_conversation_members"
                ].rows
                self.assertIsNone(
                    next(
                        row["archived_at"]
                        for row in memberships
                        if row["profile_id"] == SUPERADMIN_ID
                    )
                )
                self.assertEqual(
                    next(
                        row["archived_at"]
                        for row in memberships
                        if row["profile_id"] == RECIPIENT_ID
                    ),
                    old_recipient_archive,
                )

    def test_send_replay_returns_the_persisted_message_and_changed_payload_conflicts(self):
        sent = message(
            "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
            "2026-12-01T12:00:00+00:00",
            "same payload",
        )
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            direct_conversations=[
                {
                    "id": CONVERSATION_ID,
                    "participant_a_id": SUPERADMIN_ID,
                    "participant_b_id": RECIPIENT_ID,
                }
            ],
            memberships=[
                {
                    "profile_id": SUPERADMIN_ID,
                    "conversation_id": CONVERSATION_ID,
                    "archived_at": None,
                }
            ],
            send_responses=[[sent], [sent]],
        )
        payload = {
            "client_message_id": CLIENT_MESSAGE_ID,
            "type": "text",
            "body": "same payload",
        }

        first = store.send_message(
            SUPERADMIN_ID,
            CONVERSATION_ID,
            payload,
        )
        replay = store.send_message(
            SUPERADMIN_ID,
            CONVERSATION_ID,
            payload,
        )

        self.assertEqual(first, replay)
        self.assertEqual(len(client.send_requests), 2)

        client.send_responses.append(FakePostgrestError("23505"))
        with self.assertRaises(SuperAdminMessageConflict):
            store.send_message(
                SUPERADMIN_ID,
                CONVERSATION_ID,
                {
                    **payload,
                    "body": "changed payload",
                },
            )

    def test_uncertain_send_never_returns_sent_after_commit_response_is_lost(self):
        persisted = message(
            "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
            "2026-12-01T12:00:00+00:00",
            "the database committed this",
        )
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            send_responses=[ResponseLostAfterCommit(persisted)],
        )

        with self.assertRaises(SuperAdminMessageUnavailable):
            store.send_first_message(
                SUPERADMIN_ID,
                {
                    "recipient_id": RECIPIENT_ID,
                    "client_message_id": CLIENT_MESSAGE_ID,
                    "type": "text",
                    "body": "do not report this as sent",
                },
            )
        self.assertEqual(
            client.tables["direct_messages"].rows,
            [persisted],
        )

    def test_failed_send_never_returns_a_sent_message(self):
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            send_responses=[RuntimeError("database rejected the write")],
        )

        with self.assertRaises(SuperAdminMessageUnavailable):
            store.send_first_message(
                SUPERADMIN_ID,
                {
                    "recipient_id": RECIPIENT_ID,
                    "client_message_id": CLIENT_MESSAGE_ID,
                    "type": "text",
                    "body": "this write failed",
                },
            )

        self.assertEqual(client.tables["direct_messages"].rows, [])

    def test_mutations_reject_inactive_or_wrong_role_profiles_before_writes(self):
        store, client = self.make_store(
            profiles=[
                profile(
                    SUPERADMIN_ID,
                    "inactive.admin",
                    "Admin",
                    "inactive",
                )
            ],
            memberships=[
                {
                    "profile_id": SUPERADMIN_ID,
                    "conversation_id": CONVERSATION_ID,
                    "archived_at": None,
                }
            ],
        )

        with self.assertRaises(SuperAdminMessageForbidden):
            store.send_first_message(
                SUPERADMIN_ID,
                {
                    "recipient_id": RECIPIENT_ID,
                    "client_message_id": CLIENT_MESSAGE_ID,
                    "type": "text",
                    "body": "not authorized",
                },
            )
        with self.assertRaises(SuperAdminMessageForbidden):
            store.archive_conversation(SUPERADMIN_ID, CONVERSATION_ID)

        self.assertEqual(client.send_requests, [])
        self.assertEqual(
            client.tables["direct_conversation_members"].rows[0]["archived_at"],
            None,
        )

    def test_existing_conversation_send_requires_requesting_membership(self):
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            direct_conversations=[
                {
                    "id": CONVERSATION_ID,
                    "participant_a_id": SUPERADMIN_ID,
                    "participant_b_id": RECIPIENT_ID,
                }
            ],
            memberships=[],
            send_responses=[],
        )

        with self.assertRaises(SuperAdminMessageNotFound):
            store.send_message(
                SUPERADMIN_ID,
                CONVERSATION_ID,
                {
                    "client_message_id": CLIENT_MESSAGE_ID,
                    "type": "text",
                    "body": "must not send",
                },
            )

        self.assertEqual(client.send_requests, [])

    def test_archive_and_unarchive_only_change_the_requesting_membership(self):
        recipient_archive = "2026-11-29T10:00:00+00:00"
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            memberships=[
                {
                    "profile_id": SUPERADMIN_ID,
                    "conversation_id": CONVERSATION_ID,
                    "archived_at": None,
                },
                {
                    "profile_id": RECIPIENT_ID,
                    "conversation_id": CONVERSATION_ID,
                    "archived_at": recipient_archive,
                },
            ],
        )

        archived = store.archive_conversation(
            SUPERADMIN_ID,
            CONVERSATION_ID,
        )
        memberships = client.tables["direct_conversation_members"].rows
        sender_membership = next(
            row for row in memberships if row["profile_id"] == SUPERADMIN_ID
        )
        recipient_membership = next(
            row for row in memberships if row["profile_id"] == RECIPIENT_ID
        )
        self.assertTrue(archived["archived"])
        self.assertIsNotNone(sender_membership["archived_at"])
        self.assertEqual(recipient_membership["archived_at"], recipient_archive)

        restored = store.unarchive_conversation(
            SUPERADMIN_ID,
            CONVERSATION_ID,
        )

        self.assertFalse(restored["archived"])
        self.assertIsNone(sender_membership["archived_at"])
        self.assertEqual(recipient_membership["archived_at"], recipient_archive)

    def test_recipient_search_includes_all_statuses_and_roles_without_extra_fields(self):
        profiles = [
            self.active_superadmin(),
            profile(
                "22222222-2222-4222-8222-222222222222",
                "zeta.admin",
                "Admin",
                "inactive",
                daycare_id="daycare-1",
            ),
            profile(
                "33333333-3333-4333-8333-333333333333",
                "alpha.teacher",
                "Teacher",
                "archived",
                daycare_id="daycare-2",
            ),
            profile(
                "44444444-4444-4444-8444-444444444444",
                "beta.student",
                "Student",
                "active",
                daycare_id="daycare-3",
            ),
        ]
        store, client = self.make_store(profiles=profiles)

        result = store.list_recipients(
            SUPERADMIN_ID,
            query="",
            cursor=0,
            limit=20,
        )

        self.assertEqual(
            {item["status"] for item in result["recipients"]},
            {"active", "inactive", "archived"},
        )
        self.assertEqual(
            {item["role"] for item in result["recipients"]},
            {"Admin", "Teacher", "Student"},
        )
        self.assertTrue(
            all(
                set(item) == {"id", "username", "role", "status"}
                for item in result["recipients"]
            )
        )
        self.assertNotIn(
            SUPERADMIN_ID,
            {item["id"] for item in result["recipients"]},
        )
        self.assertEqual(
            client.rpc_calls[1],
            (
                "list_superadmin_message_recipients",
                {
                    "p_profile_id": SUPERADMIN_ID,
                    "p_search": "",
                    "p_cursor": 0,
                    "p_limit": 20,
                },
            ),
        )

    def test_recipient_search_is_ordered_and_returns_a_bounded_next_cursor(self):
        profiles = [
            self.active_superadmin(),
            profile(str(uuid4()), "dm.charlie", "Admin", "active"),
            profile(str(uuid4()), "dm.alpha", "Teacher", "inactive"),
            profile(str(uuid4()), "dm.bravo", "Student", "archived"),
            profile(str(uuid4()), "other.account", "Student", "active"),
        ]
        store, _client = self.make_store(profiles=profiles)

        result = store.list_recipients(
            SUPERADMIN_ID,
            query="dm.",
            cursor=1,
            limit=1,
        )

        self.assertEqual(
            [item["username"] for item in result["recipients"]],
            ["dm.bravo"],
        )
        self.assertEqual(result["next_cursor"], "2")

    def test_conversation_lists_keep_inbox_and_archive_separate_and_ordered(self):
        rows = [
            {
                "profile_id": SUPERADMIN_ID,
                "conversation_id": "10000000-0000-4000-8000-000000000001",
                "archived": False,
                "last_activity_at": "2026-12-01T12:00:00+00:00",
                "recipient": {
                    "id": "20000000-0000-4000-8000-000000000001",
                    "username": "alpha.admin",
                    "role": "Admin",
                    "status": "inactive",
                },
            },
            {
                "profile_id": SUPERADMIN_ID,
                "conversation_id": "10000000-0000-4000-8000-000000000002",
                "archived": False,
                "last_activity_at": "2026-12-01T11:00:00+00:00",
                "recipient": {
                    "id": "20000000-0000-4000-8000-000000000002",
                    "username": "beta.teacher",
                    "role": "Teacher",
                    "status": "archived",
                },
            },
            {
                "profile_id": SUPERADMIN_ID,
                "conversation_id": "10000000-0000-4000-8000-000000000003",
                "archived": True,
                "last_activity_at": "2026-12-01T13:00:00+00:00",
                "recipient": {
                    "id": "20000000-0000-4000-8000-000000000003",
                    "username": "archived.student",
                    "role": "Student",
                    "status": "active",
                },
            },
        ]
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            conversations=rows,
        )

        inbox = store.list_conversations(
            SUPERADMIN_ID,
            folder="inbox",
            query="",
            cursor=0,
            limit=20,
        )
        archive = store.list_conversations(
            SUPERADMIN_ID,
            folder="archive",
            query="",
            cursor=0,
            limit=20,
        )

        self.assertEqual(
            [item["recipient"]["username"] for item in inbox["conversations"]],
            ["alpha.admin", "beta.teacher"],
        )
        self.assertEqual(
            [item["recipient"]["username"] for item in archive["conversations"]],
            ["archived.student"],
        )
        self.assertEqual(
            client.rpc_calls[1][1]["p_folder"],
            "inbox",
        )
        self.assertEqual(
            client.rpc_calls[3][1]["p_folder"],
            "archive",
        )

    def test_conversation_search_is_inbox_only_and_independent_from_recipients(self):
        rows = [
            {
                "profile_id": SUPERADMIN_ID,
                "conversation_id": CONVERSATION_ID,
                "archived": True,
                "last_activity_at": "2026-12-01T12:00:00+00:00",
                "recipient": {
                    "id": "22222222-2222-4222-8222-222222222222",
                    "username": "inactive.account",
                    "role": "Admin",
                    "status": "inactive",
                },
            },
            {
                "profile_id": SUPERADMIN_ID,
                "conversation_id": OTHER_CONVERSATION_ID,
                "archived": False,
                "last_activity_at": "2026-12-01T11:00:00+00:00",
                "recipient": {
                    "id": "33333333-3333-4333-8333-333333333333",
                    "username": "inactive.account",
                    "role": "Teacher",
                    "status": "archived",
                },
            },
        ]
        profiles = [
            self.active_superadmin(),
            profile(
                "22222222-2222-4222-8222-222222222222",
                "inactive.account",
                "Admin",
                "inactive",
            ),
        ]
        store, client = self.make_store(profiles=profiles, conversations=rows)

        searched = store.search_conversations(
            SUPERADMIN_ID,
            query="inactive",
            cursor=0,
            limit=20,
        )
        recipients = store.list_recipients(
            SUPERADMIN_ID,
            query="inactive",
            cursor=0,
            limit=20,
        )

        self.assertEqual(
            [item["conversation_id"] for item in searched["conversations"]],
            [OTHER_CONVERSATION_ID],
        )
        self.assertEqual(
            [item["username"] for item in recipients["recipients"]],
            ["inactive.account"],
        )
        self.assertEqual(client.rpc_calls[1][1]["p_folder"], "inbox")
        self.assertEqual(client.rpc_calls[1][1]["p_search"], "inactive")
        self.assertEqual(client.rpc_calls[3][1]["p_search"], "inactive")

    def test_nonparticipant_never_queries_or_returns_conversation_messages(self):
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            memberships=[],
            messages=[
                message(
                    "aaaaaaaa-0000-4000-8000-000000000001",
                    "2026-12-01T10:00:00+00:00",
                    "must not be read",
                )
            ],
        )

        with self.assertRaises(SuperAdminMessageNotFound):
            store.list_messages(
                SUPERADMIN_ID,
                CONVERSATION_ID,
                before=None,
                limit=20,
            )

        self.assertIn("direct_conversation_members", client.table_accesses)
        self.assertNotIn("direct_messages", client.table_accesses)

    def test_inactive_or_wrong_role_profile_is_denied_before_read_rpc(self):
        store, client = self.make_store(
            profiles=[
                profile(
                    SUPERADMIN_ID,
                    "inactive.admin",
                    "Admin",
                    "inactive",
                )
            ]
        )

        with self.assertRaises(SuperAdminMessageForbidden):
            store.list_recipients(
                SUPERADMIN_ID,
                query="",
                cursor=0,
                limit=20,
            )

        self.assertEqual(
            [name for name, _params in client.rpc_calls],
            ["is_active_superadmin_message_reader"],
        )

    def test_message_history_is_ordered_and_uses_an_authorized_before_cursor(self):
        older = message(
            "aaaaaaaa-0000-4000-8000-000000000001",
            "2026-12-01T10:00:00+00:00",
            "older",
        )
        middle = message(
            "aaaaaaaa-0000-4000-8000-000000000002",
            "2026-12-01T11:00:00+00:00",
            "middle",
        )
        newer = message(
            "aaaaaaaa-0000-4000-8000-000000000003",
            "2026-12-01T12:00:00+00:00",
            "newer",
        )
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            memberships=[
                {
                    "profile_id": SUPERADMIN_ID,
                    "conversation_id": CONVERSATION_ID,
                }
            ],
            messages=[newer, older, middle],
        )

        first_page = store.list_messages(
            SUPERADMIN_ID,
            CONVERSATION_ID,
            before=None,
            limit=2,
        )
        previous_page = store.list_messages(
            SUPERADMIN_ID,
            CONVERSATION_ID,
            before=first_page["next_before"],
            limit=2,
        )

        self.assertEqual(
            [item["text"] for item in first_page["messages"]],
            ["middle", "newer"],
        )
        self.assertEqual(
            first_page["next_before"],
            middle["id"],
        )
        self.assertEqual(
            [item["text"] for item in previous_page["messages"]],
            ["older"],
        )
        self.assertTrue(
            all(
                set(item)
                == {
                    "id",
                    "conversation_id",
                    "sender_id",
                    "type",
                    "text",
                    "sent_at",
                    "delivered_at",
                    "seen_at",
                }
                for item in first_page["messages"] + previous_page["messages"]
            )
        )
        self.assertGreaterEqual(
            client.table_accesses.count("direct_conversation_members"),
            2,
        )

    def test_message_history_does_not_accept_a_cursor_from_another_conversation(self):
        store, client = self.make_store(
            profiles=[self.active_superadmin()],
            memberships=[
                {
                    "profile_id": SUPERADMIN_ID,
                    "conversation_id": CONVERSATION_ID,
                }
            ],
            messages=[
                message(
                    "aaaaaaaa-0000-4000-8000-000000000001",
                    "2026-12-01T10:00:00+00:00",
                    "private to another thread",
                    conversation_id=OTHER_CONVERSATION_ID,
                )
            ],
        )

        with self.assertRaises(SuperAdminMessageNotFound):
            store.list_messages(
                SUPERADMIN_ID,
                CONVERSATION_ID,
                before="aaaaaaaa-0000-4000-8000-000000000001",
                limit=20,
            )

        self.assertEqual(
            [row["body"] for row in client.tables["direct_messages"].rows],
            ["private to another thread"],
        )
        self.assertIn("direct_messages", client.table_accesses)

    def test_history_pagination_is_stable_when_multiple_messages_share_a_timestamp(self):
        sent_at = "2026-12-01T10:00:00+00:00"
        rows = [
            message(
                f"aaaaaaaa-0000-4000-8000-00000000000{sequence}",
                sent_at,
                text,
            )
            for sequence, text in enumerate(
                ("first", "second", "third", "fourth"),
                start=1,
            )
        ]
        store, _client = self.make_store(
            profiles=[self.active_superadmin()],
            memberships=[
                {
                    "profile_id": SUPERADMIN_ID,
                    "conversation_id": CONVERSATION_ID,
                }
            ],
            messages=rows,
        )

        latest = store.list_messages(
            SUPERADMIN_ID,
            CONVERSATION_ID,
            before=None,
            limit=2,
        )
        previous = store.list_messages(
            SUPERADMIN_ID,
            CONVERSATION_ID,
            before=latest["next_before"],
            limit=2,
        )

        self.assertEqual(
            [item["text"] for item in latest["messages"]],
            ["third", "fourth"],
        )
        self.assertEqual(
            [item["text"] for item in previous["messages"]],
            ["first", "second"],
        )
        self.assertIsNone(previous["next_before"])

    def test_expired_messages_are_hidden_even_before_retention_cleanup_runs(self):
        now = datetime.now(timezone.utc)
        expired = message(
            "aaaaaaaa-0000-4000-8000-000000000001",
            (now - timedelta(days=366)).isoformat(),
            "expired",
        )
        recent = message(
            "aaaaaaaa-0000-4000-8000-000000000002",
            (now - timedelta(days=10)).isoformat(),
            "still retained",
        )
        store, _client = self.make_store(
            profiles=[self.active_superadmin()],
            memberships=[
                {
                    "profile_id": SUPERADMIN_ID,
                    "conversation_id": CONVERSATION_ID,
                }
            ],
            messages=[expired, recent],
        )

        result = store.list_messages(
            SUPERADMIN_ID,
            CONVERSATION_ID,
            before=None,
            limit=20,
        )

        self.assertEqual(
            [item["text"] for item in result["messages"]],
            ["still retained"],
        )

    def test_expired_message_cannot_be_used_as_a_history_cursor(self):
        expired_id = "aaaaaaaa-0000-4000-8000-000000000001"
        expired = message(
            expired_id,
            (datetime.now(timezone.utc) - timedelta(days=366)).isoformat(),
            "expired",
        )
        store, _client = self.make_store(
            profiles=[self.active_superadmin()],
            memberships=[
                {
                    "profile_id": SUPERADMIN_ID,
                    "conversation_id": CONVERSATION_ID,
                }
            ],
            messages=[expired],
        )

        with self.assertRaises(SuperAdminMessageNotFound):
            store.list_messages(
                SUPERADMIN_ID,
                CONVERSATION_ID,
                before=expired_id,
                limit=20,
            )


if __name__ == "__main__":
    unittest.main()
