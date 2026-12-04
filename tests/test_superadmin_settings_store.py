import unittest
from types import SimpleNamespace

from roles.superadmin.settings.audit_retention import (
    AUDIT_RETENTION_SETTING,
)
from roles.superadmin.settings.store import (
    SettingRegistrationError,
    SettingsStore,
    SettingsStoreForbidden,
    SettingsStoreUnavailable,
    SettingsStoreValidationError,
)


SUPERADMIN_ID = "f0000000-0000-4000-8000-000000000001"
SETTING_KEY = "settings_audit.retention_days"


class FakeRpc:
    def __init__(self, database, name, arguments):
        self.database = database
        self.name = name
        self.arguments = arguments

    def execute(self):
        self.database.calls.append((self.name, self.arguments))
        if self.database.error is not None:
            raise self.database.error
        if self.name == "get_settings_audit_retention":
            if self.database.read_response is not None:
                return SimpleNamespace(data=self.database.read_response)
            return SimpleNamespace(data=dict(self.database.policy))
        if self.name == "preview_settings_audit_retention":
            return SimpleNamespace(data={"requested_days": self.arguments["p_retention_days"]})
        if self.name == "apply_settings_audit_retention":
            return SimpleNamespace(data=self.database.apply_response)
        return SimpleNamespace(data=self.database.unexpected_response)


class FakeDatabase:
    def __init__(self):
        self.policy = {
            "active_days": 365,
            "pending_days": None,
            "pending_effective_at": None,
            "revision": 0,
        }
        self.calls = []
        self.error = None
        self.read_response = None
        self.apply_response = {
            "status": "ok",
            "changed": True,
            "active_days": 400,
            "pending_days": None,
            "pending_effective_at": None,
            "revision": 1,
            "event_id": "f3000000-0000-4000-8000-000000000001",
        }
        self.unexpected_response = {}

    def client(self, _settings):
        return SimpleNamespace(rpc=self.rpc)

    def rpc(self, name, arguments):
        return FakeRpc(self, name, arguments)


class SettingsStoreTests(unittest.TestCase):
    def setUp(self):
        self.database = FakeDatabase()
        self.store = SettingsStore(
            SimpleNamespace(),
            (AUDIT_RETENTION_SETTING,),
            client_factory=self.database.client,
        )

    def test_store_instances_read_the_same_backing_database_state(self):
        self.assertEqual(
            self.store.get(SETTING_KEY, SUPERADMIN_ID),
            self.database.policy,
        )

        self.database.policy["active_days"] = 400
        another_store = SettingsStore(
            SimpleNamespace(),
            (AUDIT_RETENTION_SETTING,),
            client_factory=self.database.client,
        )

        self.assertEqual(
            another_store.get(SETTING_KEY, SUPERADMIN_ID)["active_days"],
            400,
        )
        self.assertEqual(
            [call[0] for call in self.database.calls],
            ["get_settings_audit_retention"] * 2,
        )

    def test_unregistered_key_is_rejected_before_any_database_call(self):
        with self.assertRaises(SettingsStoreValidationError):
            self.store.get("security.session_timeout", SUPERADMIN_ID)

        self.assertEqual(self.database.calls, [])

    def test_registered_validator_rejects_malformed_or_out_of_range_values(self):
        for value in (True, 180.5, "365", 179, 1096):
            with self.subTest(value=value):
                with self.assertRaises(SettingsStoreValidationError):
                    self.store.preview(SETTING_KEY, SUPERADMIN_ID, value)

        self.assertEqual(self.database.calls, [])

    def test_preview_uses_only_the_registered_rpc_and_normalized_actor(self):
        preview = self.store.preview(SETTING_KEY, SUPERADMIN_ID.upper(), 180)

        self.assertEqual(preview, {"requested_days": 180})
        self.assertEqual(
            self.database.calls,
            [(
                "preview_settings_audit_retention",
                {
                    "p_actor_id": SUPERADMIN_ID,
                    "p_retention_days": 180,
                },
            )],
        )

    def test_apply_requires_exact_feature_owned_context_and_uses_atomic_rpc(self):
        context = {
            "expected_revision": 0,
            "mutation_id": "f1000000-0000-4000-8000-000000000001",
            "request_digest": "a" * 64,
            "preview_claims": None,
        }

        result = self.store.apply(
            SETTING_KEY,
            SUPERADMIN_ID,
            400,
            context=context,
        )

        self.assertEqual(result, self.database.apply_response)
        self.assertEqual(
            self.database.calls,
            [(
                "apply_settings_audit_retention",
                {
                    "p_actor_id": SUPERADMIN_ID,
                    "p_retention_days": 400,
                    "p_expected_revision": 0,
                    "p_mutation_id": context["mutation_id"],
                    "p_request_digest": context["request_digest"],
                    "p_preview_claims": None,
                },
            )],
        )

        for invalid_context in (
            {**context, "unsupported": "value"},
            {key: value for key, value in context.items() if key != "mutation_id"},
        ):
            with self.subTest(context=invalid_context):
                with self.assertRaises(SettingsStoreValidationError):
                    self.store.apply(
                        SETTING_KEY,
                        SUPERADMIN_ID,
                        400,
                        context=invalid_context,
                    )

        self.assertEqual(len(self.database.calls), 1)

    def test_database_failure_during_mutation_is_unavailable_not_success(self):
        self.database.error = RuntimeError("provider token and SQL detail")

        with self.assertRaises(SettingsStoreUnavailable) as raised:
            self.store.apply(
                SETTING_KEY,
                SUPERADMIN_ID,
                400,
                context={
                    "expected_revision": 0,
                    "mutation_id": "f1000000-0000-4000-8000-000000000001",
                    "request_digest": "a" * 64,
                    "preview_claims": None,
                },
            )

        self.assertNotIn("provider token", str(raised.exception))
        self.assertEqual(
            self.database.calls[0][0],
            "apply_settings_audit_retention",
        )

    def test_database_authorization_errors_are_not_reported_as_storage_success(self):
        self.database.error = RuntimeError("permission denied")
        self.database.error.code = "42501"

        with self.assertRaises(SettingsStoreForbidden):
            self.store.get(SETTING_KEY, SUPERADMIN_ID)

    def test_invalid_database_response_is_unavailable(self):
        self.database.read_response = ["not", "an", "object"]

        with self.assertRaises(SettingsStoreUnavailable):
            self.store.get("settings_audit.retention_days", SUPERADMIN_ID)

    def test_malformed_persisted_setting_is_unavailable(self):
        invalid_policies = (
            {
                "active_days": 179,
                "pending_days": None,
                "pending_effective_at": None,
                "revision": 0,
            },
            {
                "active_days": 365,
                "pending_days": 180,
                "pending_effective_at": "2026-12-02T12:00:00",
                "revision": 1,
            },
        )

        for policy in invalid_policies:
            with self.subTest(policy=policy):
                self.database.read_response = policy
                with self.assertRaises(SettingsStoreUnavailable):
                    self.store.get(SETTING_KEY, SUPERADMIN_ID)

    def test_unrecognized_mutation_response_is_unavailable(self):
        self.database.apply_response = {"status": "maybe", "changed": True}

        with self.assertRaises(SettingsStoreUnavailable):
            self.store.apply(
                SETTING_KEY,
                SUPERADMIN_ID,
                400,
                context={
                    "expected_revision": 0,
                    "mutation_id": "f1000000-0000-4000-8000-000000000001",
                    "request_digest": "a" * 64,
                    "preview_claims": None,
                },
            )

    def test_incomplete_success_response_is_not_reported_as_a_committed_change(self):
        self.database.apply_response = {"status": "ok", "changed": True}

        with self.assertRaises(SettingsStoreUnavailable):
            self.store.apply(
                SETTING_KEY,
                SUPERADMIN_ID,
                400,
                context={
                    "expected_revision": 0,
                    "mutation_id": "f1000000-0000-4000-8000-000000000001",
                    "request_digest": "a" * 64,
                    "preview_claims": None,
                },
            )

    def test_duplicate_setting_registrations_are_rejected(self):
        with self.assertRaises(SettingRegistrationError):
            SettingsStore(
                SimpleNamespace(),
                (AUDIT_RETENTION_SETTING, AUDIT_RETENTION_SETTING),
                client_factory=self.database.client,
            )


if __name__ == "__main__":
    unittest.main()
