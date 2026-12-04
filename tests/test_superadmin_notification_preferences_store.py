import unittest
from types import SimpleNamespace

from roles.superadmin.settings.notifications import (
    NOTIFICATION_EVENT_KEY,
    NotificationPreferenceStoreForbidden,
    NotificationPreferenceStoreUnavailable,
    NotificationPreferenceStoreValidationError,
    SuperAdminNotificationPreferenceStore,
)


ACTOR_ID = "a3000000-0000-4000-8000-000000000001"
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


class SuperAdminNotificationPreferenceStoreTests(unittest.TestCase):
    def make_store(self, response, error=None):
        client = FakeClient(response, error)
        store = SuperAdminNotificationPreferenceStore(
            SETTINGS,
            client_factory=lambda settings: client,
        )
        return store, client

    def test_read_calls_only_the_registered_actor_bound_rpc(self):
        store, client = self.make_store({"enabled": True})

        result = store.get(ACTOR_ID)

        self.assertEqual(result, {"enabled": True})
        self.assertEqual(
            client.calls,
            [(
                "get_superadmin_notification_preference",
                {
                    "p_actor_id": ACTOR_ID,
                    "p_event_key": NOTIFICATION_EVENT_KEY,
                },
            )],
        )

    def test_update_calls_the_registered_rpc_and_returns_only_enabled(self):
        store, client = self.make_store({"enabled": False, "changed": True})

        result = store.set(ACTOR_ID, False)

        self.assertEqual(result, {"enabled": False})
        self.assertEqual(
            client.calls,
            [(
                "set_superadmin_notification_preference",
                {
                    "p_actor_id": ACTOR_ID,
                    "p_event_key": NOTIFICATION_EVENT_KEY,
                    "p_enabled": False,
                },
            )],
        )

    def test_invalid_actor_and_non_boolean_updates_are_rejected_before_rpc(self):
        store, client = self.make_store({"enabled": True})

        with self.assertRaises(NotificationPreferenceStoreUnavailable):
            store.get("not-a-profile-id")
        with self.assertRaises(NotificationPreferenceStoreValidationError):
            store.set(ACTOR_ID, 1)

        self.assertEqual(client.calls, [])

    def test_invalid_rpc_shapes_fail_closed(self):
        for response in (None, [], {}, {"enabled": 1}):
            with self.subTest(response=response):
                store, _ = self.make_store(response)
                with self.assertRaises(NotificationPreferenceStoreUnavailable):
                    store.get(ACTOR_ID)

        store, _ = self.make_store({"enabled": True})
        with self.assertRaises(NotificationPreferenceStoreUnavailable):
            store.set(ACTOR_ID, True)

        store, _ = self.make_store({"enabled": False, "changed": False})
        with self.assertRaises(NotificationPreferenceStoreUnavailable):
            store.set(ACTOR_ID, True)

    def test_database_authorization_and_validation_errors_are_mapped(self):
        store, _ = self.make_store(
            None,
            FakePostgrestError("42501"),
        )
        with self.assertRaises(NotificationPreferenceStoreForbidden):
            store.get(ACTOR_ID)

        store, _ = self.make_store(
            None,
            FakePostgrestError("22023"),
        )
        with self.assertRaises(NotificationPreferenceStoreValidationError):
            store.set(ACTOR_ID, False)

    def test_missing_preference_and_unknown_database_errors_are_unavailable(self):
        for code in ("55000", "XX000"):
            with self.subTest(code=code):
                store, _ = self.make_store(
                    None,
                    FakePostgrestError(code),
                )
                with self.assertRaises(NotificationPreferenceStoreUnavailable):
                    store.get(ACTOR_ID)


if __name__ == "__main__":
    unittest.main()
