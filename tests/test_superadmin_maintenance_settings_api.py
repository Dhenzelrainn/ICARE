import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app import app
from core.login_attempts import LoginAttempts
from core.maintenance_mode import MaintenanceCache
from core.session_policy import SecurityPolicyCache
from roles.superadmin.settings.store import (
    SettingsStoreUnavailable,
    SettingsStoreValidationError,
)
from tests.test_settings_audit_api import (
    CSRF_TOKEN,
    MUTATION_ID,
    SUPERADMIN_ID,
    FakeIdentityProvider,
    SettingsAuditApiTests,
)


PATH = "/api/superadmin/settings/maintenance"
CANCEL = f"{PATH}/cancel"
NOW = datetime.now(timezone.utc).replace(microsecond=0)
STARTS = (NOW + timedelta(hours=1)).isoformat()
ENDS = (NOW + timedelta(hours=3)).isoformat()
ROW = {"starts_at": STARTS, "ends_at": ENDS, "revision": 4}


class FakeStore:
    def __init__(self):
        self.calls = []
        self.row = ROW
        self.result = {**ROW, "status": "ok", "changed": True}
        self.error = None

    def get(self, actor_id):
        self.calls.append(("get", actor_id))
        if self.error:
            raise self.error
        return self.row

    def apply(self, actor_id, action, starts_at, ends_at, **context):
        self.calls.append(("apply", actor_id, action, starts_at, ends_at, context))
        if self.error:
            raise self.error
        return self.result


class RecordingCache(MaintenanceCache):
    refreshed = 0

    def refresh(self):
        self.refreshed += 1


class MaintenanceSettingsApiTests(unittest.TestCase):
    client_for = SettingsAuditApiTests.client_for

    def setUp(self):
        self.provider = FakeIdentityProvider()
        self.store = FakeStore()
        self.cache = RecordingCache(None)
        for patcher in (
            patch.dict(app.extensions, {
                "icare_auth_provider": self.provider,
                "icare_maintenance_store": self.store,
                "icare_maintenance": self.cache,
                "icare_security_policy": SecurityPolicyCache(None),
                "icare_login_attempts": LoginAttempts(),
            }),
            patch.dict(app.config, {
                "AUTH_LOGIN_ENABLED": True,
                "APP_ENV": "development",
            }),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def cancel_form(self, **overrides):
        return {
            "expected_revision": "4",
            "mutation_id": MUTATION_ID,
            "password": "correct-password",
            "csrf_token": CSRF_TOKEN,
            **overrides,
        }

    def form(self, **overrides):
        return self.cancel_form(**{
            "start_now": "false",
            "starts_at": STARTS,
            "ends_at": ENDS,
            **overrides,
        })

    def test_read_returns_state_window_timezone_and_revision(self):
        response = self.client_for().get(PATH)

        self.assertEqual(response.get_json(), {"data": {
            "state": "scheduled",
            "window": {"starts_at": STARTS, "ends_at": ENDS},
            "timezone": "Asia/Manila",
            "revision": 4,
        }})
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(self.store.calls, [("get", SUPERADMIN_ID)])

    def test_a_finished_window_reads_as_off(self):
        self.store.row = {
            "starts_at": (NOW - timedelta(hours=3)).isoformat(),
            "ends_at": (NOW - timedelta(hours=1)).isoformat(),
            "revision": 5,
        }
        data = self.client_for().get(PATH).get_json()["data"]

        self.assertEqual((data["state"], data["window"]), ("off", None))

    def test_only_a_super_admin_reaches_the_store(self):
        with self.assertLogs("app", level="WARNING"):
            self.assertEqual(app.test_client().get(PATH).status_code, 401)
            self.assertEqual(self.client_for("Admin").get(PATH).status_code, 403)
            for path, data in ((PATH, self.form()), (CANCEL, self.cancel_form())):
                self.assertEqual(
                    self.client_for("Admin").post(path, data=data).status_code,
                    403,
                )
        self.assertEqual(self.store.calls, [])

    def test_invalid_requests_never_reach_the_store(self):
        client = self.client_for()
        missing_csrf = self.form()
        del missing_csrf["csrf_token"]
        invalid = [
            (PATH, missing_csrf),
            (PATH, self.form(extra="1")),
            (PATH, self.form(start_now="yes")),
            (PATH, self.form(start_now="true")),
            (PATH, self.cancel_form(start_now="false", ends_at=ENDS)),
            (PATH, self.form(starts_at="2026-12-10T20:00:00")),
            (PATH, self.form(ends_at=STARTS)),
            (PATH, self.form(ends_at=(NOW + timedelta(hours=74)).isoformat())),
            (PATH, self.form(expected_revision="-1")),
            (PATH, self.form(mutation_id="nope")),
            (PATH, self.form(password="")),
            (CANCEL, self.cancel_form(ends_at=ENDS)),
        ]
        with self.assertLogs("app", level="WARNING"):
            for path, data in invalid:
                with self.subTest(data=data):
                    self.assertEqual(
                        client.post(path, data=data).status_code, 400
                    )
        self.assertEqual(self.store.calls, [])

    def test_wrong_password_does_not_apply(self):
        with self.assertLogs("app", level="WARNING"):
            response = self.client_for().post(
                PATH, data=self.form(password="wrong")
            )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.store.calls, [])

    def test_schedule_start_now_and_cancel(self):
        client = self.client_for()
        start_now = self.form(start_now="true")
        del start_now["starts_at"]
        for path, data, action, has_start, has_end in (
            (PATH, self.form(), "schedule", True, True),
            (PATH, start_now, "start_now", False, True),
            (CANCEL, self.cancel_form(), "cancel", False, False),
        ):
            with self.subTest(action=action):
                response = client.post(path, data=data)

                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.get_json()["data"]["changed"])
                self.assertNotIn("status", response.get_json()["data"])
                _, actor, sent, starts, ends, context = self.store.calls[-1]
                self.assertEqual((actor, sent), (SUPERADMIN_ID, action))
                self.assertEqual(starts is not None, has_start)
                self.assertEqual(ends is not None, has_end)
                self.assertEqual(context["expected_revision"], 4)
                self.assertEqual(len(context["request_digest"]), 64)
        self.assertEqual(self.cache.refreshed, 3)
        digests = {call[-1]["request_digest"] for call in self.store.calls}
        self.assertEqual(len(digests), 3)

    def test_conflicts_and_failures_are_not_success(self):
        client = self.client_for()
        with self.assertLogs("app", level="WARNING"):
            for code in ("stale_revision", "window_active", "mutation_id_reused"):
                self.store.result = {"status": "conflict", "code": code}
                self.assertEqual(
                    client.post(PATH, data=self.form()).status_code, 409
                )
            self.store.error = SettingsStoreValidationError("secret")
            self.assertEqual(
                client.post(PATH, data=self.form()).status_code, 400
            )
            self.store.error = SettingsStoreUnavailable("secret")
            response = client.post(PATH, data=self.form())
            self.assertEqual(client.get(PATH).status_code, 503)
        self.assertEqual(
            response.get_json(), {"error": "Settings are unavailable right now."}
        )
        self.assertEqual(self.cache.refreshed, 0)


if __name__ == "__main__":
    unittest.main()
