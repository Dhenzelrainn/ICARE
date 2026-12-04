import time
import unittest
from unittest.mock import patch

from app import app
from core.login_attempts import LoginAttempts
from core.session_policy import (
    DEFAULT_POLICY,
    SecurityPolicy,
    SecurityPolicyCache,
    expiry_reason,
)
from tests.test_auth import FakeAuthProvider


class ExpiryRuleTests(unittest.TestCase):
    def test_both_limits_expire_exactly_at_the_boundary(self):
        for key, seconds, reason in (
            ("login_at", 24 * 3600, "session_expired"),
            ("last_active_at", 30 * 60, "inactivity_timeout"),
        ):
            state = {"login_at": 10_000, "last_active_at": 10_000}
            state["login_at" if key == "last_active_at" else "last_active_at"] = (
                10_000 + seconds
            )
            with self.subTest(key=key):
                self.assertIsNone(
                    expiry_reason(state, DEFAULT_POLICY, 10_000 + seconds - 1)
                )
                self.assertEqual(
                    expiry_reason(state, DEFAULT_POLICY, 10_000 + seconds),
                    reason,
                )

    def test_absent_timestamps_pass_and_corrupt_ones_expire(self):
        self.assertIsNone(expiry_reason({}, DEFAULT_POLICY, 10_000))
        self.assertEqual(
            expiry_reason({"login_at": "x"}, DEFAULT_POLICY, 10_000),
            "session_expired",
        )
        self.assertEqual(
            expiry_reason({"last_active_at": None}, DEFAULT_POLICY, 10_000),
            "inactivity_timeout",
        )


class PolicyCacheTests(unittest.TestCase):
    def test_reloads_after_ttl_and_keeps_last_value_on_failure(self):
        now = [0.0]
        values = [SecurityPolicy(1, 5, 3, 5), RuntimeError("down")]

        def load():
            value = values.pop(0)
            if isinstance(value, Exception):
                raise value
            return value

        cache = SecurityPolicyCache(load, clock=lambda: now[0])
        self.assertEqual(cache.current().max_session_hours, 1)
        now[0] = 29
        self.assertEqual(cache.current().max_session_hours, 1)
        self.assertEqual(len(values), 1)
        now[0] = 30
        self.assertEqual(cache.current().max_session_hours, 1)
        self.assertEqual(values, [])

    def test_defaults_when_nothing_was_ever_read(self):
        def load():
            raise RuntimeError("down")

        self.assertEqual(SecurityPolicyCache(load).current(), DEFAULT_POLICY)
        self.assertEqual(SecurityPolicyCache(None).current(), DEFAULT_POLICY)


class ActivityStore:
    def __init__(self):
        self.closed = []

    def record_login(self, *args):
        return "activity-1"

    def is_active(self, identifier, user_id):
        return True

    def close_session(self, identifier, user_id, *, remote, reason):
        self.closed.append(reason)


class SessionClockRouteTests(unittest.TestCase):
    def setUp(self):
        self.provider = FakeAuthProvider()
        self.store = ActivityStore()
        self.policy = SecurityPolicyCache(None)
        extensions = patch.dict(app.extensions, {
            "icare_auth_provider": self.provider,
            "icare_activity_store": self.store,
            "icare_security_policy": self.policy,
            "icare_login_attempts": LoginAttempts(),
        })
        extensions.start()
        self.addCleanup(extensions.stop)
        config = patch.dict(app.config, {"AUTH_LOGIN_ENABLED": True})
        config.start()
        self.addCleanup(config.stop)
        self.client = app.test_client()

    def sign_in(self, **times):
        with self.client.session_transaction() as state:
            state["_user_id"] = self.provider.result.user.id
            state["access_token"] = "access"
            state["refresh_token"] = "refresh"
            state["activity_session_id"] = "activity-1"
            state.update(times)

    def stored(self):
        with self.client.session_transaction() as state:
            return dict(state)

    def test_idle_page_request_redirects_without_calling_the_provider(self):
        old = time.time() - 31 * 60
        self.sign_in(login_at=old, last_active_at=old)

        response = self.client.get("/teacher/students")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        self.assertEqual(self.provider.validation_calls, [])
        self.assertEqual(self.store.closed, ["inactivity_timeout"])
        self.assertNotIn("access_token", self.stored())

    def test_over_age_api_request_is_unauthorized(self):
        self.sign_in(
            login_at=time.time() - 25 * 3600, last_active_at=time.time()
        )

        response = self.client.get("/api/announcements/unread-count")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.store.closed, ["session_expired"])

    def test_only_foreground_requests_count_as_activity(self):
        earlier = time.time() - 600
        self.sign_in(login_at=earlier, last_active_at=earlier)

        self.client.get("/api/announcements/unread-count")
        self.assertEqual(self.stored()["last_active_at"], earlier)

        self.client.get("/teacher/students")
        self.assertGreater(self.stored()["last_active_at"], earlier)
        self.assertEqual(self.stored()["login_at"], earlier)

    def test_session_without_timestamps_is_stamped(self):
        self.sign_in()

        self.client.get("/teacher/students")

        self.assertIn("login_at", self.stored())
        self.assertIn("last_active_at", self.stored())

    def test_a_shorter_policy_expires_an_existing_session(self):
        earlier = time.time() - 600
        self.sign_in(login_at=earlier, last_active_at=earlier)
        self.policy = SecurityPolicyCache(lambda: SecurityPolicy(24, 5, 5, 15))
        app.extensions["icare_security_policy"] = self.policy

        response = self.client.get("/teacher/students")

        self.assertEqual(response.status_code, 302)


if __name__ == "__main__":
    unittest.main()
