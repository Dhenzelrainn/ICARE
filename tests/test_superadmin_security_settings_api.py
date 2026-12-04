import unittest
from unittest.mock import patch

from app import app
from core.login_attempts import LoginAttempts
from core.session_policy import SecurityPolicyCache
from roles.superadmin.settings.audit_retention import (
    SettingsAuditUnavailable,
)
from tests.test_settings_audit_api import (
    CSRF_TOKEN,
    MUTATION_ID,
    SUPERADMIN_ID,
    FakeIdentityProvider,
    SettingsAuditApiTests,
)


PATH = "/api/superadmin/settings/security"
POLICY = {
    "max_session_hours": 24,
    "idle_timeout_minutes": 30,
    "max_failed_attempts": 5,
    "lockout_minutes": 15,
    "revision": 0,
}


class FakeSecurityStore:
    def __init__(self):
        self.calls = []
        self.result = {**POLICY, "status": "ok", "changed": True, "event_id": None}
        self.error = None

    def get(self, actor_id):
        self.calls.append(("get", actor_id))
        if self.error:
            raise self.error
        return POLICY

    def apply(self, actor_id, values, **context):
        self.calls.append(("apply", actor_id, values, context))
        if self.error:
            raise self.error
        return self.result


class RecordingCache(SecurityPolicyCache):
    refreshed = 0

    def refresh(self):
        self.refreshed += 1


class SecuritySettingsApiTests(unittest.TestCase):
    client_for = SettingsAuditApiTests.client_for

    def setUp(self):
        self.provider = FakeIdentityProvider()
        self.store = FakeSecurityStore()
        self.cache = RecordingCache(None)
        for patcher in (
            patch.dict(app.extensions, {
                "icare_auth_provider": self.provider,
                "icare_security_policy_store": self.store,
                "icare_security_policy": self.cache,
                "icare_login_attempts": LoginAttempts(),
            }),
            patch.dict(app.config, {
                "AUTH_LOGIN_ENABLED": True,
                "APP_ENV": "development",
            }),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def form(self, **overrides):
        return {
            "max_session_hours": "12",
            "idle_timeout_minutes": "20",
            "max_failed_attempts": "4",
            "lockout_minutes": "10",
            "expected_revision": "0",
            "mutation_id": MUTATION_ID,
            "password": "correct-password",
            "csrf_token": CSRF_TOKEN,
            **overrides,
        }

    def test_read_returns_the_policy_without_caching(self):
        response = self.client_for().get(PATH)

        self.assertEqual(response.get_json(), {"data": POLICY})
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(self.store.calls, [("get", SUPERADMIN_ID)])

    def test_only_a_super_admin_reaches_the_store(self):
        with self.assertLogs("app", level="WARNING"):
            self.assertEqual(app.test_client().get(PATH).status_code, 401)
            self.assertEqual(self.client_for("Admin").get(PATH).status_code, 403)
            self.assertEqual(
                self.client_for("Admin").post(PATH, data=self.form()).status_code,
                403,
            )
        self.assertEqual(self.store.calls, [])

    def test_invalid_requests_never_reach_the_store(self):
        client = self.client_for()
        missing_csrf = self.form()
        del missing_csrf["csrf_token"]
        invalid = [
            missing_csrf,
            self.form(extra="1"),
            self.form(max_session_hours="5.5"),
            self.form(max_session_hours="true"),
            self.form(max_session_hours="0"),
            self.form(max_session_hours="25"),
            self.form(idle_timeout_minutes="4"),
            self.form(max_failed_attempts="11"),
            self.form(lockout_minutes="31"),
            self.form(mutation_id="nope"),
        ]
        with self.assertLogs("app", level="WARNING"):
            for data in invalid:
                with self.subTest(data=data):
                    self.assertEqual(
                        client.post(PATH, data=data).status_code, 400
                    )
        self.assertEqual(self.store.calls, [])

    def test_wrong_password_does_not_apply(self):
        with self.assertLogs("app", level="WARNING"):
            response = self.client_for().post(
                PATH, data=self.form(password="wrong")
            )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.store.calls, [])

    def test_success_applies_and_refreshes_the_cached_policy(self):
        response = self.client_for().post(PATH, data=self.form())

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["data"]["changed"])
        self.assertNotIn("status", response.get_json()["data"])
        _, actor, values, context = self.store.calls[0]
        self.assertEqual(actor, SUPERADMIN_ID)
        self.assertEqual(values, {
            "max_session_hours": 12,
            "idle_timeout_minutes": 20,
            "max_failed_attempts": 4,
            "lockout_minutes": 10,
        })
        self.assertEqual(context["expected_revision"], 0)
        self.assertEqual(len(context["request_digest"]), 64)
        self.assertEqual(self.cache.refreshed, 1)

    def test_conflict_and_unavailable_are_not_success(self):
        client = self.client_for()
        self.store.result = {"status": "conflict", "code": "stale_revision"}
        with self.assertLogs("app", level="WARNING"):
            self.assertEqual(
                client.post(PATH, data=self.form()).status_code, 409
            )
        self.store.error = SettingsAuditUnavailable("secret detail")
        with self.assertLogs("app", level="WARNING"):
            response = client.post(PATH, data=self.form())
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(), {"error": "Settings are unavailable right now."}
        )
        self.assertEqual(self.cache.refreshed, 0)


if __name__ == "__main__":
    unittest.main()
