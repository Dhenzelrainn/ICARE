import unittest
from unittest.mock import patch

from app import app
from core.auth import (
    CSRF_SESSION_KEY,
    AuthenticatedUser,
    AuthenticationResult,
    SessionTokens,
)


SUPERADMIN_ID = "a3000000-0000-4000-8000-000000000001"
ADMIN_ID = "a3000000-0000-4000-8000-000000000002"
CSRF_TOKEN = "settings-notifications-test-csrf-token"
EVENT_KEY = "settings_audit_retention_changed"
PREFERENCE_PATH = "/api/superadmin/settings/notifications"


class FakeIdentityProvider:
    def __init__(self):
        self.users = {
            "SuperAdmin": AuthenticatedUser(
                SUPERADMIN_ID, "superadmin.one", "SuperAdmin", None
            ),
            "Admin": AuthenticatedUser(
                ADMIN_ID,
                "admin.one",
                "Admin",
                "a4000000-0000-4000-8000-000000000001",
            ),
        }

    def validate_session(self, access_token, refresh_token, user_id):
        user = next(user for user in self.users.values() if user.id == user_id)
        return AuthenticationResult(
            user,
            SessionTokens(access_token, refresh_token, None),
        )


class FakeNotificationPreferenceStore:
    def __init__(self):
        self.calls = []
        self.get_result = {"enabled": True}
        self.set_result = {"enabled": False}
        self.error = None

    def get(self, actor_id):
        self.calls.append(("get", actor_id, EVENT_KEY))
        if self.error is not None:
            raise self.error
        return self.get_result

    def set(self, actor_id, enabled):
        self.calls.append(("set", actor_id, EVENT_KEY, enabled))
        if self.error is not None:
            raise self.error
        return self.set_result


class SuperAdminSettingsNotificationsApiTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeIdentityProvider()
        self.store = FakeNotificationPreferenceStore()
        extensions = patch.dict(app.extensions, {
            "icare_auth_provider": self.provider,
            "icare_superadmin_notification_preference_store": self.store,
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
            state["access_token"] = "notifications-settings-test-access"
            state["refresh_token"] = "notifications-settings-test-refresh"
            state[CSRF_SESSION_KEY] = CSRF_TOKEN
        return client

    def test_anonymous_and_other_role_requests_are_denied_before_store_access(self):
        anonymous = app.test_client()
        admin = self.client_for("Admin")
        request_body = {
            "event_key": EVENT_KEY,
            "enabled": False,
        }

        responses = (
            anonymous.get(PREFERENCE_PATH),
            admin.get(PREFERENCE_PATH),
            anonymous.patch(
                PREFERENCE_PATH,
                json=request_body,
                headers={"X-CSRF-Token": CSRF_TOKEN},
            ),
            admin.patch(
                PREFERENCE_PATH,
                json=request_body,
                headers={"X-CSRF-Token": CSRF_TOKEN},
            ),
        )

        self.assertEqual(
            [response.status_code for response in responses],
            [401, 403, 401, 403],
        )
        self.assertTrue(all(
            "no-store" in response.headers["Cache-Control"]
            for response in responses
        ))
        self.assertEqual(self.store.calls, [])

    def test_read_returns_only_the_registered_preference_for_the_session_actor(self):
        response = self.client_for().get(PREFERENCE_PATH)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"data": {EVENT_KEY: {"enabled": True}}},
        )
        self.assertEqual(
            self.store.calls,
            [("get", SUPERADMIN_ID, EVENT_KEY)],
        )
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_unsupported_read_query_is_rejected_before_store_access(self):
        response = self.client_for().get(f"{PREFERENCE_PATH}?event_key=other")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json(),
            {"error": "The request contains unsupported fields."},
        )
        self.assertEqual(self.store.calls, [])
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_patch_uses_the_csrf_header_and_session_actor(self):
        self.store.set_result = {"enabled": False}
        response = self.client_for().patch(
            PREFERENCE_PATH,
            json={"event_key": EVENT_KEY, "enabled": False},
            headers={"X-CSRF-Token": CSRF_TOKEN},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"data": {EVENT_KEY: {"enabled": False}}},
        )
        self.assertEqual(
            self.store.calls,
            [("set", SUPERADMIN_ID, EVENT_KEY, False)],
        )
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_patch_rejects_unregistered_or_extra_fields_and_non_boolean_values(self):
        invalid_payloads = (
            {"event_key": "account_lockouts", "enabled": True},
            {"event_key": EVENT_KEY, "enabled": 1},
            {"event_key": EVENT_KEY, "enabled": "false"},
            {"event_key": EVENT_KEY, "enabled": True, "profile_id": ADMIN_ID},
            {"event_key": EVENT_KEY, "enabled": True, "csrf_token": CSRF_TOKEN},
            {"event_key": EVENT_KEY},
        )

        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client_for().patch(
                    PREFERENCE_PATH,
                    json=payload,
                    headers={"X-CSRF-Token": CSRF_TOKEN},
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.get_json(),
                    {"error": "The preference request is invalid."},
                )

        self.assertEqual(self.store.calls, [])

    def test_patch_rejects_missing_or_invalid_csrf_before_store_access(self):
        client = self.client_for()
        payload = {"event_key": EVENT_KEY, "enabled": False}

        missing = client.patch(PREFERENCE_PATH, json=payload)
        invalid = client.patch(
            PREFERENCE_PATH,
            json=payload,
            headers={"X-CSRF-Token": "incorrect"},
        )

        self.assertEqual(missing.status_code, 400)
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(self.store.calls, [])
        self.assertTrue(all(
            response.get_json()
            == {"error": "Invalid or missing CSRF token."}
            for response in (missing, invalid)
        ))

    def test_patch_rejects_malformed_json_non_json_and_duplicate_fields(self):
        client = self.client_for()
        headers = {"X-CSRF-Token": CSRF_TOKEN}
        malformed = client.patch(
            PREFERENCE_PATH,
            data="{",
            content_type="application/json",
            headers=headers,
        )
        non_json = client.patch(
            PREFERENCE_PATH,
            data="event_key=settings_audit_retention_changed",
            content_type="application/x-www-form-urlencoded",
            headers=headers,
        )
        duplicate = client.patch(
            PREFERENCE_PATH,
            data=(
                '{"event_key":"settings_audit_retention_changed",'
                '"enabled":true,"enabled":false}'
            ),
            content_type="application/json",
            headers=headers,
        )

        self.assertEqual(
            [malformed.status_code, non_json.status_code, duplicate.status_code],
            [400, 400, 400],
        )
        self.assertEqual(self.store.calls, [])

    def test_patch_rejects_query_parameters_before_store_access(self):
        response = self.client_for().patch(
            f"{PREFERENCE_PATH}?profile_id={ADMIN_ID}",
            json={"event_key": EVENT_KEY, "enabled": False},
            headers={"X-CSRF-Token": CSRF_TOKEN},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.store.calls, [])

    def test_missing_preference_is_reported_as_generic_unavailable(self):
        self.store.error = RuntimeError("profile preference missing")
        response = self.client_for().get(PREFERENCE_PATH)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Notification settings are unavailable right now."},
        )
        self.assertNotIn(
            "profile preference missing",
            response.get_data(as_text=True),
        )
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_unconfigured_store_returns_generic_unavailable(self):
        app.extensions.pop(
            "icare_superadmin_notification_preference_store",
            None,
        )
        response = self.client_for().get(PREFERENCE_PATH)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Notification settings are unavailable right now."},
        )
        self.assertIn("no-store", response.headers["Cache-Control"])


if __name__ == "__main__":
    unittest.main()
