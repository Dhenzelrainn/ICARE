import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app import app
from core.maintenance_mode import MaintenanceCache, MaintenanceWindow
from core.session_policy import SecurityPolicyCache
from roles.superadmin.settings.privacy_notice import PublicNoticeCache
from roles.superadmin.settings.store import SettingsStoreUnavailable
from tests import test_authorization as matrix
from tests.test_authorization import FakeAuthProvider


API = "/api/public/privacy-notice"
PAGE = "/privacy-notice"
PUBLISHED = {
    "version": 2, "published_at": "2026-12-10T12:00:00+00:00", "body": "<b>text</b>"
}
ROLES = (None, "SuperAdmin", "Admin", "Teacher", "Student")


class FakeStore:
    def __init__(self):
        self.published = PUBLISHED
        self.error = None
        self.reads = 0

    def read_public(self):
        self.reads += 1
        if self.error:
            raise self.error
        return self.published


class PublicPrivacyNoticeTests(unittest.TestCase):
    client_for = matrix.RouteMatrixTests.client_for

    def setUp(self):
        self.store = FakeStore()
        self.clock = 0.0
        self.cache = PublicNoticeCache(clock=lambda: self.clock)
        now = datetime.now(timezone.utc)
        active = MaintenanceWindow(now - timedelta(hours=1), now + timedelta(hours=1))
        for patcher in (
            patch.dict(app.extensions, {
                "icare_auth_provider": FakeAuthProvider(),
                "icare_privacy_notice_store": self.store,
                "icare_privacy_notice_cache": self.cache,
                # Every assertion below holds during active maintenance.
                "icare_maintenance": MaintenanceCache(lambda: active, ttl=0),
                "icare_security_policy": SecurityPolicyCache(None),
            }),
            patch.dict(app.config, {
                "AUTH_LOGIN_ENABLED": True,
                "APP_ENV": "development",
            }),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_every_identity_reads_only_the_current_publication(self):
        for role in ROLES:
            with self.subTest(role=role):
                response = self.client_for(role).get(API)

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.get_json(),
                    {"data": {**PUBLISHED, "title": "Privacy Notice"}},
                )
                self.assertIn("no-store", response.headers["Cache-Control"])

    def test_nothing_published_and_unavailable_storage_are_safe(self):
        client = app.test_client()
        self.store.published = None
        response = client.get(API)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.get_json(),
            {"error": "No Privacy Notice has been published yet."},
        )
        self.store.error = SettingsStoreUnavailable("secret")
        self.cache.clear()
        with self.assertLogs("app", level="WARNING"):
            response = client.get(API)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("secret", response.get_data(as_text=True))
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_anonymous_traffic_reads_storage_once_per_ten_seconds(self):
        client = app.test_client()
        for _ in range(5):
            self.assertEqual(client.get(API).status_code, 200)
        self.assertEqual(self.store.reads, 1)

        self.store.published = {**PUBLISHED, "version": 3}
        self.clock = 9.9
        self.assertEqual(client.get(API).get_json()["data"]["version"], 2)
        self.clock = 10.0
        self.assertEqual(client.get(API).get_json()["data"]["version"], 3)
        self.assertEqual(self.store.reads, 2)

    def test_a_failed_read_is_not_cached(self):
        client = app.test_client()
        self.store.error = SettingsStoreUnavailable("secret")
        with self.assertLogs("app", level="WARNING"):
            self.assertEqual(client.get(API).status_code, 503)
        self.store.error = None
        self.assertEqual(client.get(API).status_code, 200)

    def test_the_page_is_public_and_exact(self):
        for role in ROLES:
            with self.subTest(role=role):
                response = self.client_for(role).get(PAGE)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("under maintenance", response.get_data(as_text=True))
        client = app.test_client()
        for path in (f"{PAGE}/", f"{PAGE}/1", f"{API}/1", "/api/public/other"):
            with self.subTest(path=path):
                self.assertNotEqual(client.get(path).status_code, 200)
        self.assertEqual(client.post(API).status_code, 405)


if __name__ == "__main__":
    unittest.main()
