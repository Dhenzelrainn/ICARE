import unittest
from types import SimpleNamespace

from core.maintenance_mode import MaintenanceWindow, parse_instant
from roles.superadmin.settings.audit_retention import SettingsAuditStore
from roles.superadmin.settings.maintenance import MaintenanceStore
from roles.superadmin.settings.store import (
    SettingsStoreForbidden,
    SettingsStoreUnavailable,
    SettingsStoreValidationError,
)


ACTOR = "f0000000-0000-4000-8000-000000000001"
ROW = {
    "starts_at": "2026-12-10T12:00:00+00:00",
    "ends_at": "2026-12-10T14:00:00+00:00",
    "revision": 3,
}
EMPTY = {"starts_at": None, "ends_at": None, "revision": 0}


class Client:
    def __init__(self, data=None, error=None):
        self.data, self.error, self.calls = data, error, []

    def rpc(self, name, arguments):
        self.calls.append((name, arguments))
        return self

    def execute(self):
        if self.error:
            raise self.error
        return SimpleNamespace(data=self.data)


def store(client):
    return MaintenanceStore(None, client_factory=lambda settings: client)


class MaintenanceStoreTests(unittest.TestCase):
    def test_reads_the_window(self):
        self.assertEqual(
            store(Client(ROW)).read_for_enforcement(),
            MaintenanceWindow(
                parse_instant(ROW["starts_at"]), parse_instant(ROW["ends_at"])
            ),
        )
        self.assertEqual(
            store(Client(EMPTY)).read_for_enforcement(), MaintenanceWindow()
        )
        self.assertEqual(store(Client(ROW)).get(ACTOR), ROW)

    def test_apply_sends_only_the_approved_arguments(self):
        client = Client({**ROW, "status": "ok", "changed": True, "event_id": None})
        result = store(client).apply(
            ACTOR, "start_now", None, parse_instant(ROW["ends_at"]),
            expected_revision=2, mutation_id="m", request_digest="d",
        )

        self.assertTrue(result["changed"])
        self.assertEqual(client.calls, [("apply_maintenance_window", {
            "p_actor_id": ACTOR,
            "p_action": "start_now",
            "p_starts_at": None,
            "p_ends_at": ROW["ends_at"],
            "p_expected_revision": 2,
            "p_mutation_id": "m",
            "p_request_digest": "d",
        })])

    def test_a_conflict_passes_through(self):
        conflict = {"status": "conflict", "code": "window_active"}
        self.assertEqual(
            store(Client(conflict)).apply(
                ACTOR, "cancel", None, None,
                expected_revision=0, mutation_id="m", request_digest="d",
            ),
            conflict,
        )

    def test_failures_become_typed_errors_without_provider_detail(self):
        for code, expected in (
            ("42501", SettingsStoreForbidden),
            ("22023", SettingsStoreValidationError),
            ("XX000", SettingsStoreUnavailable),
        ):
            error = RuntimeError("secret sql detail")
            error.code = code
            with self.subTest(code=code):
                with self.assertRaises(expected) as raised:
                    store(Client(error=error)).get(ACTOR)
                self.assertNotIn("secret", str(raised.exception))

    def test_malformed_responses_are_unavailable(self):
        for data in (
            None,
            [],
            {},
            {**ROW, "revision": True},
            {**ROW, "ends_at": None},
            {**ROW, "ends_at": "soon"},
            {**ROW, "ends_at": ROW["starts_at"]},
        ):
            with self.subTest(data=data):
                with self.assertRaises(SettingsStoreUnavailable):
                    store(Client(data)).get(ACTOR)


class ActivityLogTests(unittest.TestCase):
    def test_maintenance_events_are_listed_and_labelled(self):
        row = {
            "id": ACTOR,
            "occurred_at": ROW["starts_at"],
            "actor_name": "superadmin.one",
            "actor_role": "SuperAdmin",
            "setting_key": "operations.maintenance_window",
            "after_value": {"starts_at": None, "ends_at": None},
        }
        listed = SettingsAuditStore(
            None, client_factory=lambda settings: Client([row])
        ).list_events_page(ACTOR, None, 10)
        details = SettingsAuditStore(
            None, client_factory=lambda settings: Client(dict(row))
        ).event_details(ACTOR, ACTOR)

        self.assertEqual(listed[0]["summary"], "Maintenance window updated.")
        self.assertEqual(details["setting_label"], "Maintenance mode")


if __name__ == "__main__":
    unittest.main()
