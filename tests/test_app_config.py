import tomllib
import unittest
from pathlib import Path

from core.app_config import AppConfigurationError, RuntimeSettings


def production_environment(**overrides):
    values = {
        "APP_ENV": "production",
        "FLASK_SECRET_KEY": "k" * 48,
        "SUPABASE_URL": "https://icare-example.supabase.co",
        "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test-public-key",
        "SUPABASE_SECRET_KEY": "sb_secret_server-only-test-key",
        "SUPABASE_AUTH_ADMIN_JWT": (
            "eyJhbGciOiJIUzI1NiJ9."
            "eyJyb2xlIjoic2VydmljZV9yb2xlIn0."
            "local-test-signature"
        ),
        "REDIS_URL": "rediss://:redis-test-password@cache.example.test:6379/0",
        "FLASK_TRUSTED_HOSTS": "icare.example.test",
    }
    values.update(overrides)
    return values


class RuntimeSettingsTests(unittest.TestCase):
    def test_missing_app_env_uses_development_system_default(self):
        settings = RuntimeSettings.from_environment({})

        self.assertEqual(settings.environment, "development")
        self.assertTrue(settings.environment_is_default)

    def test_explicit_app_env_is_not_marked_as_system_default(self):
        settings = RuntimeSettings.from_environment({"APP_ENV": "test"})

        self.assertEqual(settings.environment, "test")
        self.assertFalse(settings.environment_is_default)

    def test_empty_app_env_remains_invalid_instead_of_using_default(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment({"APP_ENV": ""})

    def test_production_requires_a_flask_secret(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                production_environment(FLASK_SECRET_KEY="")
            )

    def test_production_requires_supabase_configuration(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                production_environment(SUPABASE_SECRET_KEY="")
            )

    def test_supabase_configuration_requires_an_auth_admin_jwt(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                production_environment(SUPABASE_AUTH_ADMIN_JWT="")
            )

    def test_supabase_auth_admin_credential_must_be_a_jwt(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                production_environment(SUPABASE_AUTH_ADMIN_JWT="not-a-jwt")
            )

    def test_production_requires_redis_for_server_side_sessions(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(production_environment(REDIS_URL=""))

    def test_production_requires_tls_for_redis(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                production_environment(
                    REDIS_URL="redis://cache.example.test:6379/0"
                )
            )

    def test_production_requires_trusted_hosts(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                production_environment(FLASK_TRUSTED_HOSTS="")
            )

    def test_trusted_hosts_are_split_and_normalized(self):
        settings = RuntimeSettings.from_environment(
            production_environment(
                FLASK_TRUSTED_HOSTS="icare.example.test, .icare.example.test "
            )
        )

        self.assertEqual(
            settings.flask_config["TRUSTED_HOSTS"],
            ["icare.example.test", ".icare.example.test"],
        )

    def test_trusted_hosts_reject_url_syntax(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                production_environment(
                    FLASK_TRUSTED_HOSTS="https://icare.example.test"
                )
            )

    def test_supabase_credentials_must_be_configured_as_a_complete_set(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                {
                    "APP_ENV": "development",
                    "SUPABASE_URL": "http://127.0.0.1:54321",
                }
            )

    def test_legacy_supabase_keys_are_rejected(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                {
                    "APP_ENV": "development",
                    "SUPABASE_URL": "http://127.0.0.1:54321",
                    "SUPABASE_PUBLISHABLE_KEY": "legacy-anon-key",
                    "SUPABASE_SECRET_KEY": "legacy-service-role-key",
                }
            )

    def test_remote_supabase_urls_require_https(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                production_environment(
                    SUPABASE_URL="http://icare-example.supabase.co"
                )
            )

    def test_local_supabase_can_use_http(self):
        settings = RuntimeSettings.from_environment(
            {
                "APP_ENV": "development",
                "SUPABASE_URL": "http://127.0.0.1:54321",
                "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_local-test-key",
                "SUPABASE_SECRET_KEY": "sb_secret_local-test-key",
                "SUPABASE_AUTH_ADMIN_JWT": (
                    "eyJhbGciOiJIUzI1NiJ9."
                    "eyJyb2xlIjoic2VydmljZV9yb2xlIn0."
                    "local-test-signature"
                ),
            }
        )

        self.assertTrue(settings.supabase_configured)

    def test_local_redis_can_use_plain_http_transport(self):
        settings = RuntimeSettings.from_environment(
            {
                "APP_ENV": "development",
                "REDIS_URL": "redis://127.0.0.1:6379/0",
            }
        )

        self.assertEqual(settings.redis_url, "redis://127.0.0.1:6379/0")

    def test_example_placeholders_are_rejected(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                production_environment(
                    FLASK_SECRET_KEY="replace_with_a_real_random_secret"
                )
            )

    def test_production_disables_debug_and_uses_secure_cookie_defaults(self):
        settings = RuntimeSettings.from_environment(production_environment())

        self.assertFalse(settings.flask_config["DEBUG"])
        self.assertTrue(settings.flask_config["SESSION_COOKIE_SECURE"])
        self.assertTrue(settings.flask_config["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(settings.flask_config["SESSION_COOKIE_SAMESITE"], "Lax")

    def test_production_rejects_debug_mode(self):
        with self.assertRaises(AppConfigurationError):
            RuntimeSettings.from_environment(
                production_environment(FLASK_DEBUG="true")
            )

    def test_secret_key_is_not_part_of_flask_template_config_or_repr(self):
        settings = RuntimeSettings.from_environment(production_environment())

        self.assertNotIn("SUPABASE_SECRET_KEY", settings.flask_config)
        self.assertNotIn("SUPABASE_AUTH_ADMIN_JWT", settings.flask_config)
        self.assertNotIn("REDIS_URL", settings.flask_config)
        self.assertEqual(settings.flask_config["SECRET_KEY"], "k" * 48)
        self.assertEqual(
            settings.supabase_secret_key,
            "sb_secret_server-only-test-key",
        )
        self.assertNotIn("k" * 48, repr(settings))
        self.assertNotIn(
            "sb_secret_server-only-test-key",
            repr(settings),
        )
        self.assertNotIn(
            "local-service-role-test-signature",
            repr(settings),
        )
        self.assertNotIn("redis-test-password", repr(settings))

    def test_development_without_credentials_uses_ephemeral_secret_and_fails_closed(
        self,
    ):
        first = RuntimeSettings.from_environment({"APP_ENV": "development"})
        second = RuntimeSettings.from_environment({"APP_ENV": "development"})

        self.assertNotEqual(
            first.flask_config["SECRET_KEY"],
            second.flask_config["SECRET_KEY"],
        )
        self.assertFalse(first.supabase_configured)
        self.assertFalse(first.flask_config["DEBUG"])

    def test_local_supabase_signup_is_disabled(self):
        config_path = Path(__file__).parents[1] / "supabase" / "config.toml"
        config = tomllib.loads(config_path.read_text(encoding="utf-8"))

        self.assertFalse(config["auth"]["enable_signup"])

    def test_environment_example_lists_placeholders_not_credentials(self):
        example_path = Path(__file__).parents[1] / ".env.example"
        content = example_path.read_text(encoding="utf-8")

        for setting in (
            "FLASK_SECRET_KEY=",
            "SUPABASE_URL=",
            "SUPABASE_PUBLISHABLE_KEY=",
            "SUPABASE_SECRET_KEY=",
            "SUPABASE_AUTH_ADMIN_JWT=",
        ):
            self.assertIn(setting, content)
        entries = dict(
            line.split("=", 1)
            for line in content.splitlines()
            if "=" in line
        )
        for setting in (
            "FLASK_SECRET_KEY",
            "SUPABASE_PUBLISHABLE_KEY",
            "SUPABASE_SECRET_KEY",
            "SUPABASE_AUTH_ADMIN_JWT",
        ):
            self.assertIn("replace_with", entries[setting].lower())
        self.assertNotIn("SUPABASE_ANON_KEY=", content)
        self.assertNotIn("SUPABASE_SERVICE_ROLE_KEY=", content)


if __name__ == "__main__":
    unittest.main()
