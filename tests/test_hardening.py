import io
import unittest
from unittest.mock import patch

from app import app as flask_app
from core.auth import (
    AuthenticationExpired,
    AuthenticationRejected,
    AuthenticationUnavailable,
    SupabaseAuthProvider,
)
from tests.test_auth_service import (
    ACCESS_TOKEN,
    REFRESH_TOKEN,
    USER_ID,
    FakeClientFactory,
    runtime_settings,
)


class SessionValidationErrorTests(unittest.TestCase):
    def _validate(self, error):
        factory = FakeClientFactory()
        factory.auth_session_error = error
        SupabaseAuthProvider(runtime_settings(), factory).validate_session(
            ACCESS_TOKEN, REFRESH_TOKEN, USER_ID
        )

    def test_an_outage_is_not_a_rejected_session(self):
        from supabase_auth.errors import AuthApiError, AuthRetryableError

        for error in (
            ConnectionError("offline"),
            TimeoutError(),
            AuthRetryableError("gateway", 503),
            AuthApiError("slow down", 429, None),
            AuthApiError("broken", 500, None),
        ):
            with self.subTest(error=error):
                with self.assertRaises(AuthenticationUnavailable):
                    self._validate(error)

    def test_a_refused_token_is_still_rejected(self):
        from supabase_auth.errors import AuthApiError, AuthSessionMissingError

        for error in (
            AuthApiError("bad", 401, "bad_jwt"),
            AuthApiError("gone", 403, "session_not_found"),
            AuthSessionMissingError(),
        ):
            with self.subTest(error=error):
                with self.assertRaises(AuthenticationRejected) as raised:
                    self._validate(error)
                self.assertNotIsInstance(raised.exception, AuthenticationExpired)


class _OfflineProvider:
    def validate_session(self, *args):
        raise AuthenticationUnavailable()

    def sign_out(self, *args):
        pass


class RequestHardeningTests(unittest.TestCase):
    def setUp(self):
        for key, value in (("AUTH_LOGIN_ENABLED", True), ("TESTING", True)):
            patcher = patch.dict(flask_app.config, {key: value})
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.dict(
            flask_app.extensions, {"icare_auth_provider": _OfflineProvider()}
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = flask_app.test_client()

    def _sign_in(self):
        with self.client.session_transaction() as session:
            session["_user_id"] = USER_ID
            session["access_token"] = ACCESS_TOKEN
            session["refresh_token"] = REFRESH_TOKEN
            session["_csrf_token"] = "token"

    def test_an_outage_answers_503_and_keeps_the_session(self):
        self._sign_in()

        response = self.client.get("/Dashboard")

        self.assertEqual(response.status_code, 503)
        with self.client.session_transaction() as session:
            self.assertEqual(session["_user_id"], USER_ID)

    def test_logout_still_works_during_an_outage(self):
        self._sign_in()

        response = self.client.post("/logout", data={"csrf_token": "token"})

        self.assertEqual(response.status_code, 303)
        with self.client.session_transaction() as session:
            self.assertNotIn("_user_id", session)

    def test_signed_in_responses_are_not_cached(self):
        self._sign_in()

        response = self.client.get("/Dashboard")

        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_assets_do_not_touch_the_session(self):
        self._sign_in()

        # The offline provider would turn any session check into a 503.
        response = self.client.get("/frontend-assets/assets/missing.js")

        self.assertEqual(response.status_code, 404)
        with self.client.session_transaction() as session:
            self.assertNotIn("last_active_at", session)

    def test_an_oversized_anonymous_post_is_refused(self):
        response = self.client.post(
            "/logout",
            data={"file": (io.BytesIO(b"x" * (2 * 1024 * 1024)), "big.bin")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 413)

    def test_barangay_errors_do_not_leak_details(self):
        with patch("roles.admin.routes.json.load", side_effect=OSError("C:/secret/path")):
            with flask_app.test_request_context("/api/barangays"):
                response, status = flask_app.view_functions["get_barangays"]()

        self.assertEqual(status, 500)
        self.assertNotIn("secret", response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
