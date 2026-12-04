import unittest
from pathlib import Path
from types import SimpleNamespace

from core.app_config import RuntimeSettings
from core.auth import (
    AuthenticationExpired,
    AuthenticationRejected,
    AuthenticationUnavailable,
    SupabaseAuthProvider,
)


USER_ID = "0c98f2b6-aef3-43a2-a3ca-bb7b6ae82c13"
DAYCARE_ID = "d4e4eb50-314f-45fc-a23c-c6b1b1a2bf0a"
ACCESS_TOKEN = "old-access-token"
REFRESH_TOKEN = "old-refresh-token"
NEW_ACCESS_TOKEN = "new-access-token"
NEW_REFRESH_TOKEN = "new-refresh-token"
SECRET_KEY = "sb_secret_server-only-test-key"
PUBLISHABLE_KEY = "sb_publishable_test-public-key"
AUTH_ADMIN_JWT = (
    "eyJhbGciOiJIUzI1NiJ9."
    "eyJyb2xlIjoic2VydmljZV9yb2xlIn0."
    "local-test-signature"
)
LIVE_VERIFICATION_SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "tests"
    / "verify_auth_login.py"
)
ROLE_MATRIX_VERIFICATION_SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "tests"
    / "verify_role_read_matrix.py"
)


class FakeQuery:
    def __init__(self, client):
        self.client = client
        self.columns = None
        self.filters = {}
        self.row_limit = None

    def select(self, columns):
        self.columns = columns
        self.client.select_calls.append(columns)
        return self

    def eq(self, column, value):
        self.filters[column] = value
        return self

    def limit(self, count):
        self.row_limit = count
        return self

    def maybe_single(self):
        self.client.maybe_single_calls += 1
        return self

    def execute(self):
        if "username" in self.filters:
            rows = (
                [{"id": USER_ID}]
                if self.filters["username"] == self.client.username
                else []
            )
            return SimpleNamespace(data=rows[: self.row_limit])

        if self.columns == "id":
            return SimpleNamespace(data=[])

        if self.filters.get("id") != USER_ID:
            return SimpleNamespace(data=None)
        return SimpleNamespace(data=self.client.profile)


class FakePostgrest:
    def __init__(self):
        self.access_tokens = []

    def auth(self, access_token):
        self.access_tokens.append(access_token)


class FakeAdmin:
    def __init__(self, auth_user):
        self.auth_user = auth_user
        self.user_ids = []

    def get_user_by_id(self, user_id):
        self.user_ids.append(user_id)
        return SimpleNamespace(user=self.auth_user)


class FakeAuth:
    def __init__(self, auth_user, session, session_error=None):
        self.auth_user = auth_user
        self.session = session
        self.session_error = session_error
        self.sign_in_calls = []
        self.set_session_calls = []
        self.sign_out_calls = []
        self.sign_out_error = None
        self.admin = FakeAdmin(auth_user)

    def sign_in_with_password(self, credentials):
        self.sign_in_calls.append(credentials)
        if credentials["email"].endswith("@example.invalid"):
            from supabase_auth.errors import AuthApiError

            raise AuthApiError("Invalid login credentials", 400, None)
        return SimpleNamespace(session=self.session, user=self.auth_user)

    def set_session(self, access_token, refresh_token):
        self.set_session_calls.append((access_token, refresh_token))
        if self.session_error:
            raise self.session_error
        return SimpleNamespace(session=self.session, user=self.auth_user)

    def sign_out(self, options=None):
        self.sign_out_calls.append(options)
        if self.sign_out_error:
            raise self.sign_out_error


class FakeSupabaseClient:
    def __init__(
        self,
        api_key,
        profile,
        auth_user,
        auth_session,
        username,
        auth_session_error=None,
    ):
        self.api_key = api_key
        self.profile = profile
        self.auth_user = auth_user
        self.username = username
        self.select_calls = []
        self.maybe_single_calls = 0
        self.postgrest = FakePostgrest()
        self.auth = FakeAuth(auth_user, auth_session, auth_session_error)

    def table(self, table_name):
        if table_name != "profiles":
            raise AssertionError("Unexpected table")
        return FakeQuery(self)


class FakeClientFactory:
    def __init__(self, profile=None, username="teacher.one"):
        self.profile = profile or {
            "id": USER_ID,
            "username": username,
            "role": "Teacher",
            "status": "active",
            "daycare_id": DAYCARE_ID,
        }
        self.username = username
        self.auth_user = SimpleNamespace(id=USER_ID, email="teacher@example.test")
        self.auth_session = SimpleNamespace(
            access_token=ACCESS_TOKEN,
            refresh_token=REFRESH_TOKEN,
            expires_at=4_102_444_800,
            expires_in=3600,
        )
        self.auth_session_error = None
        self.sign_out_error = None
        self.clients = []
        self.calls = []

    def __call__(self, url, api_key, *, options):
        self.calls.append((url, api_key, options))
        client = FakeSupabaseClient(
            api_key,
            self.profile,
            self.auth_user,
            self.auth_session,
            self.username,
            self.auth_session_error,
        )
        client.auth.sign_out_error = self.sign_out_error
        self.clients.append(client)
        return client


def runtime_settings():
    return RuntimeSettings.from_environment(
        {
            "APP_ENV": "test",
            "SUPABASE_URL": "http://127.0.0.1:54321",
            "SUPABASE_PUBLISHABLE_KEY": PUBLISHABLE_KEY,
            "SUPABASE_SECRET_KEY": SECRET_KEY,
            "SUPABASE_AUTH_ADMIN_JWT": AUTH_ADMIN_JWT,
        }
    )


class SupabaseAuthProviderTests(unittest.TestCase):
    def test_username_maps_to_auth_email_then_profile_is_read_with_user_token(self):
        client_factory = FakeClientFactory()
        provider = SupabaseAuthProvider(runtime_settings(), client_factory)

        result = provider.authenticate_credentials(
            "teacher.one",
            "correct-password",
        )

        self.assertEqual(result.user.id, USER_ID)
        self.assertEqual(result.user.username, "teacher.one")
        self.assertEqual(result.user.role, "Teacher")
        self.assertEqual(result.user.daycare_id, DAYCARE_ID)
        self.assertEqual(
            [api_key for _, api_key, _ in client_factory.calls],
            [SECRET_KEY, PUBLISHABLE_KEY],
        )
        self.assertEqual(
            client_factory.calls[0][2].headers["Authorization"],
            f"Bearer {AUTH_ADMIN_JWT}",
        )
        self.assertNotIn(
            "Authorization",
            client_factory.calls[1][2].headers,
        )
        self.assertEqual(client_factory.clients[0].select_calls, ["id"])
        self.assertEqual(
            client_factory.clients[0].auth.admin.user_ids,
            [USER_ID],
        )
        self.assertEqual(
            client_factory.clients[1].auth.sign_in_calls,
            [
                {
                    "email": "teacher@example.test",
                    "password": "correct-password",
                }
            ],
        )
        self.assertEqual(
            client_factory.clients[1].postgrest.access_tokens,
            [ACCESS_TOKEN],
        )

    def test_unknown_username_returns_generic_rejection_after_auth_attempt(self):
        client_factory = FakeClientFactory(username="someone.else")
        provider = SupabaseAuthProvider(runtime_settings(), client_factory)

        with self.assertRaises(AuthenticationRejected):
            provider.authenticate_credentials(
                "unknown.user",
                "wrong-password",
            )

        self.assertEqual(
            [api_key for _, api_key, _ in client_factory.calls],
            [SECRET_KEY, PUBLISHABLE_KEY],
        )
        self.assertTrue(
            client_factory.clients[1].auth.sign_in_calls[0]["email"].endswith(
                "@example.invalid"
            )
        )

    def test_inactive_profile_is_rejected_and_local_auth_session_is_revoked(self):
        client_factory = FakeClientFactory()
        client_factory.profile["status"] = "inactive"
        provider = SupabaseAuthProvider(runtime_settings(), client_factory)

        with self.assertRaises(AuthenticationRejected):
            provider.authenticate_credentials(
                "teacher.one",
                "correct-password",
            )

        self.assertEqual(
            client_factory.clients[1].auth.sign_out_calls,
            [{"scope": "local"}],
        )

    def test_missing_profile_is_rejected_and_local_auth_session_is_revoked(self):
        client_factory = FakeClientFactory()
        client_factory.profile = None
        provider = SupabaseAuthProvider(runtime_settings(), client_factory)

        with self.assertRaises(AuthenticationRejected):
            provider.authenticate_credentials(
                "teacher.one",
                "correct-password",
            )

        self.assertEqual(
            client_factory.clients[1].auth.sign_out_calls,
            [{"scope": "local"}],
        )

    def test_session_validation_refreshes_tokens_and_reloads_profile(self):
        client_factory = FakeClientFactory()
        client_factory.auth_session = SimpleNamespace(
            access_token=NEW_ACCESS_TOKEN,
            refresh_token=NEW_REFRESH_TOKEN,
            expires_at=4_102_444_800,
            expires_in=3600,
        )
        provider = SupabaseAuthProvider(runtime_settings(), client_factory)

        result = provider.validate_session(
            ACCESS_TOKEN,
            REFRESH_TOKEN,
            USER_ID,
        )

        self.assertEqual(result.tokens.access_token, NEW_ACCESS_TOKEN)
        self.assertEqual(result.tokens.refresh_token, NEW_REFRESH_TOKEN)
        self.assertEqual(result.user.daycare_id, DAYCARE_ID)
        client = client_factory.clients[0]
        self.assertEqual(
            client.auth.set_session_calls,
            [(ACCESS_TOKEN, REFRESH_TOKEN)],
        )
        self.assertEqual(
            client.postgrest.access_tokens,
            [NEW_ACCESS_TOKEN],
        )

    def test_explicit_session_expiry_is_distinguished_from_other_auth_errors(self):
        from supabase_auth.errors import AuthApiError

        for code, expected_error in (
            ("session_expired", AuthenticationExpired),
            ("bad_jwt", AuthenticationRejected),
        ):
            with self.subTest(code=code):
                client_factory = FakeClientFactory()
                client_factory.auth_session_error = AuthApiError(
                    "Session validation failed",
                    401,
                    code,
                )
                provider = SupabaseAuthProvider(runtime_settings(), client_factory)

                with self.assertRaises(expected_error) as raised:
                    provider.validate_session(
                        ACCESS_TOKEN,
                        REFRESH_TOKEN,
                        USER_ID,
                    )
                self.assertIs(type(raised.exception), expected_error)

    def test_only_rejected_credentials_count_as_rejection(self):
        from supabase_auth.errors import AuthApiError

        for error, expected in (
            (AuthApiError("bad", 400, None), AuthenticationRejected),
            (AuthApiError("slow down", 429, None), AuthenticationUnavailable),
            (AuthApiError("broken", 500, None), AuthenticationUnavailable),
            (ConnectionError("offline"), AuthenticationUnavailable),
        ):
            with self.subTest(error=error):
                client_factory = FakeClientFactory()

                def factory(url, api_key, *, options):
                    client = client_factory(url, api_key, options=options)

                    def sign_in(credentials, error=error):
                        raise error

                    client.auth.sign_in_with_password = sign_in
                    return client

                provider = SupabaseAuthProvider(runtime_settings(), factory)
                with self.assertRaises(expected):
                    provider.authenticate_credentials("teacher.one", "pw")

    def test_a_rejected_server_key_never_counts_as_a_wrong_password(self):
        from supabase_auth.errors import AuthApiError

        for status in (401, 403):
            for broken in ("sign_in", "lookup"):
                with self.subTest(status=status, broken=broken):
                    client_factory = FakeClientFactory()
                    error = AuthApiError("bad key", status, None)

                    def factory(url, api_key, *, options):
                        client = client_factory(url, api_key, options=options)

                        def fail(*args, error=error):
                            raise error

                        if broken == "sign_in":
                            client.auth.sign_in_with_password = fail
                        else:
                            client.auth.admin.get_user_by_id = fail
                        return client

                    provider = SupabaseAuthProvider(runtime_settings(), factory)
                    with self.assertRaises(AuthenticationUnavailable):
                        provider.authenticate_credentials("teacher.one", "pw")

    def test_failed_identity_lookup_is_unavailable(self):
        def factory(url, api_key, *, options):
            raise ConnectionError("offline")

        provider = SupabaseAuthProvider(runtime_settings(), factory)
        with self.assertRaises(AuthenticationUnavailable):
            provider.authenticate_credentials("teacher.one", "pw")

    def test_sign_out_uses_local_scope(self):
        client_factory = FakeClientFactory()
        provider = SupabaseAuthProvider(runtime_settings(), client_factory)

        provider.sign_out(ACCESS_TOKEN, REFRESH_TOKEN)

        self.assertEqual(
            client_factory.clients[0].auth.set_session_calls,
            [(ACCESS_TOKEN, REFRESH_TOKEN)],
        )
        self.assertEqual(
            client_factory.clients[0].auth.sign_out_calls,
            [{"scope": "local"}],
        )

    def test_strict_local_sign_out_propagates_failure(self):
        client_factory = FakeClientFactory()
        client_factory.clients = []
        provider = SupabaseAuthProvider(runtime_settings(), client_factory)
        client_factory.sign_out_error = RuntimeError("provider failure")

        with self.assertRaisesRegex(RuntimeError, "provider failure"):
            provider.sign_out_local(ACCESS_TOKEN, REFRESH_TOKEN)

        self.assertEqual(
            client_factory.clients[0].auth.set_session_calls,
            [(ACCESS_TOKEN, REFRESH_TOKEN)],
        )
        self.assertEqual(
            client_factory.clients[0].auth.sign_out_calls,
            [{"scope": "local"}],
        )

    def test_user_scoped_client_uses_publishable_key_and_access_token(self):
        client_factory = FakeClientFactory()
        provider = SupabaseAuthProvider(runtime_settings(), client_factory)

        provider.create_user_scoped_client(ACCESS_TOKEN)

        self.assertEqual(
            [api_key for _, api_key, _ in client_factory.calls],
            [PUBLISHABLE_KEY],
        )
        self.assertEqual(
            client_factory.clients[0].postgrest.access_tokens,
            [ACCESS_TOKEN],
        )


class LiveVerificationScriptTests(unittest.TestCase):
    def test_local_auth_verification_script_covers_the_auth05_checks(self):
        self.assertTrue(LIVE_VERIFICATION_SCRIPT.exists())
        script = LIVE_VERIFICATION_SCRIPT.read_text(encoding="utf-8")

        for marker in (
            "refusing to verify against a non-local Supabase URL",
            "SUPABASE_AUTH_ADMIN_JWT",
            "RedisSessionInterface",
            "create_user_scoped_client",
            "grant_type=refresh_token",
            "status='inactive'",
            "Invalid username or password.",
            "csrf_token",
            "429",
            "--child",
            "delete from public.profiles",
            "INITIAL_REDIS_KEYS",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, script)
        self.assertNotIn("flushdb", script.lower())
        self.assertNotIn("flushall", script.lower())

    def test_role_matrix_verifier_is_local_and_preserves_existing_redis_keys(self):
        self.assertTrue(ROLE_MATRIX_VERIFICATION_SCRIPT.exists())
        script = ROLE_MATRIX_VERIFICATION_SCRIPT.read_text(encoding="utf-8")

        self.assertIn("refusing to use a non-local Redis URL", script)
        self.assertIn("refusing to use a non-local Supabase URL", script)
        self.assertIn("INITIAL_REDIS_KEYS", script)
        self.assertIn("key not in INITIAL_REDIS_KEYS", script)
        self.assertIn("def browser_login(token, role):", script)
        self.assertIn("def browser_cleanup(token):", script)
        self.assertNotIn("flushdb", script.lower())
        self.assertNotIn("flushall", script.lower())
        main = script.split("def main():", 1)[1]
        self.assertLess(
            main.index("install_browser_broker()"),
            main.index("create_fixtures()"),
        )


if __name__ == "__main__":
    unittest.main()
