import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from uuid import uuid4

from app import app
from core.login_attempts import LOCKED_MESSAGE, LoginAttempts
from core.session_policy import SecurityPolicyCache
from core.auth import (
    CSRF_SESSION_KEY,
    AuthenticationRejected,
    AuthenticatedUser,
    AuthenticationResult,
    SessionTokens,
)


SUPERADMIN_ID = "f0000000-0000-4000-8000-000000000001"
ADMIN_ID = "f0000000-0000-4000-8000-000000000002"
CSRF_TOKEN = "settings-audit-test-csrf-token"
MUTATION_ID = "f1000000-0000-4000-8000-000000000001"


class FakeIdentityProvider:
    def __init__(self):
        self.users = {
            "SuperAdmin": AuthenticatedUser(
                SUPERADMIN_ID, "superadmin.one", "SuperAdmin", None
            ),
            "Admin": AuthenticatedUser(
                ADMIN_ID, "admin.one", "Admin", "f2000000-0000-4000-8000-000000000001"
            ),
        }
        self.reauthenticated_user = None
        self.authentication_error = None
        self.sign_out_error = None
        self.calls = []
        self.events = []

    def validate_session(self, access_token, refresh_token, user_id):
        user = next(user for user in self.users.values() if user.id == user_id)
        return AuthenticationResult(
            user,
            SessionTokens(access_token, refresh_token, None),
        )

    def authenticate_credentials(self, username, password):
        self.events.append("reauthenticate")
        self.calls.append(("authenticate", username, password))
        if self.authentication_error:
            raise self.authentication_error
        if password != "correct-password":
            raise AuthenticationRejected()
        user = self.reauthenticated_user or self.users["SuperAdmin"]
        return AuthenticationResult(
            user,
            SessionTokens("temporary-access", "temporary-refresh", None),
        )

    def sign_out_local(self, access_token, refresh_token):
        self.events.append("sign_out")
        self.calls.append(("sign_out_local", access_token, refresh_token))
        if self.sign_out_error:
            raise self.sign_out_error


class FakeSettingsAuditStore:
    def __init__(self, provider):
        now = datetime.now(timezone.utc)
        self.policy = {
            "active_days": 365,
            "pending_days": None,
            "pending_effective_at": None,
            "revision": 0,
        }
        self.preview_claims = {
            "actor_id": SUPERADMIN_ID,
            "current_days": 365,
            "requested_days": 180,
            "baseline_days": 365,
            "affected_count": 2,
            "held_count": 1,
            "affected_digest": "a" * 64,
            "held_digest": "b" * 64,
            "effective_at": (now + timedelta(days=7)).isoformat(),
            "cutoff_at": (now - timedelta(days=173)).isoformat(),
            "revision": 0,
            "previewed_at": now.isoformat(),
        }
        self.apply_result = {
            "status": "ok",
            "changed": True,
            "active_days": 365,
            "pending_days": 180,
            "pending_effective_at": self.preview_claims["effective_at"],
            "revision": 1,
            "event_id": str(uuid4()),
        }
        self.calls = []
        self.events = provider.events
        self.apply_error = None

    def get_policy(self, actor_id):
        self.calls.append(("get_policy", actor_id))
        return self.policy

    def preview(self, actor_id, retention_days):
        self.calls.append(("preview", actor_id, retention_days))
        return {**self.preview_claims, "requested_days": retention_days}

    def apply(self, actor_id, **kwargs):
        self.events.append("apply")
        self.calls.append(("apply", actor_id, kwargs))
        if self.apply_error is not None:
            raise self.apply_error
        return self.apply_result


class SettingsAuditApiTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeIdentityProvider()
        self.store = FakeSettingsAuditStore(self.provider)
        attempts = patch.dict(app.extensions, {
            "icare_login_attempts": LoginAttempts(),
            "icare_security_policy": SecurityPolicyCache(None),
        })
        attempts.start()
        self.addCleanup(attempts.stop)
        extensions = patch.dict(app.extensions, {
            "icare_auth_provider": self.provider,
            "icare_settings_audit_store": self.store,
        })
        config = patch.dict(app.config, {
            "AUTH_LOGIN_ENABLED": True,
            "APP_ENV": "development",
        })
        extensions.start()
        config.start()
        self.addCleanup(extensions.stop)
        self.addCleanup(config.stop)

    def client_for(self, role="SuperAdmin"):
        client = app.test_client()
        identity = self.provider.users[role]
        with client.session_transaction() as state:
            state["_user_id"] = identity.id
            state["access_token"] = "existing-access"
            state["refresh_token"] = "existing-refresh"
            state[CSRF_SESSION_KEY] = CSRF_TOKEN
        return client

    def test_anonymous_and_non_superadmin_requests_are_denied_before_store_access(self):
        anonymous = app.test_client()
        admin = self.client_for("Admin")

        with self.assertLogs("app", level="WARNING") as logs:
            self.assertEqual(
                anonymous.get(
                    "/api/superadmin/settings/audit-retention"
                ).status_code,
                401,
            )
            self.assertEqual(
                admin.get(
                    "/api/superadmin/settings/audit-retention"
                ).status_code,
                403,
            )

        self.assertEqual(self.store.calls, [])
        self.assertEqual(len(logs.output), 2)
        self.assertTrue(all("code=unauthorized" in line for line in logs.output))

    def test_policy_read_uses_authenticated_actor_and_no_store(self):
        response = self.client_for().get(
            "/api/superadmin/settings/audit-retention"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"]["active_days"], 365)
        self.assertEqual(
            self.store.calls,
            [("get_policy", SUPERADMIN_ID)],
        )
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_invalid_csrf_and_fractional_days_do_not_access_store(self):
        client = self.client_for()

        with self.assertLogs("app", level="WARNING") as logs:
            invalid_csrf = client.post(
                "/api/superadmin/settings/audit-retention/preview",
                data={"retention_days": "180"},
            )
            fractional = client.post(
                "/api/superadmin/settings/audit-retention/preview",
                data={
                    "retention_days": "180.5",
                    "csrf_token": CSRF_TOKEN,
                },
            )

        self.assertEqual(invalid_csrf.status_code, 400)
        self.assertEqual(fractional.status_code, 400)
        self.assertEqual(self.store.calls, [])
        self.assertIn("code=csrf_invalid", logs.output[0])
        self.assertIn("code=invalid_input", logs.output[1])

    def test_preview_returns_opaque_receipt_without_event_set_digests(self):
        response = self.client_for().post(
            "/api/superadmin/settings/audit-retention/preview",
            data={
                "retention_days": "180",
                "csrf_token": CSRF_TOKEN,
            },
        )

        body = response.get_json()["data"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["affected_count"], 2)
        self.assertEqual(body["held_count"], 1)
        self.assertNotIn("affected_digest", body)
        self.assertNotIn("held_digest", body)
        self.assertTrue(body["preview_receipt"])
        self.assertEqual(
            self.store.calls,
            [("preview", SUPERADMIN_ID, 180)],
        )

    def test_confirmation_reauthenticates_and_signs_out_before_mutation(self):
        client = self.client_for()
        preview = client.post(
            "/api/superadmin/settings/audit-retention/preview",
            data={
                "retention_days": "180",
                "csrf_token": CSRF_TOKEN,
            },
        ).get_json()["data"]
        mutation_id = str(uuid4())

        response = client.post(
            "/api/superadmin/settings/audit-retention",
            data={
                "retention_days": "180",
                "password": "correct-password",
                "expected_revision": "0",
                "mutation_id": mutation_id,
                "preview_receipt": preview["preview_receipt"],
                "csrf_token": CSRF_TOKEN,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.provider.events[-3:], [
            "reauthenticate",
            "sign_out",
            "apply",
        ])
        self.assertEqual(
            self.provider.calls[-1],
            ("sign_out_local", "temporary-access", "temporary-refresh"),
        )
        self.assertEqual(
            self.store.calls[-1][2]["preview_claims"]["actor_id"],
            SUPERADMIN_ID,
        )
        self.assertNotIn("password", response.get_json()["data"])
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_unknown_mutation_outcome_is_returned_as_unavailable_not_success(self):
        client = self.client_for()
        self.store.apply_error = RuntimeError(
            "database commit outcome and credential details"
        )

        with self.assertLogs("app", level="WARNING") as logs:
            response = client.post(
                "/api/superadmin/settings/audit-retention",
                data={
                    "retention_days": "400",
                    "password": "correct-password",
                    "expected_revision": "0",
                    "mutation_id": str(uuid4()),
                    "csrf_token": CSRF_TOKEN,
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Settings are unavailable right now."},
        )
        self.assertEqual(self.provider.events[-3:], [
            "reauthenticate",
            "sign_out",
            "apply",
        ])
        self.assertEqual(self.store.calls[-1][0], "apply")
        self.assertIn("code=storage_failed", logs.output[0])
        self.assertNotIn(
            "database commit outcome and credential details",
            logs.output[0],
        )

    def test_failed_password_confirmation_does_not_mutate(self):
        client = self.client_for()
        self.provider.authentication_error = AuthenticationRejected()

        with self.assertLogs("app", level="WARNING") as logs:
            response = client.post(
                "/api/superadmin/settings/audit-retention",
                data={
                    "retention_days": "400",
                    "password": "wrong-password",
                    "expected_revision": "0",
                    "mutation_id": MUTATION_ID,
                    "csrf_token": CSRF_TOKEN,
                },
            )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.store.calls, [])
        self.assertIn("code=reauthentication_failed", logs.output[0])

    def test_wrong_confirmation_passwords_lock_and_stop_the_provider(self):
        client = self.client_for()
        data = {
            "retention_days": "400",
            "password": "wrong-password",
            "expected_revision": "0",
            "mutation_id": MUTATION_ID,
            "csrf_token": CSRF_TOKEN,
        }

        statuses = [
            client.post(
                "/api/superadmin/settings/audit-retention", data=data
            ).status_code
            for _ in range(5)
        ]
        calls = len(self.provider.calls)
        locked = client.post(
            "/api/superadmin/settings/audit-retention",
            data={**data, "password": "correct-password"},
        )

        self.assertEqual(statuses, [403, 403, 403, 403, 429])
        self.assertEqual(locked.status_code, 429)
        self.assertEqual(locked.get_json(), {"error": LOCKED_MESSAGE})
        self.assertEqual(len(self.provider.calls), calls)
        self.assertEqual(self.store.calls, [])

    def test_temporary_session_signout_failure_prevents_mutation(self):
        client = self.client_for()
        self.provider.sign_out_error = RuntimeError("provider secret detail")

        with self.assertLogs("app", level="WARNING") as logs:
            response = client.post(
                "/api/superadmin/settings/audit-retention",
                data={
                    "retention_days": "400",
                    "password": "correct-password",
                    "expected_revision": "0",
                    "mutation_id": MUTATION_ID,
                    "csrf_token": CSRF_TOKEN,
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.store.calls, [])
        self.assertIn("code=reauth_session_signout_failed", logs.output[0])
        self.assertNotIn("provider secret detail", logs.output[0])

    def test_mismatched_reauthenticated_actor_is_signed_out_and_rejected(self):
        client = self.client_for()
        self.provider.reauthenticated_user = AuthenticatedUser(
            ADMIN_ID,
            "admin.one",
            "Admin",
            "f2000000-0000-4000-8000-000000000001",
        )

        with self.assertLogs("app", level="WARNING") as logs:
            response = client.post(
                "/api/superadmin/settings/audit-retention",
                data={
                    "retention_days": "400",
                    "password": "correct-password",
                    "expected_revision": "0",
                    "mutation_id": MUTATION_ID,
                    "csrf_token": CSRF_TOKEN,
                },
            )

        self.assertEqual(response.status_code, 403)
        self.assertIn("sign_out_local", [call[0] for call in self.provider.calls])
        self.assertEqual(self.store.calls, [])
        self.assertIn("code=reauthenticated_actor_mismatch", logs.output[0])

    def test_tampered_preview_receipt_is_rejected_before_reauthentication(self):
        client = self.client_for()

        with self.assertLogs("app", level="WARNING"):
            response = client.post(
                "/api/superadmin/settings/audit-retention",
                data={
                    "retention_days": "180",
                    "password": "correct-password",
                    "expected_revision": "0",
                    "mutation_id": MUTATION_ID,
                    "preview_receipt": "not-a-signed-receipt",
                    "csrf_token": CSRF_TOKEN,
                },
            )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.provider.calls, [])
        self.assertEqual(self.store.calls, [])

    def test_boolean_values_are_not_accepted_by_the_integer_parser(self):
        from roles.superadmin.settings.audit_retention import (
            SettingsAuditValidationError,
            _parse_retention_days,
        )

        with self.assertRaises(SettingsAuditValidationError):
            _parse_retention_days(True)


if __name__ == "__main__":
    unittest.main()
