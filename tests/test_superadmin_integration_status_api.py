import threading
import unittest
from unittest.mock import MagicMock, patch

from app import app
from core.app_config import RuntimeSettings
from core.auth import CSRF_SESSION_KEY, AuthenticationUnavailable
from roles.superadmin.settings import integrations
from tests.test_superadmin_general_settings_api import FakeIdentityProvider


PATH = "/api/superadmin/settings/integrations"
UNCONFIGURED = RuntimeSettings.from_environment({})
CONFIGURED = RuntimeSettings.from_environment({
    "APP_ENV": "test",
    "SUPABASE_URL": "http://127.0.0.1:54421",
    "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_integration_test",
    "SUPABASE_SECRET_KEY": "sb_secret_integration_test",
    "SUPABASE_AUTH_ADMIN_JWT": "eyJa.b.c",
    "REDIS_URL": "redis://:runtime-secret@127.0.0.1:6379/0",
})


class IntegrationStatusApiTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeIdentityProvider()
        for patcher in (
            patch.dict(app.extensions, {
                "icare_auth_provider": self.provider,
                "icare_runtime_settings": CONFIGURED,
            }),
            patch.dict(app.config, {
                "AUTH_LOGIN_ENABLED": True,
                "APP_ENV": "development",
            }),
            patch.dict(integrations._inflight, clear=True),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.supabase = self.patch_probe("_probe_supabase")
        self.redis = self.patch_probe("_probe_redis")

    def patch_probe(self, name):
        patcher = patch.object(integrations, name, return_value=True)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def client_for(self, role="SuperAdmin"):
        client = app.test_client()
        identity = self.provider.users[role]
        with client.session_transaction() as state:
            state["_user_id"] = identity.id
            state["access_token"] = "integration-test-access"
            state["refresh_token"] = "integration-test-refresh"
            state[CSRF_SESSION_KEY] = "integration-test-csrf"
        return client

    def statuses(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        return {
            name: row["status"]
            for name, row in response.get_json()["data"].items()
        }

    def assert_not_probed(self):
        self.supabase.assert_not_called()
        self.redis.assert_not_called()

    def test_denied_requests_never_probe(self):
        anonymous = app.test_client().get(PATH)
        admin = self.client_for("Admin").get(PATH)

        self.assertEqual(anonymous.status_code, 401)
        self.assertEqual(admin.status_code, 403)
        for response in (anonymous, admin):
            self.assertIn("no-store", response.headers["Cache-Control"])
        self.assert_not_probed()

    def test_teacher_and_student_are_denied_without_probing(self):
        for role in ("Teacher", "Student"):
            with self.subTest(role=role):
                admin = self.provider.users["Admin"]
                self.provider.users[role] = type(admin)(
                    admin.id, "role.one", role, admin.daycare_id
                )
                self.provider.users.pop("Admin")
                response = self.client_for(role).get(PATH)
                self.provider.users["Admin"] = admin
                self.provider.users.pop(role)

                self.assertEqual(response.status_code, 403)
        self.assert_not_probed()

    def test_session_check_failure_returns_no_status_data(self):
        client = self.client_for()
        with patch.object(
            self.provider,
            "validate_session",
            side_effect=AuthenticationUnavailable(),
        ):
            response = client.get(PATH)

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("healthy", response.get_data(as_text=True))
        self.assert_not_probed()

    def test_query_parameters_are_rejected_before_probing(self):
        response = self.client_for().get(PATH + "?url=http://example.test")

        self.assertEqual(response.status_code, 400)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assert_not_probed()

    def test_healthy_response_has_exactly_two_status_rows(self):
        response = self.client_for().get(PATH)

        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(response.get_json(), {"data": {
            "supabase": {"status": "healthy"},
            "redis": {"status": "healthy"},
        }})

    def test_missing_configuration_skips_probes(self):
        with patch.dict(app.extensions, {"icare_runtime_settings": UNCONFIGURED}):
            statuses = self.statuses(self.client_for().get(PATH))

        self.assertEqual(
            statuses,
            {"supabase": "not_configured", "redis": "not_configured"},
        )
        self.assert_not_probed()

    def test_failure_is_independent_and_leaks_nothing(self):
        self.redis.side_effect = OSError("runtime-secret at 127.0.0.1:6379")
        with self.assertLogs(app.logger, "WARNING") as logs:
            response = self.client_for().get(PATH)

        self.assertEqual(
            self.statuses(response),
            {"supabase": "healthy", "redis": "unavailable"},
        )
        for text in (response.get_data(as_text=True), "\n".join(logs.output)):
            self.assertNotIn("runtime-secret", text)
            self.assertNotIn("127.0.0.1", text)
        self.redis.assert_called_once()

    def test_unhealthy_answer_is_unavailable(self):
        self.supabase.return_value = False

        statuses = self.statuses(self.client_for().get(PATH))

        self.assertEqual(statuses["supabase"], "unavailable")

    def test_stalled_probe_misses_deadline_and_is_not_resubmitted(self):
        release = threading.Event()
        self.addCleanup(release.set)
        self.redis.side_effect = lambda settings: release.wait(5)
        client = self.client_for()

        with patch.object(integrations, "PROBE_DEADLINE_SECONDS", 0.05):
            first = self.statuses(client.get(PATH))
            second = self.statuses(client.get(PATH))

        expected = {"supabase": "healthy", "redis": "unavailable"}
        self.assertEqual(first, expected)
        self.assertEqual(second, expected)
        self.assertEqual(self.redis.call_count, 1)
        self.assertEqual(self.supabase.call_count, 2)


class IntegrationProbeTests(unittest.TestCase):
    def test_supabase_probe_requires_the_auth_health_answer(self):
        for status, body, expected in (
            (200, {"name": "GoTrue"}, True),
            (200, {"name": "something-else"}, False),
            (503, {"name": "GoTrue"}, False),
        ):
            with self.subTest(status=status, body=body):
                response = MagicMock(status_code=status)
                response.json.return_value = body
                with patch.object(
                    integrations.httpx, "get", return_value=response
                ) as get:
                    self.assertIs(
                        integrations._probe_supabase(CONFIGURED), expected
                    )
                get.assert_called_once_with(
                    "http://127.0.0.1:54421/auth/v1/health",
                    timeout=2,
                    follow_redirects=False,
                )

    def test_redis_probe_pings_once_with_bounds_and_closes(self):
        client = MagicMock()
        client.ping.return_value = True
        with patch.object(
            integrations.redis, "from_url", return_value=client
        ) as from_url:
            self.assertIs(integrations._probe_redis(CONFIGURED), True)

        options = from_url.call_args.kwargs
        self.assertEqual(options["socket_connect_timeout"], 2)
        self.assertEqual(options["socket_timeout"], 2)
        self.assertEqual(options["retry"].get_retries(), 0)
        client.ping.assert_called_once_with()
        client.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
