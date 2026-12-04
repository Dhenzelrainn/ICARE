import unittest
from types import SimpleNamespace
from unittest.mock import patch

from roles.superadmin.settings.audit_retention import (
    SettingsAuditStore,
    SettingsAuditUnavailable,
)


class FakeRpc:
    def __init__(self, result, error=None):
        self.result = result
        self.error = error

    def execute(self):
        if self.error is not None:
            raise self.error
        return SimpleNamespace(data=self.result)


class FakeClient:
    def __init__(self, result, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def rpc(self, name, parameters):
        self.calls.append((name, parameters))
        return FakeRpc(self.result, self.error)


class SettingsAuditStoreTests(unittest.TestCase):
    def setUp(self):
        self.policy = {
            "active_days": 365,
            "pending_days": None,
            "pending_effective_at": None,
            "revision": 0,
        }
        self.client = FakeClient(self.policy)
        self.client_patch = patch(
            "roles.superadmin.settings.audit_retention._client",
            return_value=self.client,
        )
        self.client_patch.start()
        self.addCleanup(self.client_patch.stop)
        self.store = SettingsAuditStore(SimpleNamespace())

    def test_policy_read_uses_the_actor_scoped_rpc(self):
        policy = self.store.get_policy("f0000000-0000-4000-8000-000000000001")

        self.assertEqual(policy, self.policy)
        self.assertEqual(
            self.client.calls,
            [(
                "get_settings_audit_retention",
                {"p_actor_id": "f0000000-0000-4000-8000-000000000001"},
            )],
        )

    def test_preview_passes_only_server_actor_and_validated_days(self):
        self.store.preview(
            "f0000000-0000-4000-8000-000000000001",
            180,
        )

        self.assertEqual(
            self.client.calls[-1],
            (
                "preview_settings_audit_retention",
                {
                    "p_actor_id": "f0000000-0000-4000-8000-000000000001",
                    "p_retention_days": 180,
                },
            ),
        )

    def test_mutation_uses_the_atomic_policy_rpc(self):
        claims = {"revision": 2}
        self.client.result = {
            "status": "ok",
            "changed": True,
            "active_days": 365,
            "pending_days": 180,
            "pending_effective_at": "2026-12-08T12:00:00+00:00",
            "revision": 3,
            "event_id": "f3000000-0000-4000-8000-000000000001",
        }

        self.store.apply(
            "f0000000-0000-4000-8000-000000000001",
            retention_days=180,
            expected_revision=2,
            mutation_id="f1000000-0000-4000-8000-000000000001",
            request_digest="a" * 64,
            preview_claims=claims,
        )

        self.assertEqual(
            self.client.calls[-1],
            (
                "apply_settings_audit_retention",
                {
                    "p_actor_id": "f0000000-0000-4000-8000-000000000001",
                    "p_retention_days": 180,
                    "p_expected_revision": 2,
                    "p_mutation_id": "f1000000-0000-4000-8000-000000000001",
                    "p_request_digest": "a" * 64,
                    "p_preview_claims": claims,
                },
            ),
        )

    def test_storage_errors_are_replaced_with_a_generic_unavailable_error(self):
        self.client.error = RuntimeError("sensitive provider details")

        with self.assertRaises(SettingsAuditUnavailable) as raised:
            self.store.get_policy("f0000000-0000-4000-8000-000000000001")

        self.assertNotIn("sensitive provider details", str(raised.exception))

    def test_activity_list_maps_only_registered_summary_fields(self):
        self.client.result = [{
            "id": "f3000000-0000-4000-8000-000000000001",
            "occurred_at": "2026-12-01T12:00:00+00:00",
            "actor_name": "superadmin.one",
            "actor_role": "SuperAdmin",
            "setting_key": "settings_audit.retention_days",
            "after_value": {
                "active_days": 365,
                "pending_days": 180,
                "pending_effective_at": "2026-12-08T12:00:00+00:00",
            },
        }]

        events = self.store.list_events_page(
            "f0000000-0000-4000-8000-000000000001",
            {
                "occurred_at": "2026-12-01T12:30:00+00:00",
                "source": "session",
                "id": "f4000000-0000-4000-8000-000000000001",
            },
            26,
        )

        self.assertEqual(events[0]["source"], "settings")
        self.assertEqual(events[0]["kind"], "settings.changed")
        self.assertEqual(events[0]["summary"], (
            "Audit event retention will change to 180 days."
        ))
        self.assertFalse(events[0]["can_revoke"])
        self.assertNotIn("after_value", events[0])
        self.assertEqual(self.client.calls[-1][1]["p_limit"], 26)
        self.assertEqual(
            self.client.calls[-1][1]["p_cursor_source"],
            "session",
        )

    def test_security_policy_events_have_their_own_summary_and_label(self):
        values = {
            "max_session_hours": 12,
            "idle_timeout_minutes": 20,
            "max_failed_attempts": 4,
            "lockout_minutes": 10,
        }
        self.client.result = [{
            "id": "f3000000-0000-4000-8000-000000000001",
            "occurred_at": "2026-12-04T12:00:00+00:00",
            "actor_name": "superadmin.one",
            "actor_role": "SuperAdmin",
            "setting_key": "security.session_policy",
            "after_value": values,
        }]
        events = self.store.list_events_page(
            "f0000000-0000-4000-8000-000000000001", None, 26
        )
        self.assertEqual(events[0]["summary"], "Security policy updated.")

        self.client.result = {
            "id": "f3000000-0000-4000-8000-000000000001",
            "setting_key": "security.session_policy",
            "after_value": values,
        }
        details = self.store.event_details(
            "f0000000-0000-4000-8000-000000000001",
            "f3000000-0000-4000-8000-000000000001",
        )
        self.assertEqual(details["setting_label"], "Session and sign-in policy")

    def test_settings_event_details_are_source_specific(self):
        self.client.result = {
            "id": "f3000000-0000-4000-8000-000000000001",
            "source": "settings",
            "before_value": {"active_days": 365},
            "after_value": {"active_days": 400},
        }

        details = self.store.event_details(
            "f0000000-0000-4000-8000-000000000001",
            "f3000000-0000-4000-8000-000000000001",
        )

        self.assertEqual(details["source"], "settings")
        self.assertEqual(details["setting_label"], "Audit event retention")
        self.assertNotIn("ip_address", details)


if __name__ == "__main__":
    unittest.main()
