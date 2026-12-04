import unittest
from types import SimpleNamespace

from roles.superadmin.notifications import (
    NotificationStoreForbidden,
    NotificationStoreNotFound,
    NotificationStoreUnavailable,
    NotificationStoreValidationError,
    SuperAdminNotificationsStore,
)


ACTOR_ID = "a5000000-0000-4000-8000-000000000001"
NOTIFICATION_ID = "a5100000-0000-4000-8000-000000000001"
SETTINGS = SimpleNamespace()


class FakePostgrestError(Exception):
    def __init__(self, code):
        super().__init__("private database detail")
        self.code = code


class FakeRpc:
    def __init__(self, response, error=None):
        self.response = response
        self.error = error

    def execute(self):
        if self.error is not None:
            raise self.error
        return SimpleNamespace(data=self.response)


class FakeClient:
    def __init__(self, response, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def rpc(self, name, arguments):
        self.calls.append((name, arguments))
        return FakeRpc(self.response, self.error)


def valid_page():
    return {
        "items": [{
            "id": NOTIFICATION_ID,
            "event_key": "settings_audit_retention_changed",
            "summary": "Retention will change to 180 days.",
            "created_at": "2026-12-03T12:00:00+00:00",
            "effective_at": "2026-12-10T12:00:00+00:00",
            "read_at": None,
        }],
        "next_cursor": "v1.Y3Vyc29y",
        "unread_count": 1,
    }


class SuperAdminNotificationsStoreTests(unittest.TestCase):
    def make_store(self, response, error=None):
        client = FakeClient(response, error)
        store = SuperAdminNotificationsStore(
            SETTINGS,
            client_factory=lambda settings: client,
        )
        return store, client

    def test_list_calls_the_actor_bound_rpc_and_validates_its_page(self):
        page = valid_page()
        store, client = self.make_store(page)

        result = store.list(ACTOR_ID, "v1.Y3Vyc29y")

        self.assertEqual(result, page)
        self.assertEqual(
            client.calls,
            [(
                "list_superadmin_notifications",
                {
                    "p_actor_id": ACTOR_ID,
                    "p_cursor": "v1.Y3Vyc29y",
                },
            )],
        )

    def test_mark_read_calls_the_actor_bound_rpc_and_returns_only_approved_fields(self):
        response = {
            "id": NOTIFICATION_ID,
            "read_at": "2026-12-03T12:01:00+00:00",
        }
        store, client = self.make_store(response)

        result = store.mark_read(ACTOR_ID, NOTIFICATION_ID)

        self.assertEqual(result, response)
        self.assertEqual(
            client.calls,
            [(
                "mark_superadmin_notification_read",
                {
                    "p_actor_id": ACTOR_ID,
                    "p_notification_id": NOTIFICATION_ID,
                },
            )],
        )

    def test_invalid_actor_cursor_and_notification_id_never_call_rpc(self):
        store, client = self.make_store(valid_page())

        with self.assertRaises(NotificationStoreUnavailable):
            store.list("not-a-profile-id", None)
        with self.assertRaises(NotificationStoreValidationError):
            store.list(ACTOR_ID, "invalid")
        with self.assertRaises(NotificationStoreValidationError):
            store.mark_read(ACTOR_ID, "not-a-notification-id")

        self.assertEqual(client.calls, [])

    def test_malformed_page_payloads_fail_closed(self):
        oversized_page = valid_page()
        oversized_page["items"] = oversized_page["items"] * 21
        negative_count_page = valid_page()
        negative_count_page["unread_count"] = -1
        invalid_cursor_page = valid_page()
        invalid_cursor_page["next_cursor"] = "v2.Y3Vyc29y"
        invalid_pages = (
            None,
            [],
            {"items": [], "next_cursor": None, "unread_count": True},
            {"items": [{}], "next_cursor": None, "unread_count": 0},
            oversized_page,
            negative_count_page,
            invalid_cursor_page,
        )
        for page in invalid_pages:
            with self.subTest(page=page):
                store, _ = self.make_store(page)
                with self.assertRaises(NotificationStoreUnavailable):
                    store.list(ACTOR_ID, None)

        for change in (
            {"event_key": "account_lockouts"},
            {"created_at": "not-a-timestamp"},
            {"effective_at": "2026-12-10T12:00:00+08:00"},
            {"unexpected": "field"},
        ):
            with self.subTest(change=change):
                page = valid_page()
                page["items"][0].update(change)
                store, _ = self.make_store(page)
                with self.assertRaises(NotificationStoreUnavailable):
                    store.list(ACTOR_ID, None)

    def test_bad_mark_read_responses_fail_closed(self):
        for response in (
            None,
            {"id": NOTIFICATION_ID},
            {"id": "a5100000-0000-4000-8000-000000000099", "read_at": "2026-12-03T12:01:00Z"},
            {"id": NOTIFICATION_ID, "read_at": None},
            {"id": NOTIFICATION_ID, "read_at": "not-a-timestamp"},
        ):
            with self.subTest(response=response):
                store, _ = self.make_store(response)
                with self.assertRaises(NotificationStoreUnavailable):
                    store.mark_read(ACTOR_ID, NOTIFICATION_ID)

    def test_database_error_codes_keep_validation_not_found_and_access_distinct(self):
        store, _ = self.make_store(None, FakePostgrestError("42501"))
        with self.assertRaises(NotificationStoreForbidden):
            store.list(ACTOR_ID, None)

        store, _ = self.make_store(None, FakePostgrestError("22023"))
        with self.assertRaises(NotificationStoreValidationError):
            store.list(ACTOR_ID, None)

        store, _ = self.make_store(None, FakePostgrestError("P0002"))
        with self.assertRaises(NotificationStoreNotFound):
            store.mark_read(ACTOR_ID, NOTIFICATION_ID)

        store, _ = self.make_store(None, FakePostgrestError("55000"))
        with self.assertRaises(NotificationStoreUnavailable):
            store.list(ACTOR_ID, None)


if __name__ == "__main__":
    unittest.main()
