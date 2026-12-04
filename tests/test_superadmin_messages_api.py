import unittest
from unittest.mock import patch
from uuid import uuid4

from flask import session

from app import app
from werkzeug.datastructures import MultiDict
from core.auth import (
    CSRF_SESSION_KEY,
    AuthenticatedUser,
    AuthenticationResult,
    SessionTokens,
)
from roles.superadmin.messages.events import MessageEventCursor
from roles.superadmin.messages.store import (
    SuperAdminMessageConflict,
    SuperAdminMessageNotFound,
    SuperAdminMessageUnavailable,
)


IDENTITIES = {
    role: AuthenticatedUser(
        id=str(uuid4()),
        username=role.lower(),
        role=role,
        daycare_id=None if role == "SuperAdmin" else str(uuid4()),
    )
    for role in ("SuperAdmin", "Admin", "Teacher", "Student")
}
CONVERSATION_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
RECIPIENT_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
CLIENT_MESSAGE_ID = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
CSRF_TOKEN = "superadmin-messages-csrf"


class FakeIdentityProvider:
    def validate_session(self, access_token, refresh_token, user_id):
        user = next(user for user in IDENTITIES.values() if user.id == user_id)
        return AuthenticationResult(
            user,
            SessionTokens(access_token, refresh_token, None),
        )


class FakePubSub:
    def __init__(self):
        self.closed = False

    def get_message(self, **_options):
        raise RuntimeError("end fake stream")

    def close(self):
        self.closed = True


class FakeMessageEventBroker:
    def __init__(self):
        self.profile_ids = []
        self.pubsub = FakePubSub()

    def subscribe(self, profile_id):
        self.profile_ids.append(profile_id)
        return self.pubsub


class FakeMessageStore:
    def __init__(self):
        self.calls = []
        self.failure = None
        self.event_result = {"events": [], "has_more": False}

    def _call(self, name, *args, **kwargs):
        self.calls.append((name, args, kwargs))
        if self.failure is not None:
            raise self.failure
        if name == "list_message_events":
            return self.event_result
        if name == "list_recipients":
            return {"recipients": [], "next_cursor": None}
        if name in {"list_conversations", "search_conversations"}:
            return {"conversations": [], "next_cursor": None}
        if name == "list_messages":
            return {"messages": [], "next_before": None}
        if name == "archive_conversation":
            return {"conversation_id": args[1], "archived": True}
        if name == "unarchive_conversation":
            return {"conversation_id": args[1], "archived": False}
        return {
            "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
            "conversation_id": CONVERSATION_ID,
            "sender_id": IDENTITIES["SuperAdmin"].id,
            "type": "text",
            "text": "Persisted message",
            "sent_at": "2026-12-01T12:00:00+00:00",
            "delivered_at": None,
            "seen_at": None,
        }

    def ensure_active_superadmin(self, profile_id):
        return self._call("ensure_active_superadmin", profile_id)

    def list_message_events(self, profile_id, after, *, limit):
        return self._call(
            "list_message_events",
            profile_id,
            after,
            limit=limit,
        )

    def list_recipients(self, profile_id, **params):
        return self._call("list_recipients", profile_id, **params)

    def list_conversations(self, profile_id, **params):
        return self._call("list_conversations", profile_id, **params)

    def search_conversations(self, profile_id, **params):
        return self._call("search_conversations", profile_id, **params)

    def list_messages(self, profile_id, conversation_id, **params):
        return self._call(
            "list_messages",
            profile_id,
            conversation_id,
            **params,
        )

    def send_first_message(self, profile_id, payload):
        return self._call("send_first_message", profile_id, payload)

    def send_message(self, profile_id, conversation_id, payload):
        return self._call("send_message", profile_id, conversation_id, payload)

    def archive_conversation(self, profile_id, conversation_id):
        return self._call("archive_conversation", profile_id, conversation_id)

    def unarchive_conversation(self, profile_id, conversation_id):
        return self._call("unarchive_conversation", profile_id, conversation_id)


class SuperAdminMessagesApiTests(unittest.TestCase):
    def setUp(self):
        self.store = FakeMessageStore()
        extensions = patch.dict(app.extensions, {
            "icare_auth_provider": FakeIdentityProvider(),
            "icare_superadmin_message_store": self.store,
            "icare_superadmin_message_event_broker": FakeMessageEventBroker(),
        })
        config = patch.dict(app.config, {
            "AUTH_LOGIN_ENABLED": True,
            "APP_ENV": "development",
        })
        extensions.start()
        config.start()
        self.addCleanup(extensions.stop)
        self.addCleanup(config.stop)

    def client_for(self, role=None):
        client = app.test_client()
        if role is not None:
            identity = IDENTITIES[role]
            with client.session_transaction() as state:
                state["_user_id"] = identity.id
                state["access_token"] = "messages-test-access"
                state["refresh_token"] = "messages-test-refresh"
                state[CSRF_SESSION_KEY] = CSRF_TOKEN
        return client

    def test_message_read_routes_use_exact_queries_and_no_store_envelopes(self):
        client = self.client_for("SuperAdmin")
        page = client.get("/super_admin/messages")
        self.assertEqual(page.status_code, 200)
        self.assertIn("no-store", page.headers["Cache-Control"])
        requests = (
            (
                "/api/superadmin/messages/recipients?q=teacher&cursor=20&limit=10",
                "list_recipients",
                {
                    "query": "teacher",
                    "cursor": 20,
                    "limit": 10,
                },
            ),
            (
                "/api/superadmin/messages/conversations"
                "?folder=archive&cursor=0&limit=20",
                "list_conversations",
                {
                    "folder": "archive",
                    "query": "",
                    "cursor": 0,
                    "limit": 20,
                },
            ),
            (
                "/api/superadmin/messages/conversations/search"
                "?q=teacher&cursor=0&limit=5",
                "search_conversations",
                {"query": "teacher", "cursor": 0, "limit": 5},
            ),
            (
                f"/api/superadmin/messages/conversations/{CONVERSATION_ID}"
                "/messages?before=&limit=25",
                "list_messages",
                {"before": None, "limit": 25},
            ),
        )

        for path, method, params in requests:
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn("data", response.get_json())
                self.assertIn("no-store", response.headers["Cache-Control"])
                self.assertEqual(self.store.calls[-1][0], method)
                self.assertEqual(self.store.calls[-1][2], params)

    def test_read_queries_reject_unknown_or_repeated_parameters(self):
        client = self.client_for("SuperAdmin")

        for path in (
            "/api/superadmin/messages/recipients?q=one&q=two",
            "/api/superadmin/messages/conversations?folder=inbox&other=value",
            "/api/superadmin/messages/conversations/search?limit=10&limit=20",
        ):
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.store.calls, [])
                self.assertIn("no-store", response.headers["Cache-Control"])

    def test_api_routing_errors_use_json_error_envelopes(self):
        client = self.client_for("SuperAdmin")

        wrong_method = client.post("/api/superadmin/messages/recipients")
        unknown_route = client.get("/api/superadmin/messages/not-a-route")

        for response, status in ((wrong_method, 405), (unknown_route, 404)):
            with self.subTest(status=status):
                self.assertEqual(response.status_code, status)
                self.assertEqual(set(response.get_json()), {"error"})
                self.assertEqual(
                    response.get_json()["error"],
                    "The message request could not be completed.",
                )
                self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(self.store.calls, [])

    def test_events_stream_uses_authenticated_profile_cursor_and_no_store(self):
        client = self.client_for("SuperAdmin")
        message_id = "dddddddd-dddd-4ddd-8ddd-dddddddddddd"
        event = {
            "message_id": message_id,
            "conversation_id": CONVERSATION_ID,
            "sent_at": "2026-12-01T12:00:00.123456+00:00",
        }
        self.store.event_result = {"events": [event], "has_more": False}
        broker = app.extensions["icare_superadmin_message_event_broker"]
        cursor = (
            "2026-12-01T11:59:59.000000+00:00"
            "~eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
        )
        with patch.dict(
            app.config,
            {"MESSAGE_EVENT_STREAM_MAX_LIFETIME_SECONDS": 0},
        ):
            response = client.get(
                "/api/superadmin/messages/events",
                headers={"Last-Event-ID": cursor},
                buffered=True,
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.mimetype.startswith("text/event-stream"))
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(
            response.headers["X-Accel-Buffering"],
            "no",
        )
        body = response.get_data(as_text=True)
        self.assertIn(message_id, body)
        self.assertNotIn("sent_at", body)
        self.assertNotIn("body", body)
        self.assertEqual(broker.profile_ids, [IDENTITIES["SuperAdmin"].id])
        self.assertTrue(broker.pubsub.closed)
        self.assertEqual(
            self.store.calls[-1],
            (
                "list_message_events",
                (
                    IDENTITIES["SuperAdmin"].id,
                    MessageEventCursor.parse(cursor),
                ),
                {"limit": 100},
            ),
        )

    def test_events_stream_stops_once_the_session_has_expired(self):
        def fake_stream(store, pubsub, profile_id, cursor, *, revalidate, **kwargs):
            yield f"{revalidate()},"
            session["last_active_at"] = 0
            yield f"{revalidate()}"

        with patch(
            "roles.superadmin.messages.routes.iter_message_event_stream",
            fake_stream,
        ):
            response = self.client_for("SuperAdmin").get(
                "/api/superadmin/messages/events", buffered=True
            )

        self.assertEqual(response.get_data(as_text=True), "True,False")

    def test_events_stream_rejects_invalid_cursors_before_subscribing(self):
        broker = app.extensions["icare_superadmin_message_event_broker"]
        response = self.client_for("SuperAdmin").get(
            "/api/superadmin/messages/events?cursor=not-a-cursor",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.get_json()), {"error"})
        self.assertEqual(broker.profile_ids, [])
        self.assertEqual(self.store.calls, [])

    def test_events_stream_accepts_initial_query_cursor(self):
        cursor = (
            "2026-12-01T11:59:59.000000+00:00"
            "~eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee"
        )
        with patch.dict(
            app.config,
            {"MESSAGE_EVENT_STREAM_MAX_LIFETIME_SECONDS": 0},
        ):
            response = self.client_for("SuperAdmin").get(
                "/api/superadmin/messages/events",
                query_string={"cursor": cursor},
                buffered=True,
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.store.calls[-1],
            (
                "list_message_events",
                (
                    IDENTITIES["SuperAdmin"].id,
                    MessageEventCursor.parse(cursor),
                ),
                {"limit": 100},
            ),
        )

    def test_events_stream_requires_configured_redis(self):
        app.extensions.pop("icare_superadmin_message_event_broker")
        response = self.client_for("SuperAdmin").get(
            "/api/superadmin/messages/events",
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(set(response.get_json()), {"error"})
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_anonymous_and_non_superadmin_roles_are_denied_on_all_routes(self):
        routes = (
            ("GET", "/super_admin/messages"),
            ("GET", "/api/superadmin/messages/recipients"),
            ("GET", "/api/superadmin/messages/events"),
            ("GET", "/api/superadmin/messages/conversations?folder=inbox"),
            ("GET", "/api/superadmin/messages/conversations/search"),
            (
                "GET",
                f"/api/superadmin/messages/conversations/{CONVERSATION_ID}/messages",
            ),
            ("POST", "/api/superadmin/messages/conversations"),
            (
                "POST",
                f"/api/superadmin/messages/conversations/{CONVERSATION_ID}/messages",
            ),
            (
                "POST",
                f"/api/superadmin/messages/conversations/{CONVERSATION_ID}/archive",
            ),
            (
                "POST",
                f"/api/superadmin/messages/conversations/{CONVERSATION_ID}/unarchive",
            ),
        )

        for method, path in routes:
            with self.subTest(method=method, path=path, role="anonymous"):
                response = self.client_for().open(path, method=method)
                self.assertEqual(
                    response.status_code,
                    302 if path == "/super_admin/messages" else 401,
                )
                if path.startswith("/api/"):
                    self.assertIn("no-store", response.headers["Cache-Control"])

            for role in ("Admin", "Teacher", "Student"):
                with self.subTest(method=method, path=path, role=role):
                    response = self.client_for(role).open(path, method=method)
                    self.assertEqual(response.status_code, 403)
                    if path.startswith("/api/"):
                        self.assertIn(
                            "no-store",
                            response.headers["Cache-Control"],
                        )
        self.assertEqual(self.store.calls, [])

    def test_mutations_require_csrf_and_reject_unsupported_fields(self):
        client = self.client_for("SuperAdmin")
        first_send = "/api/superadmin/messages/conversations"
        payload = {
            "recipient_id": RECIPIENT_ID,
            "client_message_id": CLIENT_MESSAGE_ID,
            "type": "text",
            "body": "Hello.",
        }

        missing_csrf = client.post(first_send, data=payload)
        unsupported = client.post(
            first_send,
            data={**payload, "csrf_token": CSRF_TOKEN, "sender_id": RECIPIENT_ID},
        )
        unsupported_query = client.post(
            f"{first_send}?unexpected=value",
            data={**payload, "csrf_token": CSRF_TOKEN},
        )
        duplicate_field = client.post(
            first_send,
            data=MultiDict([
                ("recipient_id", RECIPIENT_ID),
                ("client_message_id", CLIENT_MESSAGE_ID),
                ("type", "text"),
                ("body", "First body."),
                ("body", "Second body."),
                ("csrf_token", CSRF_TOKEN),
            ]),
        )
        self.assertEqual(missing_csrf.status_code, 400)
        self.assertEqual(unsupported.status_code, 400)
        self.assertEqual(unsupported_query.status_code, 400)
        self.assertEqual(duplicate_field.status_code, 400)
        self.assertEqual(self.store.calls, [])

        response = client.post(
            first_send,
            data={**payload, "csrf_token": CSRF_TOKEN},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.store.calls[-1],
            (
                "send_first_message",
                (
                    IDENTITIES["SuperAdmin"].id,
                    {
                        "recipient_id": RECIPIENT_ID,
                        "client_message_id": CLIENT_MESSAGE_ID,
                        "type": "text",
                        "body": "Hello.",
                    },
                ),
                {},
            ),
        )
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_message_body_limit_accepts_two_thousand_multibyte_characters(self):
        body = "𐍈" * 2_000
        response = self.client_for("SuperAdmin").post(
            "/api/superadmin/messages/conversations",
            data={
                "recipient_id": RECIPIENT_ID,
                "client_message_id": CLIENT_MESSAGE_ID,
                "type": "text",
                "body": body,
                "csrf_token": CSRF_TOKEN,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.store.calls[-1][1][1]["body"], body)

    def test_existing_send_and_archive_actions_require_csrf(self):
        client = self.client_for("SuperAdmin")
        message_payload = {
            "client_message_id": CLIENT_MESSAGE_ID,
            "type": "text",
            "body": "Hello.",
        }
        paths_and_payloads = (
            (
                f"/api/superadmin/messages/conversations/{CONVERSATION_ID}/messages",
                message_payload,
            ),
            (
                f"/api/superadmin/messages/conversations/{CONVERSATION_ID}/archive",
                {},
            ),
            (
                f"/api/superadmin/messages/conversations/{CONVERSATION_ID}/unarchive",
                {},
            ),
        )

        for path, payload in paths_and_payloads:
            with self.subTest(path=path):
                response = client.post(path, data=payload)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.store.calls, [])

        sent = client.post(
            paths_and_payloads[0][0],
            data={**message_payload, "csrf_token": CSRF_TOKEN},
        )
        archived = client.post(
            paths_and_payloads[1][0],
            data={"csrf_token": CSRF_TOKEN},
        )
        unarchived = client.post(
            paths_and_payloads[2][0],
            data={"csrf_token": CSRF_TOKEN},
        )
        self.assertEqual([sent.status_code, archived.status_code, unarchived.status_code], [200, 200, 200])
        self.assertEqual(
            [call[0] for call in self.store.calls],
            ["send_message", "archive_conversation", "unarchive_conversation"],
        )
        self.assertEqual(
            self.store.calls[0][1],
            (
                IDENTITIES["SuperAdmin"].id,
                CONVERSATION_ID,
                {
                    "client_message_id": CLIENT_MESSAGE_ID,
                    "type": "text",
                    "body": "Hello.",
                },
            ),
        )
        self.assertTrue(archived.get_json()["data"]["archived"])
        self.assertFalse(unarchived.get_json()["data"]["archived"])

    def test_inaccessible_ids_and_storage_failures_use_generic_errors(self):
        client = self.client_for("SuperAdmin")
        history_url = (
            f"/api/superadmin/messages/conversations/{CONVERSATION_ID}/messages"
        )
        self.store.failure = SuperAdminMessageNotFound()
        not_found = client.get(history_url)
        self.assertEqual(not_found.status_code, 404)
        self.assertEqual(
            not_found.get_json(),
            {"error": "This conversation is no longer available."},
        )

        self.store.failure = SuperAdminMessageUnavailable(
            "provider details must not escape"
        )
        unavailable = client.get("/api/superadmin/messages/recipients")
        self.assertEqual(unavailable.status_code, 503)
        self.assertNotIn("provider details", unavailable.get_data(as_text=True))
        self.assertIn("no-store", unavailable.headers["Cache-Control"])

        self.store.failure = SuperAdminMessageConflict("database detail")
        conflict = client.post(
            f"/api/superadmin/messages/conversations/{CONVERSATION_ID}/messages",
            data={
                "client_message_id": CLIENT_MESSAGE_ID,
                "type": "text",
                "body": "Hello.",
                "csrf_token": CSRF_TOKEN,
            },
        )
        self.assertEqual(conflict.status_code, 409)
        self.assertNotIn("database detail", conflict.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
