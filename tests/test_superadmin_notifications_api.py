import unittest
from unittest.mock import patch

from app import app
from core.auth import (
    CSRF_SESSION_KEY,
    AuthenticatedUser,
    AuthenticationResult,
    SessionTokens,
)


SUPERADMIN_ID = "a5000000-0000-4000-8000-000000000001"
ADMIN_ID = "a5000000-0000-4000-8000-000000000002"
NOTIFICATION_ID = "a5100000-0000-4000-8000-000000000001"
CSRF_TOKEN = "superadmin-notifications-test-csrf-token"
NOTIFICATIONS_PATH = "/api/superadmin/notifications"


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
                "a5200000-0000-4000-8000-000000000001",
            ),
        }

    def validate_session(self, access_token, refresh_token, user_id):
        user = next(user for user in self.users.values() if user.id == user_id)
        return AuthenticationResult(
            user,
            SessionTokens(access_token, refresh_token, None),
        )


class FakeSuperAdminNotificationsStore:
    def __init__(self):
        self.calls = []
        self.list_result = {
            "items": [{
                "id": NOTIFICATION_ID,
                "event_key": "settings_audit_retention_changed",
                "summary": "Audit-retention reduction to 180 days is scheduled.",
                "created_at": "2026-12-03T12:00:00+00:00",
                "effective_at": "2026-12-10T12:00:00+00:00",
                "read_at": None,
            }],
            "next_cursor": "v1.Y3Vyc29y",
            "unread_count": 1,
        }
        self.mark_result = {
            "id": NOTIFICATION_ID,
            "read_at": "2026-12-03T12:01:00+00:00",
        }
        self.list_error = None
        self.mark_error = None

    def list(self, actor_id, cursor):
        self.calls.append(("list", actor_id, cursor))
        if self.list_error is not None:
            raise self.list_error
        return self.list_result

    def mark_read(self, actor_id, notification_id):
        self.calls.append(("mark_read", actor_id, notification_id))
        if self.mark_error is not None:
            raise self.mark_error
        return self.mark_result


class SuperAdminNotificationsApiTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeIdentityProvider()
        self.store = FakeSuperAdminNotificationsStore()
        extensions = patch.dict(app.extensions, {
            "icare_auth_provider": self.provider,
            "icare_superadmin_notifications_store": self.store,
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
            state["access_token"] = "superadmin-notifications-test-access"
            state["refresh_token"] = "superadmin-notifications-test-refresh"
            state[CSRF_SESSION_KEY] = CSRF_TOKEN
        return client

    def test_anonymous_and_other_role_requests_are_denied_before_store_access(self):
        anonymous = app.test_client()
        admin = self.client_for("Admin")
        valid_patch = {
            "read": True,
        }

        responses = (
            anonymous.get(NOTIFICATIONS_PATH),
            admin.get(NOTIFICATIONS_PATH),
            anonymous.patch(
                f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}",
                json=valid_patch,
                headers={"X-CSRF-Token": CSRF_TOKEN},
            ),
            admin.patch(
                f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}",
                json=valid_patch,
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

    def test_list_returns_the_recipient_page_and_unread_count(self):
        response = self.client_for().get(NOTIFICATIONS_PATH)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"data": self.store.list_result},
        )
        self.assertEqual(
            self.store.calls,
            [("list", SUPERADMIN_ID, None)],
        )
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_list_forwards_one_opaque_cursor_from_the_query(self):
        response = self.client_for().get(
            f"{NOTIFICATIONS_PATH}?cursor=v1.Y3Vyc29y"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.store.calls,
            [("list", SUPERADMIN_ID, "v1.Y3Vyc29y")],
        )

    def test_list_rejects_unsupported_repeated_or_malformed_cursors(self):
        client = self.client_for()
        responses = (
            client.get(f"{NOTIFICATIONS_PATH}?limit=20"),
            client.get(f"{NOTIFICATIONS_PATH}?cursor=first&cursor=second"),
            client.get(f"{NOTIFICATIONS_PATH}?cursor=bad"),
        )

        self.assertTrue(all(response.status_code == 400 for response in responses))
        self.assertTrue(all(
            "no-store" in response.headers["Cache-Control"]
            for response in responses
        ))
        self.assertEqual(self.store.calls, [])

    def test_mark_read_uses_the_session_actor_and_returns_database_timestamp(self):
        response = self.client_for().patch(
            f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}",
            json={"read": True},
            headers={"X-CSRF-Token": CSRF_TOKEN},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"data": self.store.mark_result})
        self.assertEqual(
            self.store.calls,
            [("mark_read", SUPERADMIN_ID, NOTIFICATION_ID)],
        )
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_mark_read_rejects_anything_other_than_read_true(self):
        invalid_payloads = (
            {"read": False},
            {"read": 1},
            {"read": "true"},
            {"read": True, "profile_id": ADMIN_ID},
            {"read": True, "read_at": "2026-12-03T12:00:00Z"},
            {},
        )

        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client_for().patch(
                    f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}",
                    json=payload,
                    headers={"X-CSRF-Token": CSRF_TOKEN},
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.get_json(),
                    {"error": "The notification request is invalid."},
                )

        self.assertEqual(self.store.calls, [])

    def test_mark_read_requires_csrf_and_rejects_query_parameters(self):
        client = self.client_for()
        missing_csrf = client.patch(
            f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}",
            json={"read": True},
        )
        invalid_csrf = client.patch(
            f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}",
            json={"read": True},
            headers={"X-CSRF-Token": "incorrect"},
        )
        unsupported_query = client.patch(
            f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}?profile_id={ADMIN_ID}",
            json={"read": True},
            headers={"X-CSRF-Token": CSRF_TOKEN},
        )

        self.assertEqual(
            [
                missing_csrf.status_code,
                invalid_csrf.status_code,
                unsupported_query.status_code,
            ],
            [400, 400, 400],
        )
        self.assertEqual(self.store.calls, [])

    def test_mark_read_rejects_malformed_json_non_json_and_duplicate_fields(self):
        client = self.client_for()
        headers = {"X-CSRF-Token": CSRF_TOKEN}
        malformed = client.patch(
            f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}",
            data="{",
            content_type="application/json",
            headers=headers,
        )
        non_json = client.patch(
            f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}",
            data="read=true",
            content_type="application/x-www-form-urlencoded",
            headers=headers,
        )
        duplicate = client.patch(
            f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}",
            data='{"read":true,"read":false}',
            content_type="application/json",
            headers=headers,
        )

        self.assertEqual(
            [malformed.status_code, non_json.status_code, duplicate.status_code],
            [400, 400, 400],
        )
        self.assertEqual(self.store.calls, [])

    def test_invalid_notification_uuid_is_bad_request(self):
        response = self.client_for().patch(
            f"{NOTIFICATIONS_PATH}/not-a-uuid",
            json={"read": True},
            headers={"X-CSRF-Token": CSRF_TOKEN},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.store.calls, [])

    def test_unknown_and_other_recipient_ids_have_the_same_not_found_response(self):
        self.store.mark_result = None
        client = self.client_for()
        responses = (
            client.patch(
                f"{NOTIFICATIONS_PATH}/{NOTIFICATION_ID}",
                json={"read": True},
                headers={"X-CSRF-Token": CSRF_TOKEN},
            ),
            client.patch(
                f"{NOTIFICATIONS_PATH}/a5100000-0000-4000-8000-000000000099",
                json={"read": True},
                headers={"X-CSRF-Token": CSRF_TOKEN},
            ),
        )

        self.assertEqual(
            [response.status_code for response in responses],
            [404, 404],
        )
        self.assertEqual(
            [response.get_json() for response in responses],
            [
                {"error": "Notification not found."},
                {"error": "Notification not found."},
            ],
        )

    def test_storage_errors_are_generic_and_not_store_is_reported_unavailable(self):
        self.store.list_error = RuntimeError("private database detail")
        response = self.client_for().get(NOTIFICATIONS_PATH)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.get_json(),
            {"error": "Notifications are unavailable right now."},
        )
        self.assertNotIn("private database detail", response.get_data(as_text=True))
        self.assertIn("no-store", response.headers["Cache-Control"])

        app.extensions.pop("icare_superadmin_notifications_store", None)
        no_store_response = self.client_for().get(NOTIFICATIONS_PATH)
        self.assertEqual(no_store_response.status_code, 503)
        self.assertEqual(
            no_store_response.get_json(),
            {"error": "Notifications are unavailable right now."},
        )


if __name__ == "__main__":
    unittest.main()
