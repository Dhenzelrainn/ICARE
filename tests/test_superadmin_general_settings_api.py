import unittest
from unittest.mock import patch

from app import app
from core.app_config import RuntimeSettings
from core.auth import (
    CSRF_SESSION_KEY,
    AuthenticatedUser,
    AuthenticationResult,
    SessionTokens,
)
from roles.superadmin.settings.general import _reliable_timezone_name


SUPERADMIN_ID = "a0000000-0000-4000-8000-000000000001"
ADMIN_ID = "a0000000-0000-4000-8000-000000000002"


class FakeIdentityProvider:
    def __init__(self):
        self.users = {
            "SuperAdmin": AuthenticatedUser(
                SUPERADMIN_ID, "superadmin.one", "SuperAdmin", None
            ),
            "Admin": AuthenticatedUser(
                ADMIN_ID, "admin.one", "Admin", "a1000000-0000-4000-8000-000000000001"
            ),
        }

    def validate_session(self, access_token, refresh_token, user_id):
        user = next(user for user in self.users.values() if user.id == user_id)
        return AuthenticationResult(
            user,
            SessionTokens(access_token, refresh_token, None),
        )


class SuperAdminGeneralSettingsApiTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeIdentityProvider()
        self.runtime_settings = RuntimeSettings.from_environment({})
        extensions = patch.dict(app.extensions, {
            "icare_auth_provider": self.provider,
            "icare_runtime_settings": self.runtime_settings,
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
            state["access_token"] = "general-settings-test-access"
            state["refresh_token"] = "general-settings-test-refresh"
            state[CSRF_SESSION_KEY] = "general-settings-test-csrf"
        return client

    def test_anonymous_and_non_superadmin_requests_are_denied_before_metadata_read(
        self,
    ):
        from roles.superadmin.settings.general import read_general_settings

        anonymous = app.test_client()
        admin = self.client_for("Admin")
        with patch(
            "roles.superadmin.settings.general.read_general_settings",
            wraps=read_general_settings,
        ) as metadata_reader:
            anonymous_response = anonymous.get(
                "/api/superadmin/settings/general"
            )
            admin_response = admin.get(
                "/api/superadmin/settings/general"
            )

        self.assertEqual(anonymous_response.status_code, 401)
        self.assertEqual(admin_response.status_code, 403)
        self.assertIn("no-store", anonymous_response.headers["Cache-Control"])
        self.assertIn("no-store", admin_response.headers["Cache-Control"])
        metadata_reader.assert_not_called()

    def test_metadata_response_contains_only_the_seven_approved_fields(self):
        with patch(
            "roles.superadmin.settings.general._system_timezone_name",
            return_value="Taipei Standard Time",
        ):
            response = self.client_for().get(
                "/api/superadmin/settings/general"
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        data = response.get_json()["data"]
        self.assertEqual(
            set(data),
            {
                "application_name",
                "application_version",
                "environment",
                "system_timezone",
                "language",
                "date_format",
                "time_format",
            },
        )
        self.assertEqual(
            data["application_name"],
            {"value": "iCare", "source": "product_identity"},
        )
        self.assertEqual(
            data["application_version"],
            {"value": None, "source": "not_configured"},
        )
        self.assertEqual(
            data["environment"],
            {"value": "development", "source": "system_default"},
        )
        self.assertEqual(
            data["system_timezone"],
            {"value": "Taipei Standard Time", "source": "system_default"},
        )
        self.assertEqual(
            data["language"],
            {
                "value": "en",
                "display_name": "English",
                "source": "document_default",
            },
        )
        self.assertEqual(
            data["date_format"],
            {"value": None, "source": "not_configured"},
        )
        self.assertEqual(
            data["time_format"],
            {"value": None, "source": "not_configured"},
        )

    def test_explicit_environment_is_labeled_as_runtime_configuration(self):
        settings = RuntimeSettings.from_environment({"APP_ENV": "test"})
        with patch.dict(app.extensions, {"icare_runtime_settings": settings}):
            response = self.client_for().get(
                "/api/superadmin/settings/general"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json()["data"]["environment"],
            {"value": "test", "source": "runtime_configuration"},
        )

    def test_unavailable_timezone_is_reported_as_not_configured(self):
        with patch(
            "roles.superadmin.settings.general._system_timezone_name",
            return_value=None,
        ):
            response = self.client_for().get(
                "/api/superadmin/settings/general"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json()["data"]["system_timezone"],
            {"value": None, "source": "not_configured"},
        )

    def test_unsupported_query_parameters_are_rejected_before_metadata_read(
        self,
    ):
        from roles.superadmin.settings.general import read_general_settings

        with patch(
            "roles.superadmin.settings.general.read_general_settings",
            wraps=read_general_settings,
        ) as metadata_reader:
            response = self.client_for().get(
                "/api/superadmin/settings/general?debug=1"
            )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.get_json(),
            {"error": "The request contains unsupported query parameters."},
        )
        self.assertIn("no-store", response.headers["Cache-Control"])
        metadata_reader.assert_not_called()

    def test_response_does_not_expose_runtime_secrets(self):
        settings = RuntimeSettings.from_environment({
            "APP_ENV": "development",
            "FLASK_SECRET_KEY": "s" * 48,
            "REDIS_URL": "redis://:runtime-secret@127.0.0.1:6379/0",
        })
        with patch.dict(app.extensions, {"icare_runtime_settings": settings}):
            with patch(
                "roles.superadmin.settings.general._system_timezone_name",
                return_value="UTC",
            ):
                response = self.client_for().get(
                    "/api/superadmin/settings/general"
                )

        body = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("runtime-secret", body)
        self.assertNotIn("s" * 48, body)
        self.assertNotIn("REDIS_URL", body)

    def test_timezone_names_are_returned_only_when_unambiguous(self):
        for name in (
            "America/Los_Angeles",
            "Taipei Standard Time",
            "UTC+08:00",
            "UTC",
        ):
            with self.subTest(name=name):
                self.assertEqual(_reliable_timezone_name(name), name)

        for name in ("PST", "CST", "UTC+99:99", "", None):
            with self.subTest(name=name):
                self.assertIsNone(_reliable_timezone_name(name))


if __name__ == "__main__":
    unittest.main()
