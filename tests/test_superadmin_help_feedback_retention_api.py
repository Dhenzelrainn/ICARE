import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from app import app
from core.auth import CSRF_SESSION_KEY
from core.login_attempts import LoginAttempts
from core.session_policy import SecurityPolicyCache
from roles.superadmin.settings.help_feedback_retention import (
    HELP_FEEDBACK_RETENTION_PATH as PATH,
    HelpFeedbackRetentionStore,
)
from roles.superadmin.settings.store import (
    SettingsStoreForbidden,
    SettingsStoreUnavailable,
)
from tests.test_superadmin_general_settings_api import (
    SUPERADMIN_ID,
    FakeIdentityProvider,
)


CSRF = "retention-test-csrf"
POLICY = {
    "active_days": 180,
    "pending_days": None,
    "pending_effective_at": None,
    "revision": 0,
}


class Provider(FakeIdentityProvider):
    def authenticate_credentials(self, username, password):
        from core.auth import AuthenticationRejected

        if password != "right":
            raise AuthenticationRejected()
        return self.validate_session("a", "r", SUPERADMIN_ID)

    def sign_out_local(self, access_token, refresh_token):
        pass


class FakeStore:
    def __init__(self):
        self.applied = []
        self.previewed = []
        self.result = {**POLICY, "status": "ok", "changed": True}

    def get(self, actor_id):
        return dict(POLICY)

    def preview(self, actor_id, days):
        self.previewed.append(days)
        return {
            "actor_id": actor_id,
            "dataset": "help_feedback",
            "current_days": 180,
            "requested_days": days,
            "revision": 0,
            "effective_at": "2026-12-11T00:00:00+00:00",
            "previewed_at": "2026-12-04T00:00:00+00:00",
            "affected_count": 2,
            "affected_digest": "f" * 64,
        }

    def apply(self, actor_id, days, **context):
        self.applied.append((actor_id, days, context))
        return self.result


class HelpFeedbackRetentionApiTests(unittest.TestCase):
    def setUp(self):
        self.provider = Provider()
        self.store = FakeStore()
        for patcher in (
            patch.dict(app.extensions, {
                "icare_auth_provider": self.provider,
                "icare_help_feedback_retention_store": self.store,
                "icare_login_attempts": LoginAttempts(None),
                "icare_security_policy": SecurityPolicyCache(None),
            }),
            patch.dict(app.config, {
                "AUTH_LOGIN_ENABLED": True,
                "APP_ENV": "development",
            }),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def client_for(self, role="SuperAdmin"):
        client = app.test_client()
        identity = self.provider.users[role]
        with client.session_transaction() as state:
            state["_user_id"] = identity.id
            state["access_token"] = "retention-access"
            state["refresh_token"] = "retention-refresh"
            state[CSRF_SESSION_KEY] = CSRF
        return client

    def preview(self, client, days=90, csrf=CSRF):
        return client.post(PATH + "/preview", data={
            "retention_days": str(days), "csrf_token": csrf,
        })

    def confirm(self, client, receipt, **changes):
        return client.post(PATH, data={
            "retention_days": "90",
            "expected_revision": "0",
            "mutation_id": str(uuid4()),
            "preview_receipt": receipt,
            "password": "right",
            "csrf_token": CSRF,
            **changes,
        })

    def test_only_a_super_admin_reaches_the_store(self):
        anonymous = app.test_client()
        admin = self.client_for("Admin")

        self.assertEqual(anonymous.get(PATH).status_code, 401)
        self.assertEqual(admin.get(PATH).status_code, 403)
        self.assertEqual(self.preview(admin).status_code, 403)
        self.assertEqual(self.confirm(admin, "x").status_code, 403)
        self.assertEqual(self.store.previewed, [])
        self.assertEqual(self.store.applied, [])

    def test_read_returns_the_policy_uncached(self):
        response = self.client_for().get(PATH)

        self.assertEqual(response.get_json(), {"data": POLICY})
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_preview_needs_csrf_and_an_approved_whole_number(self):
        client = self.client_for()

        self.assertEqual(self.preview(client, csrf="wrong").status_code, 400)
        for days in (89, 366, "90.5", ""):
            with self.subTest(days=days):
                self.assertEqual(self.preview(client, days).status_code, 400)
        self.assertEqual(self.store.previewed, [])

    def test_preview_then_confirm_applies_the_previewed_claims(self):
        client = self.client_for()
        data = self.preview(client).get_json()["data"]

        self.assertEqual(data["affected_count"], 2)
        self.assertNotIn("affected_digest", data)

        response = self.confirm(client, data["preview_receipt"])

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"]["changed"], True)
        actor_id, days, context = self.store.applied[0]
        self.assertEqual((actor_id, days), (SUPERADMIN_ID, 90))
        self.assertEqual(context["preview_claims"]["affected_digest"], "f" * 64)
        self.assertEqual(len(context["request_digest"]), 64)

    def test_wrong_password_or_mismatched_preview_changes_nothing(self):
        client = self.client_for()
        receipt = self.preview(client).get_json()["data"]["preview_receipt"]

        self.assertEqual(
            self.confirm(client, receipt, password="wrong").status_code, 403
        )
        for changes in (
            {"retention_days": "120"},
            {"expected_revision": "1"},
            {"preview_receipt": receipt + "x"},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(
                    self.confirm(client, receipt, **changes).status_code, 409
                )
        self.assertEqual(self.store.applied, [])

    def test_a_stale_database_result_is_a_conflict(self):
        client = self.client_for()
        receipt = self.preview(client).get_json()["data"]["preview_receipt"]
        self.store.result = {"status": "conflict", "code": "stale_preview"}

        self.assertEqual(self.confirm(client, receipt).status_code, 409)


class HelpFeedbackRetentionStoreTests(unittest.TestCase):
    def store_returning(self, data=None, error=None):
        def execute():
            if error:
                raise error
            return SimpleNamespace(data=data)

        client = SimpleNamespace(
            rpc=lambda name, arguments: SimpleNamespace(execute=execute)
        )
        return HelpFeedbackRetentionStore(None, lambda _settings: client)

    def test_invalid_or_forbidden_storage_results_are_replaced(self):
        with self.assertRaises(SettingsStoreUnavailable):
            self.store_returning({**POLICY, "pending_days": 90}).get(SUPERADMIN_ID)
        denied = RuntimeError("private detail")
        denied.code = "42501"
        with self.assertRaises(SettingsStoreForbidden):
            self.store_returning(error=denied).get(SUPERADMIN_ID)


if __name__ == "__main__":
    unittest.main()
