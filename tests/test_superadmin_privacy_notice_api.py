import unittest
from unittest.mock import patch

from app import app
from core.login_attempts import LoginAttempts
from core.session_policy import SecurityPolicyCache
from roles.superadmin.settings.audit_retention import SettingsAuditStore
from roles.superadmin.settings.store import (
    SettingsStoreUnavailable,
    SettingsStoreValidationError,
)
from tests import test_settings_audit_api as audit
from tests.test_settings_audit_api import (
    CSRF_TOKEN,
    MUTATION_ID,
    SUPERADMIN_ID,
    FakeIdentityProvider,
)


PATH = "/api/superadmin/settings/privacy-notice"
DRAFT = f"{PATH}/draft"
PUBLISH = f"{PATH}/publish"
VERSIONS = f"{PATH}/versions"
AT = "2026-12-10T12:00:00+00:00"
PUBLISHED = {"version": 2, "published_at": AT, "body": "Published text"}
NOTICE = {"revision": 3, "draft_body": "Draft text", "published": PUBLISHED}


class FakeStore:
    def __init__(self):
        self.calls = []
        self.error = None
        self.result = {"status": "ok", "changed": True, "revision": 4}
        self.versions = [{"version": 2, "published_at": AT}]
        self.version = PUBLISHED

    def _call(self, *call):
        self.calls.append(call)
        if self.error:
            raise self.error

    def get(self, actor_id):
        self._call("get", actor_id)
        return NOTICE

    def save_draft(self, actor_id, body, **context):
        self._call("save_draft", actor_id, body, context)
        return self.result

    def publish(self, actor_id, **context):
        self._call("publish", actor_id, context)
        return {**self.result, "version": 3}

    def list_versions(self, actor_id, before_version, limit):
        self._call("list_versions", actor_id, before_version, limit)
        return self.versions[:limit]

    def get_version(self, actor_id, version):
        self._call("get_version", actor_id, version)
        return self.version


class PrivacyNoticeSettingsApiTests(unittest.TestCase):
    client_for = audit.SettingsAuditApiTests.client_for

    def setUp(self):
        self.provider = FakeIdentityProvider()
        self.store = FakeStore()
        for patcher in (
            patch.dict(app.extensions, {
                "icare_auth_provider": self.provider,
                "icare_privacy_notice_store": self.store,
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

    def draft(self, **overrides):
        return {
            "body": "New text\r\nsecond line",
            "expected_revision": "3",
            "mutation_id": MUTATION_ID,
            "csrf_token": CSRF_TOKEN,
            **overrides,
        }

    def publish(self, **overrides):
        return {
            "expected_revision": "3",
            "mutation_id": MUTATION_ID,
            "password": "correct-password",
            "csrf_token": CSRF_TOKEN,
            **overrides,
        }

    def test_read_returns_the_draft_and_publication(self):
        response = self.client_for().get(PATH)

        self.assertEqual(response.get_json(), {"data": NOTICE})
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_only_a_super_admin_reaches_the_store(self):
        requests = (
            ("get", PATH, None),
            ("get", VERSIONS, None),
            ("get", f"{VERSIONS}/1", None),
            ("post", DRAFT, self.draft()),
            ("post", PUBLISH, self.publish()),
        )
        with self.assertLogs("app", level="WARNING"):
            for method, path, data in requests:
                for role, status in (
                    (None, 401), ("Admin", 403)
                ):
                    client = app.test_client() if role is None else self.client_for(role)
                    with self.subTest(path=path, role=role):
                        response = client.open(path, method=method.upper(), data=data)
                        self.assertEqual(response.status_code, status)
        self.assertEqual(self.store.calls, [])

    def test_draft_save_normalizes_text_and_needs_no_password(self):
        response = self.client_for().post(DRAFT, data=self.draft())

        self.assertEqual(response.get_json(), {
            "data": {"changed": True, "revision": 4}
        })
        _, actor, body, context = self.store.calls[-1]
        self.assertEqual((actor, body), (SUPERADMIN_ID, "New text\nsecond line"))
        self.assertEqual(context["expected_revision"], 3)
        self.assertEqual(len(context["request_digest"]), 64)

    def test_the_largest_allowed_body_fits_the_request_limit(self):
        body = "\U0001F600" * 20_000
        response = self.client_for().post(DRAFT, data=self.draft(body=body))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.store.calls[-1][2], body)

    def test_publish_reauthenticates(self):
        client = self.client_for()
        with self.assertLogs("app", level="WARNING"):
            denied = client.post(PUBLISH, data=self.publish(password="wrong"))
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(self.store.calls, [])

        response = client.post(PUBLISH, data=self.publish())

        self.assertEqual(response.get_json()["data"]["version"], 3)
        self.assertEqual(self.store.calls[-1][0], "publish")

    def test_publishing_drops_the_cached_public_notice(self):
        cache = app.extensions["icare_privacy_notice_cache"]
        with patch.object(cache, "clear") as clear:
            self.client_for().post(DRAFT, data=self.draft())
            clear.assert_not_called()
            self.client_for().post(PUBLISH, data=self.publish())
            clear.assert_called_once()

    def test_invalid_requests_never_reach_the_store(self):
        client = self.client_for()
        no_csrf = self.draft()
        del no_csrf["csrf_token"]
        invalid = [
            (DRAFT, no_csrf, 400),
            (DRAFT, self.draft(password="x"), 400),
            (DRAFT, self.draft(body="  "), 400),
            (DRAFT, self.draft(body="a" * 20_001), 400),
            (DRAFT, self.draft(body="a" * 300_000), 413),
            (DRAFT, self.draft(expected_revision="-1"), 400),
            (DRAFT, self.draft(mutation_id="nope"), 400),
            (PUBLISH, self.publish(body="x"), 400),
            (PUBLISH, self.publish(password=""), 400),
        ]
        with self.assertLogs("app", level="WARNING"):
            for path, data, status in invalid:
                with self.subTest(path=path, keys=sorted(data), status=status):
                    self.assertEqual(
                        client.post(path, data=data).status_code, status
                    )
        self.assertEqual(self.store.calls, [])

    def test_history_is_paged_and_read_only(self):
        client = self.client_for()
        self.store.versions = [
            {"version": number, "published_at": AT} for number in range(30, 0, -1)
        ]
        first = client.get(VERSIONS).get_json()["data"]
        self.assertEqual(len(first["versions"]), 20)
        self.assertEqual(first["next_cursor"], 11)
        self.assertEqual(self.store.calls[-1][2:], (None, 21))

        self.store.versions = self.store.versions[20:]
        last = client.get(f"{VERSIONS}?cursor=11").get_json()["data"]
        self.assertIsNone(last["next_cursor"])
        self.assertEqual(self.store.calls[-1][2:], (11, 21))

        self.assertEqual(
            client.get(f"{VERSIONS}/2").get_json(), {"data": PUBLISHED}
        )
        self.store.version = None
        self.assertEqual(client.get(f"{VERSIONS}/9").status_code, 404)
        self.assertEqual(client.post(f"{VERSIONS}/2").status_code, 405)
        with self.assertLogs("app", level="WARNING"):
            for path in (
                f"{VERSIONS}?cursor=0", f"{VERSIONS}?limit=5", f"{VERSIONS}/0",
                f"{VERSIONS}/99999999999", f"{PATH}?x=1",
            ):
                with self.subTest(path=path):
                    self.assertEqual(client.get(path).status_code, 400)

    def test_conflicts_and_failures_are_generic(self):
        client = self.client_for()
        with self.assertLogs("app", level="WARNING") as logs:
            for code in ("stale_revision", "no_draft", "mutation_id_reused"):
                self.store.result = {"status": "conflict", "code": code}
                self.assertEqual(
                    client.post(DRAFT, data=self.draft()).status_code, 409
                )
            self.store.error = SettingsStoreValidationError("secret")
            self.assertEqual(
                client.post(DRAFT, data=self.draft()).status_code, 400
            )
            self.store.error = SettingsStoreUnavailable("secret")
            response = client.post(DRAFT, data=self.draft())
            self.assertEqual(client.get(PATH).status_code, 503)
        self.assertEqual(
            response.get_json(), {"error": "Settings are unavailable right now."}
        )
        self.assertNotIn("New text", "\n".join(logs.output))
        self.assertNotIn("secret", "\n".join(logs.output))


class ActivityLogTests(unittest.TestCase):
    def test_privacy_events_have_a_summary_and_label(self):
        store = SettingsAuditStore(None)
        row = {
            "id": MUTATION_ID, "occurred_at": AT, "actor_name": "A",
            "actor_role": "SuperAdmin",
            "setting_key": "operations.privacy_notice",
            "after_value": {"action": "published", "version": 1},
        }
        with patch.object(store, "_rpc", return_value=[row]):
            event = store.list_events_page(SUPERADMIN_ID, None, 10)[0]
        self.assertEqual(event["summary"], "Privacy Notice updated.")
        with patch.object(store, "_rpc", return_value=row):
            details = store.event_details(SUPERADMIN_ID, MUTATION_ID)
        self.assertEqual(details["setting_label"], "Privacy Notice")


if __name__ == "__main__":
    unittest.main()
