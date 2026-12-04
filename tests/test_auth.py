import re
import unittest
import uuid
from unittest.mock import patch

from flask import request

from app import app as flask_app
from core.login_attempts import (
    LOCKED_MESSAGE,
    LoginAttempts,
    LoginAttemptsUnavailable,
)
from core.session_policy import SecurityPolicyCache
from core.auth import (
    CSRF_SESSION_KEY,
    AuthenticatedUser,
    AuthenticationRejected,
    AuthenticationResult,
    AuthenticationUnavailable,
    SessionTokens,
)


ACCESS_TOKEN = "access-token-not-for-the-cookie"
REFRESH_TOKEN = "refresh-token-not-for-the-cookie"


class FakeAuthProvider:
    def __init__(self):
        self.result = AuthenticationResult(
            user=AuthenticatedUser(
                id="0c98f2b6-aef3-43a2-a3ca-bb7b6ae82c13",
                username="teacher.one",
                role="Teacher",
                daycare_id="d4e4eb50-314f-45fc-a23c-c6b1b1a2bf0a",
            ),
            tokens=SessionTokens(
                access_token=ACCESS_TOKEN,
                refresh_token=REFRESH_TOKEN,
                expires_at=4_102_444_800,
            ),
        )
        self.error = None
        self.authenticate_calls = []
        self.validation_calls = []
        self.sign_out_calls = []

    def authenticate_credentials(self, username, password):
        self.authenticate_calls.append((username, password))
        if self.error:
            raise self.error
        return self.result

    def validate_session(self, access_token, refresh_token, user_id):
        self.validation_calls.append((access_token, refresh_token, user_id))
        if self.error:
            raise self.error
        return self.result

    def sign_out(self, access_token, refresh_token):
        self.sign_out_calls.append((access_token, refresh_token))


class AuthRouteTests(unittest.TestCase):
    def setUp(self):
        self.original_auth_enabled = flask_app.config.get(
            "AUTH_LOGIN_ENABLED", False
        )
        self.original_provider = flask_app.extensions.get(
            "icare_auth_provider"
        )
        self.provider = FakeAuthProvider()
        flask_app.config["AUTH_LOGIN_ENABLED"] = True
        flask_app.extensions["icare_auth_provider"] = self.provider
        # Each test gets its own failure counters, never the shared Redis ones.
        original_attempts = flask_app.extensions.get("icare_login_attempts")
        flask_app.extensions["icare_login_attempts"] = LoginAttempts()
        policy = patch.dict(
            flask_app.extensions,
            {"icare_security_policy": SecurityPolicyCache(None)},
        )
        policy.start()
        self.addCleanup(policy.stop)
        self.addCleanup(
            flask_app.extensions.__setitem__,
            "icare_login_attempts",
            original_attempts,
        )
        self.client = flask_app.test_client()
        address = uuid.uuid4().int & 0xFFFFFF
        remote_address = (
            f"10.{(address >> 16) & 255}."
            f"{(address >> 8) & 255}.{address & 255}"
        )
        self.environ = {"REMOTE_ADDR": remote_address}

    def tearDown(self):
        flask_app.config["AUTH_LOGIN_ENABLED"] = self.original_auth_enabled
        if self.original_provider is None:
            flask_app.extensions.pop("icare_auth_provider", None)
        else:
            flask_app.extensions["icare_auth_provider"] = self.original_provider

    def csrf_token(self):
        response = self.client.get("/login", environ_overrides=self.environ)
        self.assertEqual(response.status_code, 200)
        match = re.search(
            r'<meta name="csrf-token" content="([^"]+)"',
            response.get_data(as_text=True),
        )
        self.assertIsNotNone(match)
        return match.group(1)

    def post_login(self, csrf_token, username="teacher.one", password="correct-password"):
        return self.client.post(
            "/login",
            data={
                "csrf_token": csrf_token,
                "username": username,
                "password": password,
            },
            environ_overrides=self.environ,
        )

    def test_login_form_contains_csrf_token(self):
        token = self.csrf_token()

        self.assertGreaterEqual(len(token), 32)

    def test_login_stays_disabled_when_auth_is_not_enabled(self):
        flask_app.config["AUTH_LOGIN_ENABLED"] = False

        self.assertEqual(
            self.client.get(
                "/login",
                environ_overrides=self.environ,
            ).status_code,
            503,
        )
        self.assertEqual(
            self.client.post(
                "/login",
                data={"username": "teacher.one", "password": "password"},
                environ_overrides=self.environ,
            ).status_code,
            503,
        )
        self.assertEqual(self.provider.authenticate_calls, [])

    def test_invalid_input_uses_a_generic_failure_without_authentication(self):
        token = self.csrf_token()

        response = self.post_login(token, username="", password="")

        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.provider.authenticate_calls, [])

    def test_login_page_is_never_cached_with_its_csrf_token(self):
        response = self.client.get("/login", environ_overrides=self.environ)

        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_expired_login_page_returns_to_login_with_an_explanation(self):
        response = self.client.post(
            "/login",
            data={
                "csrf_token": "stale",
                "username": "teacher.one",
                "password": "correct-password",
            },
            environ_overrides=self.environ,
        )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["Location"], "/login?expired=1")
        # A forged cross-site post must not be able to replace the session.
        self.assertNotIn("Set-Cookie", response.headers)
        self.assertEqual(self.provider.authenticate_calls, [])
        page = self.client.get(
            response.headers["Location"], environ_overrides=self.environ
        )
        self.assertIn("This page expired", page.get_data(as_text=True))

    def test_login_rejects_missing_csrf_before_authentication(self):
        response = self.client.post(
            "/login",
            data={"username": "teacher.one", "password": "correct-password"},
            environ_overrides=self.environ,
        )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["Location"], "/login?expired=1")
        self.assertEqual(self.provider.authenticate_calls, [])

    def test_a_late_request_cannot_restore_a_logged_out_session(self):
        self.post_login(self.csrf_token())
        with self.client.session_transaction() as state:
            token = state[CSRF_SESSION_KEY]
        cookie = self.client.get_cookie("icare_session").value
        interface = flask_app.session_interface

        for change in (lambda late: late.update(username="late"), lambda late: late.clear()):
            with self.subTest(change=change):
                # A request that starts while signed in and finishes after logout.
                with flask_app.test_request_context(
                    headers={"Cookie": f"icare_session={cookie}"}
                ):
                    late = interface.open_session(flask_app, request)
                if late.get("_user_id"):
                    self.client.post(
                        "/logout",
                        data={"csrf_token": token},
                        environ_overrides=self.environ,
                    )
                    first = late
                change(first)
                response = flask_app.response_class()
                interface.save_session(flask_app, first, response)

                self.assertNotIn("Set-Cookie", response.headers)
                with self.client.session_transaction() as state:
                    self.assertNotIn("access_token", state)

    def test_successful_login_rotates_cookie_and_keeps_tokens_server_side(self):
        csrf_token = self.csrf_token()
        initial_cookie = self.client.get_cookie("icare_session")

        response = self.post_login(csrf_token)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/teacherdashboard")
        new_cookie = self.client.get_cookie("icare_session")
        self.assertIsNotNone(initial_cookie)
        self.assertIsNotNone(new_cookie)
        self.assertNotEqual(initial_cookie.value, new_cookie.value)
        self.assertNotIn(ACCESS_TOKEN, new_cookie.value)
        self.assertNotIn(REFRESH_TOKEN, new_cookie.value)
        with self.client.session_transaction() as stored_session:
            self.assertEqual(stored_session["access_token"], ACCESS_TOKEN)
            self.assertEqual(stored_session["refresh_token"], REFRESH_TOKEN)

    def test_invalid_credentials_use_a_generic_failure_message(self):
        self.provider.error = AuthenticationRejected()
        token = self.csrf_token()

        response = self.post_login(token, username="unknown.user")
        followed = self.client.get(
            response.headers["Location"],
            follow_redirects=True,
            environ_overrides=self.environ,
        )

        self.assertEqual(response.status_code, 303)
        self.assertIn(
            "Invalid username or password.",
            followed.get_data(as_text=True),
        )
        self.assertNotIn("unknown.user", followed.get_data(as_text=True))

    def test_session_identity_is_rechecked_and_inactive_users_are_cleared(self):
        token = self.csrf_token()
        self.post_login(token)

        response = self.client.get(
            "/teacher/students",
            environ_overrides=self.environ,
        )

        # A trusted identity reaches the handler, which is still a DB stub.
        self.assertEqual(response.status_code, 503)
        with self.client.session_transaction() as stored_session:
            self.assertEqual(stored_session["role"], "Teacher")
            self.assertEqual(
                stored_session["daycare_id"],
                "d4e4eb50-314f-45fc-a23c-c6b1b1a2bf0a",
            )
        self.assertEqual(len(self.provider.validation_calls), 1)

        self.provider.error = AuthenticationRejected()
        rejected = self.client.get(
            "/teacher/students",
            environ_overrides=self.environ,
        )

        self.assertEqual(rejected.status_code, 302)
        self.assertIn("/login", rejected.headers["Location"])
        with self.client.session_transaction() as stored_session:
            self.assertNotIn("access_token", stored_session)
            self.assertNotIn("refresh_token", stored_session)

    def test_logout_requires_post_and_csrf_then_clears_tokens(self):
        token = self.csrf_token()
        self.post_login(token)

        self.assertEqual(
            self.client.get("/logout", environ_overrides=self.environ).status_code,
            405,
        )
        self.assertEqual(
            self.client.post(
                "/logout",
                environ_overrides=self.environ,
            ).status_code,
            400,
        )

        logout_token = self.csrf_token()
        response = self.client.post(
            "/logout",
            data={"csrf_token": logout_token},
            environ_overrides=self.environ,
        )

        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.provider.sign_out_calls, [(ACCESS_TOKEN, REFRESH_TOKEN)])
        with self.client.session_transaction() as stored_session:
            self.assertNotIn("access_token", stored_session)
            self.assertNotIn("refresh_token", stored_session)

    def failure_text(self, username="teacher.one"):
        # A new address keeps the per-IP limit out of the lockout tests.
        address = uuid.uuid4().int & 0xFFFF
        self.environ = {"REMOTE_ADDR": f"11.0.{address >> 8}.{address & 255}"}
        response = self.post_login(self.csrf_token(), username=username)
        return self.client.get(
            response.headers["Location"],
            environ_overrides=self.environ,
        ).get_data(as_text=True)

    def test_repeated_failures_lock_any_username(self):
        self.provider.error = AuthenticationRejected()
        for username in ("teacher.one", "no.such.user"):
            with self.subTest(username=username):
                for _ in range(4):
                    self.assertNotIn(LOCKED_MESSAGE, self.failure_text(username))
                self.assertIn(LOCKED_MESSAGE, self.failure_text(username))
                calls = len(self.provider.authenticate_calls)
                self.assertIn(LOCKED_MESSAGE, self.failure_text(username))
                self.assertEqual(len(self.provider.authenticate_calls), calls)

    def test_successful_login_clears_failures(self):
        self.provider.error = AuthenticationRejected()
        for _ in range(4):
            self.failure_text()
        self.provider.error = None
        self.post_login(self.csrf_token())
        self.client = flask_app.test_client()
        self.provider.error = AuthenticationRejected()

        self.assertNotIn(LOCKED_MESSAGE, self.failure_text())

    def test_outages_return_503_without_counting_or_signing_in(self):
        self.provider.error = AuthenticationUnavailable()
        for _ in range(6):
            self.environ = {"REMOTE_ADDR": f"12.0.0.{_ + 1}"}
            response = self.post_login(self.csrf_token())
            self.assertEqual(response.status_code, 503)
        self.assertFalse(
            flask_app.extensions["icare_login_attempts"].is_locked("teacher.one")
        )

        class Broken:
            def is_locked(self, username):
                raise LoginAttemptsUnavailable()

        flask_app.extensions["icare_login_attempts"] = Broken()
        self.provider.error = None
        response = self.post_login(self.csrf_token())
        self.assertEqual(response.status_code, 503)
        with self.client.session_transaction() as state:
            self.assertNotIn("access_token", state)

    def test_login_attempts_are_rate_limited(self):
        self.provider.error = AuthenticationRejected()
        token = self.csrf_token()

        for _ in range(5):
            response = self.post_login(token)
            self.assertEqual(response.status_code, 303)

        limited = self.post_login(token)

        self.assertEqual(limited.status_code, 429)


if __name__ == "__main__":
    unittest.main()
