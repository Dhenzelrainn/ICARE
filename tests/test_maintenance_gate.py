import json
import re
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app import app
from core.auth import (
    DEFERRED_WRITE_ENDPOINTS,
    MIXED_WRITE_ENDPOINTS,
    PUBLIC_GAME_RULES,
    READ_ROLES,
    WRITE_METHODS,
    WRITE_ROLES,
)
from core.maintenance_mode import MaintenanceCache, MaintenanceWindow
from core.session_policy import SecurityPolicyCache
from tests import test_authorization as matrix
from tests.test_authorization import (
    FakeAuthProvider,
    sample_path,
)


PORTAL_ROLES = ("Admin", "Teacher", "Student")
NOW = datetime.now(timezone.utc)
ACTIVE = MaintenanceWindow(
    NOW - timedelta(hours=1), datetime(2099, 12, 10, 14, 0, tzinfo=timezone.utc)
)
END_TEXT = "December 10, 2099, 10:00 PM (Asia/Manila)"
HANDLED = "handler ran"


def allowed_roles(endpoint, method):
    """The role matrix's answer, or none when the write is deferred."""
    if endpoint in DEFERRED_WRITE_ENDPOINTS:
        return frozenset()
    if method in WRITE_METHODS:
        if endpoint in MIXED_WRITE_ENDPOINTS:
            return frozenset()
        return WRITE_ROLES.get(endpoint, READ_ROLES.get(endpoint, frozenset()))
    return READ_ROLES.get(endpoint, frozenset())


def routes():
    for rule in app.url_map.iter_rules():
        for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
            yield rule, method


def is_game(rule):
    return any(
        rule.rule == game or rule.rule.startswith(game + "/")
        for game in PUBLIC_GAME_RULES
    )


class MaintenanceGateTests(unittest.TestCase):
    client_for = matrix.RouteMatrixTests.client_for

    def setUp(self):
        self.window = ACTIVE
        cache = MaintenanceCache(lambda: self.window, ttl=0)
        self.handled = []

        def handler(**kwargs):
            self.handled.append(kwargs)
            return HANDLED

        for patcher in (
            patch.dict(app.extensions, {
                "icare_auth_provider": FakeAuthProvider(),
                "icare_maintenance": cache,
                "icare_security_policy": SecurityPolicyCache(None),
            }),
            patch.dict(app.config, {
                "AUTH_LOGIN_ENABLED": True,
                "APP_ENV": "development",
            }),
            # Every business handler is replaced: a blocked request runs none.
            patch.dict(app.view_functions, {
                name: handler
                for name in app.view_functions
                if name not in {"login", "logout", "static", "frontend_assets"}
            }),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def request(self, client, rule, method):
        return client.open(sample_path(rule), method=method)

    def test_every_portal_route_is_blocked_before_its_handler(self):
        checked = 0
        for rule, method in routes():
            for role in allowed_roles(rule.endpoint, method) & set(PORTAL_ROLES):
                with self.subTest(rule=rule.rule, method=method, role=role):
                    response = self.request(self.client_for(role), rule, method)
                    self.assertEqual(response.status_code, 503)
                    self.assertIn("no-store", response.headers["Cache-Control"])
                    self.assertIn(END_TEXT, response.get_data(as_text=True))
                    checked += 1
        self.assertEqual(self.handled, [])
        self.assertGreater(checked, 30)

    def test_every_public_game_route_is_blocked_for_visitors_and_portals(self):
        games = [(rule, method) for rule, method in routes() if is_game(rule)]
        covered = {rule.rule.split("/")[1] for rule, _ in games}
        self.assertEqual(covered, {game[1:] for game in PUBLIC_GAME_RULES})
        for role in (None, "Student"):
            for rule, method in games:
                with self.subTest(rule=rule.rule, role=role):
                    response = self.request(self.client_for(role), rule, method)
                    self.assertEqual(response.status_code, 503)
        self.assertEqual(self.handled, [])

    def test_super_admin_passes_everywhere(self):
        for rule, method in routes():
            allowed = allowed_roles(rule.endpoint, method)
            if "SuperAdmin" in allowed or is_game(rule):
                with self.subTest(rule=rule.rule, method=method):
                    response = self.request(
                        self.client_for("SuperAdmin"), rule, method
                    )
                    self.assertEqual(response.get_data(as_text=True), HANDLED)

    def test_denials_keep_their_existing_answers(self):
        anonymous = self.client_for()
        self.assertEqual(anonymous.get("/api/admin/students").status_code, 401)
        self.assertEqual(anonymous.get("/admin_dashboard").status_code, 302)
        self.assertEqual(
            self.client_for("Teacher").get("/admin_dashboard").status_code, 403
        )
        deferred = self.client_for("Teacher").post("/save_score")
        self.assertNotIn(END_TEXT, deferred.get_data(as_text=True))
        self.assertEqual(self.handled, [])

    def test_the_privacy_notice_page_and_api_are_the_only_public_exemptions(self):
        for role in (None, "Student"):
            for path in ("/privacy-notice", "/api/public/privacy-notice"):
                with self.subTest(role=role, path=path):
                    response = self.client_for(role).get(path)
                    self.assertEqual(response.get_data(as_text=True), HANDLED)

    def test_login_logout_and_assets_stay_reachable(self):
        client = self.client_for("Teacher")
        self.assertEqual(client.get("/login").status_code, 200)
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(
            self.client_for().get("/static/css/app.css").status_code, 200
        )
        self.assertNotEqual(
            client.get("/frontend-assets/assets/missing.js").status_code, 503
        )
        # Sign-out is refused for a missing CSRF token, not for maintenance.
        self.assertEqual(client.post("/logout").status_code, 400)

    def test_only_an_active_window_blocks(self):
        for window in (
            MaintenanceWindow(),
            MaintenanceWindow(NOW + timedelta(hours=1), NOW + timedelta(hours=2)),
            MaintenanceWindow(NOW - timedelta(hours=2), NOW - timedelta(hours=1)),
        ):
            self.window = window
            for role, path in (("Admin", "/admin_dashboard"), (None, "/animals")):
                with self.subTest(window=window, path=path):
                    response = self.client_for(role).get(path)
                    self.assertEqual(response.get_data(as_text=True), HANDLED)

    def test_the_maintenance_page_is_chosen_by_the_server_at_the_same_url(self):
        for role, signed_in in (("Student", True), (None, False)):
            with self.subTest(role=role):
                response = self.client_for(role).get("/animals?page=none")
                document = response.get_data(as_text=True)
                data = re.search(
                    r'<script id="icare-preview-data" type="application/json">'
                    r"(.*?)</script>",
                    document,
                    re.DOTALL,
                )
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("Location", response.headers)
                self.assertEqual(json.loads(data[1]), {
                    "page": "maintenance",
                    "endsAt": END_TEXT,
                    "signedIn": signed_in,
                })

    def test_apis_answer_with_the_json_error_convention(self):
        response = self.client_for("Admin").get("/api/admin/students")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json(), {
            "error": f"ICARE is under maintenance until {END_TEXT}."
        })


if __name__ == "__main__":
    unittest.main()
