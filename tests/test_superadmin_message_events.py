import json
import unittest
from datetime import timezone

from roles.superadmin.messages.events import (
    MessageEventCursor,
    SuperAdminMessageEventBroker,
    format_sse_message,
    iter_message_event_stream,
    parse_redis_event,
    profile_channel,
)


PROFILE_ID = "11111111-1111-4111-8111-111111111111"
OTHER_PROFILE_ID = "22222222-2222-4222-8222-222222222222"
CONVERSATION_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
MESSAGE_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
SENT_AT = "2026-12-01T12:00:00.123456+00:00"


class FakePubSub:
    def __init__(self, messages=()):
        self.channels = []
        self.closed = False
        self.messages = list(messages)

    def subscribe(self, channel):
        self.channels.append(channel)

    def get_message(self, *, ignore_subscribe_messages, timeout):
        self.assert_poll_options = (ignore_subscribe_messages, timeout)
        if self.messages:
            return self.messages.pop(0)
        raise RuntimeError("stop fake stream")

    def close(self):
        self.closed = True


class FakeRedis:
    def __init__(self):
        self.published = []
        self.pubsub_client = FakePubSub()
        self.failure = None

    def publish(self, channel, payload):
        if self.failure is not None:
            raise self.failure
        self.published.append((channel, payload))
        return 1

    def pubsub(self):
        return self.pubsub_client


class FakeEventStore:
    def __init__(self, pages):
        self.pages = list(pages)
        self.cursors = []
        self.active_checks = []

    def ensure_active_superadmin(self, profile_id):
        self.active_checks.append(profile_id)

    def list_message_events(self, profile_id, after, *, limit):
        self.cursors.append((profile_id, after, limit))
        page = self.pages.pop(0)
        if isinstance(page, Exception):
            raise page
        return page


class SuperAdminMessageEventTests(unittest.TestCase):
    def test_profile_channels_are_canonical_and_isolated(self):
        first = profile_channel(PROFILE_ID.upper())
        second = profile_channel(OTHER_PROFILE_ID)

        self.assertEqual(
            first,
            "icare:superadmin-messages:user:11111111-1111-4111-8111-111111111111",
        )
        self.assertNotEqual(first, second)
        with self.assertRaises(ValueError):
            profile_channel("not-a-profile-id")

    def test_publish_sends_only_ids_to_each_distinct_profile_channel(self):
        redis_client = FakeRedis()
        broker = SuperAdminMessageEventBroker(redis_client)

        delivered = broker.publish_message(
            (PROFILE_ID, OTHER_PROFILE_ID, PROFILE_ID),
            CONVERSATION_ID,
            MESSAGE_ID,
        )

        self.assertTrue(delivered)
        self.assertEqual(
            [channel for channel, _payload in redis_client.published],
            [profile_channel(PROFILE_ID), profile_channel(OTHER_PROFILE_ID)],
        )
        for _channel, payload in redis_client.published:
            self.assertEqual(
                json.loads(payload),
                {
                    "conversation_id": CONVERSATION_ID,
                    "message_id": MESSAGE_ID,
                },
            )

    def test_publish_failure_is_reported_without_raising(self):
        redis_client = FakeRedis()
        redis_client.failure = RuntimeError("redis internals")
        broker = SuperAdminMessageEventBroker(redis_client)

        self.assertFalse(
            broker.publish_message((PROFILE_ID,), CONVERSATION_ID, MESSAGE_ID)
        )

    def test_subscription_uses_only_the_server_derived_profile_channel(self):
        redis_client = FakeRedis()
        broker = SuperAdminMessageEventBroker(redis_client)

        pubsub = broker.subscribe(PROFILE_ID)

        self.assertIs(pubsub, redis_client.pubsub_client)
        self.assertEqual(pubsub.channels, [profile_channel(PROFILE_ID)])

    def test_reconnect_cursor_is_strict_and_normalizes_utc(self):
        cursor = MessageEventCursor.parse(
            f"{SENT_AT}~{MESSAGE_ID.upper()}"
        )

        self.assertEqual(cursor.message_id, MESSAGE_ID)
        self.assertEqual(cursor.sent_at.tzinfo, timezone.utc)
        self.assertEqual(cursor.to_header(), f"{SENT_AT}~{MESSAGE_ID}")
        for invalid in (
            "",
            "message-id",
            f"2026-12-01T12:00:00~{MESSAGE_ID}",
            f"{SENT_AT}~not-a-uuid",
            f"{SENT_AT}~{MESSAGE_ID}\r\ninjected",
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    MessageEventCursor.parse(invalid)

    def test_sse_message_contains_only_ids_and_uses_a_composite_cursor(self):
        event = format_sse_message({
            "conversation_id": CONVERSATION_ID,
            "message_id": MESSAGE_ID,
            "sent_at": SENT_AT,
        })

        self.assertIn(f"id: {SENT_AT}~{MESSAGE_ID}\n", event)
        self.assertIn("event: message\n", event)
        self.assertIn(
            "data: "
            + json.dumps(
                {
                    "conversation_id": CONVERSATION_ID,
                    "message_id": MESSAGE_ID,
                },
                separators=(",", ":"),
                sort_keys=True,
            )
            + "\n\n",
            event,
        )
        self.assertNotIn("sent_at", event)
        self.assertNotIn("body", event)

    def test_redis_events_require_exact_uuid_fields(self):
        decoded = parse_redis_event(json.dumps({
            "conversation_id": CONVERSATION_ID,
            "message_id": MESSAGE_ID,
        }).encode("utf-8"))
        self.assertEqual(
            decoded,
            {
                "conversation_id": CONVERSATION_ID,
                "message_id": MESSAGE_ID,
            },
        )
        for payload in (
            b"not-json",
            b"x" * 513,
            json.dumps({
                "conversation_id": CONVERSATION_ID,
                "message_id": MESSAGE_ID,
                "body": "not allowed",
            }),
            json.dumps({
                "conversation_id": CONVERSATION_ID,
                "message_id": "not-a-uuid",
            }),
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    parse_redis_event(payload)

    def test_replay_is_ordered_by_postgres_and_duplicate_pubsub_hints_are_ignored(self):
        first = {
            "message_id": "10000000-0000-4000-8000-000000000001",
            "conversation_id": CONVERSATION_ID,
            "sent_at": "2026-12-01T12:00:01.000000+00:00",
        }
        second = {
            "message_id": "20000000-0000-4000-8000-000000000002",
            "conversation_id": CONVERSATION_ID,
            "sent_at": "2026-12-01T12:00:02.000000+00:00",
        }
        third = {
            "message_id": "30000000-0000-4000-8000-000000000003",
            "conversation_id": CONVERSATION_ID,
            "sent_at": "2026-12-01T12:00:03.000000+00:00",
        }
        pubsub = FakePubSub([
            {
                "type": "message",
                "data": json.dumps({
                    "conversation_id": CONVERSATION_ID,
                    "message_id": third["message_id"],
                }).encode("utf-8"),
            },
            {
                "type": "message",
                "data": json.dumps({
                    "conversation_id": CONVERSATION_ID,
                    "message_id": second["message_id"],
                }).encode("utf-8"),
            },
        ])
        store = FakeEventStore([
            {"events": [first, second], "has_more": False},
            {"events": [third], "has_more": False},
            {"events": [], "has_more": False},
        ])
        cursor = MessageEventCursor.from_values(
            "2026-12-01T12:00:00.000000+00:00",
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        )
        stream = iter_message_event_stream(
            store,
            pubsub,
            PROFILE_ID,
            cursor,
            revalidate=lambda: True,
        )

        frames = [next(stream), next(stream), next(stream)]
        with self.assertRaises(StopIteration):
            next(stream)

        for event, frame in zip((first, second, third), frames):
            self.assertIn(event["message_id"], frame)
        self.assertEqual(len(store.cursors), 3)
        self.assertEqual(
            [call[1].message_id if call[1] else None for call in store.cursors],
            [
                "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                second["message_id"],
                third["message_id"],
            ],
        )
        self.assertTrue(pubsub.closed)
        self.assertEqual(store.active_checks, [PROFILE_ID])

    def test_new_stream_uses_latest_row_as_baseline_and_closes_on_revalidation_failure(self):
        latest = {
            "message_id": MESSAGE_ID,
            "conversation_id": CONVERSATION_ID,
            "sent_at": SENT_AT,
        }
        pubsub = FakePubSub([])
        store = FakeEventStore([
            {"events": [latest], "has_more": False},
        ])
        revalidation_calls = []
        stream = iter_message_event_stream(
            store,
            pubsub,
            PROFILE_ID,
            None,
            revalidate=lambda: revalidation_calls.append(True) or False,
            revalidate_interval_seconds=0,
            max_lifetime_seconds=1,
        )

        frame = next(stream)
        self.assertIn(MESSAGE_ID, frame)
        with self.assertRaises(StopIteration):
            next(stream)

        self.assertEqual(store.cursors[0][1], None)
        self.assertEqual(store.active_checks, [PROFILE_ID])
        self.assertEqual(revalidation_calls, [True])
        self.assertTrue(pubsub.closed)

    def test_catchup_storage_failure_closes_without_exposing_provider_details(self):
        pubsub = FakePubSub([])
        store = FakeEventStore([
            RuntimeError("private database detail"),
        ])
        stream = iter_message_event_stream(
            store,
            pubsub,
            PROFILE_ID,
            None,
            revalidate=lambda: True,
        )

        self.assertEqual(list(stream), [])
        self.assertTrue(pubsub.closed)


if __name__ == "__main__":
    unittest.main()
