import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import app as flask_app
from core.auth import (
    DATABASE_UNAVAILABLE_BODY,
    DEFERRED_WRITE_ENDPOINTS,
    MIXED_WRITE_ENDPOINTS,
    PUBLIC_ENDPOINTS,
    PUBLIC_GAME_RULES,
    READ_ROLES,
    WRITE_ROLES,
    AuthenticatedUser,
    AuthenticationResult,
    SessionTokens,
)


DAYCARE_A = "d4e4eb50-314f-45fc-a23c-c6b1b1a2bf0a"
DAYCARE_B = "9f1c2d3e-4b5a-6c7d-8e9f-0a1b2c3d4e5f"
ACCESS_TOKEN = "authorization-test-access-token"
REFRESH_TOKEN = "authorization-test-refresh-token"

ROLE_IDENTITIES = {
    "SuperAdmin": AuthenticatedUser(
        id="11111111-1111-4111-8111-111111111111",
        username="root.owner",
        role="SuperAdmin",
        daycare_id=None,
    ),
    "Admin": AuthenticatedUser(
        id="22222222-2222-4222-8222-222222222222",
        username="admin.one",
        role="Admin",
        daycare_id=DAYCARE_A,
    ),
    "Teacher": AuthenticatedUser(
        id="33333333-3333-4333-8333-333333333333",
        username="teacher.one",
        role="Teacher",
        daycare_id=DAYCARE_A,
    ),
    "Student": AuthenticatedUser(
        id="44444444-4444-4444-8444-444444444444",
        username="student.one",
        role="Student",
        daycare_id=DAYCARE_A,
    ),
}
ALL_ROLES = tuple(ROLE_IDENTITIES)


class FakeAuthProvider:
    def validate_session(self, access_token, refresh_token, user_id):
        for identity in ROLE_IDENTITIES.values():
            if identity.id == user_id:
                return AuthenticationResult(
                    user=identity,
                    tokens=SessionTokens(ACCESS_TOKEN, REFRESH_TOKEN, 4_102_444_800),
                )
        raise AssertionError(f"unknown user id {user_id}")

    def authenticate_credentials(self, username, password):
        raise AssertionError("login is not used by the authorization matrix")

    def sign_out(self, access_token, refresh_token):
        pass


def is_api(rule):
    return str(rule).startswith("/api/") or str(rule).startswith("/superadmin/api/")


def sample_path(rule):
    path = str(rule)
    path = re.sub(r"<int:[^>]+>", "1", path)
    path = re.sub(r"<uuid:[^>]+>", "11111111-1111-4111-8111-111111111111", path)
    path = re.sub(
        r"<string:id>",
        "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        path,
    )
    path = re.sub(r"<string:[^>]+>", "2026-01-01", path)
    path = re.sub(r"<path:[^>]+>", "example", path)
    path = re.sub(r"<[^>]+>", "1", path)
    return path


def write_method(rule):
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        if method in rule.methods:
            return method
    return "GET"


def read_rules():
    for rule in flask_app.url_map.iter_rules():
        if rule.endpoint in READ_ROLES:
            yield rule


def classified_endpoints():
    return (
        set(READ_ROLES)
        | set(WRITE_ROLES)
        | set(DEFERRED_WRITE_ENDPOINTS)
        | set(PUBLIC_ENDPOINTS)
    )


class AuthorizationPolicyTests(unittest.TestCase):
    def test_superadmin_message_routes_are_exact_and_role_scoped(self):
        expected_routes = {
            (
                "/super_admin/messages",
                "superadmin_messages_page",
                frozenset({"GET"}),
            ),
            (
                "/api/superadmin/messages/recipients",
                "superadmin_messages_recipients_api",
                frozenset({"GET"}),
            ),
            (
                "/api/superadmin/messages/conversations",
                "superadmin_messages_conversations_api",
                frozenset({"GET"}),
            ),
            (
                "/api/superadmin/messages/conversations/search",
                "superadmin_messages_conversation_search_api",
                frozenset({"GET"}),
            ),
            (
                "/api/superadmin/messages/events",
                "superadmin_messages_events_api",
                frozenset({"GET"}),
            ),
            (
                "/api/superadmin/messages/conversations/<uuid:conversation_id>/messages",
                "superadmin_messages_history_api",
                frozenset({"GET"}),
            ),
            (
                "/api/superadmin/messages/conversations",
                "superadmin_messages_create_api",
                frozenset({"POST"}),
            ),
            (
                "/api/superadmin/messages/conversations/<uuid:conversation_id>/messages",
                "superadmin_messages_send_api",
                frozenset({"POST"}),
            ),
            (
                "/api/superadmin/messages/conversations/<uuid:conversation_id>/archive",
                "superadmin_messages_archive_api",
                frozenset({"POST"}),
            ),
            (
                "/api/superadmin/messages/conversations/<uuid:conversation_id>/unarchive",
                "superadmin_messages_unarchive_api",
                frozenset({"POST"}),
            ),
        }
        actual_routes = {
            (
                str(rule),
                rule.endpoint,
                frozenset(rule.methods - {"HEAD", "OPTIONS"}),
            )
            for rule in flask_app.url_map.iter_rules()
            if str(rule) == "/super_admin/messages"
            or str(rule).startswith("/api/superadmin/messages")
        }

        self.assertEqual(actual_routes, expected_routes)
        for endpoint in (
            "superadmin_messages_page",
            "superadmin_messages_recipients_api",
            "superadmin_messages_conversations_api",
            "superadmin_messages_conversation_search_api",
            "superadmin_messages_events_api",
            "superadmin_messages_history_api",
        ):
            self.assertEqual(READ_ROLES[endpoint], frozenset({"SuperAdmin"}))
        for endpoint in (
            "superadmin_messages_create_api",
            "superadmin_messages_send_api",
            "superadmin_messages_archive_api",
            "superadmin_messages_unarchive_api",
        ):
            self.assertEqual(WRITE_ROLES[endpoint], frozenset({"SuperAdmin"}))

    def test_every_route_is_classified_exactly_once(self):
        classified = classified_endpoints()
        for rule in flask_app.url_map.iter_rules():
            with self.subTest(endpoint=rule.endpoint):
                if rule.endpoint == "static":
                    self.assertIn(rule.endpoint, PUBLIC_ENDPOINTS)
                    continue
                if any(
                    str(rule) == game or str(rule).startswith(game + "/")
                    for game in PUBLIC_GAME_RULES
                ):
                    self.assertNotIn(rule.endpoint, classified)
                    continue
                self.assertIn(rule.endpoint, classified)

        self.assertFalse(set(READ_ROLES) & set(DEFERRED_WRITE_ENDPOINTS))
        self.assertTrue(set(WRITE_ROLES).isdisjoint(
            set(READ_ROLES) | set(DEFERRED_WRITE_ENDPOINTS) | set(PUBLIC_ENDPOINTS)
        ))
        self.assertFalse(set(READ_ROLES) & set(PUBLIC_ENDPOINTS))
        self.assertFalse(set(DEFERRED_WRITE_ENDPOINTS) & set(PUBLIC_ENDPOINTS))
        self.assertTrue(set(MIXED_WRITE_ENDPOINTS) <= set(READ_ROLES))

    def test_read_roles_only_use_known_roles(self):
        for endpoint, roles in READ_ROLES.items():
            with self.subTest(endpoint=endpoint):
                self.assertTrue(roles)
                self.assertTrue(set(roles) <= set(ALL_ROLES))
        self.assertEqual(
            READ_ROLES["super_admin_admin_registration"],
            frozenset({"SuperAdmin"}),
        )

    def test_games_activities_catalog_is_registered_as_an_exact_superadmin_get(self):
        catalog_routes = [
            rule
            for rule in flask_app.url_map.iter_rules()
            if str(rule) == "/super_admin/games-activities"
        ]

        self.assertEqual(len(catalog_routes), 1)
        self.assertEqual(catalog_routes[0].endpoint, "superadmin_games_activities")
        self.assertEqual(
            catalog_routes[0].methods - {"HEAD", "OPTIONS"},
            {"GET"},
        )
        self.assertEqual(
            READ_ROLES["superadmin_games_activities"],
            frozenset({"SuperAdmin"}),
        )

    def test_superadmin_settings_route_is_an_exact_superadmin_get(self):
        settings_routes = [
            rule
            for rule in flask_app.url_map.iter_rules()
            if str(rule) == "/super_admin/settings"
        ]

        self.assertEqual(len(settings_routes), 1)
        self.assertEqual(settings_routes[0].endpoint, "superadmin_settings_page")
        self.assertEqual(
            settings_routes[0].methods - {"HEAD", "OPTIONS"},
            {"GET"},
        )
        self.assertEqual(
            READ_ROLES["superadmin_settings_page"],
            frozenset({"SuperAdmin"}),
        )

    def test_admin_json_read_endpoints_are_admin_only(self):
        for endpoint in (
            "admin_profile_api",
            "admin_students_api",
            "admin_student_api",
        ):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(
                    READ_ROLES[endpoint],
                    frozenset({"Admin"}),
                )


class RouteMatrixTests(unittest.TestCase):
    def setUp(self):
        self.original_auth_enabled = flask_app.config.get("AUTH_LOGIN_ENABLED", False)
        self.original_provider = flask_app.extensions.get("icare_auth_provider")
        self.original_message_store = flask_app.extensions.get(
            "icare_superadmin_message_store"
        )
        self.original_settings_audit_store = flask_app.extensions.get(
            "icare_settings_audit_store"
        )
        self.original_notification_preference_store = flask_app.extensions.get(
            "icare_superadmin_notification_preference_store"
        )
        self.original_notifications_store = flask_app.extensions.get(
            "icare_superadmin_notifications_store"
        )
        self.original_app_env = flask_app.config.get("APP_ENV")
        flask_app.config["APP_ENV"] = "development"
        flask_app.config["AUTH_LOGIN_ENABLED"] = True
        flask_app.extensions["icare_auth_provider"] = FakeAuthProvider()
        flask_app.extensions.pop("icare_superadmin_message_store", None)
        flask_app.extensions.pop("icare_settings_audit_store", None)
        flask_app.extensions.pop(
            "icare_superadmin_notification_preference_store",
            None,
        )
        flask_app.extensions.pop("icare_superadmin_notifications_store", None)
        security_store = patch.dict(
            flask_app.extensions,
            {"icare_security_policy_store": None, "icare_maintenance_store": None, "icare_privacy_notice_store": None, "icare_superadmin_account_store": None},
        )
        security_store.start()
        self.addCleanup(security_store.stop)

    def tearDown(self):
        flask_app.config["AUTH_LOGIN_ENABLED"] = self.original_auth_enabled
        if self.original_app_env is None:
            flask_app.config.pop("APP_ENV", None)
        else:
            flask_app.config["APP_ENV"] = self.original_app_env
        if self.original_provider is None:
            flask_app.extensions.pop("icare_auth_provider", None)
        else:
            flask_app.extensions["icare_auth_provider"] = self.original_provider
        if self.original_message_store is None:
            flask_app.extensions.pop("icare_superadmin_message_store", None)
        else:
            flask_app.extensions["icare_superadmin_message_store"] = (
                self.original_message_store
            )
        if self.original_settings_audit_store is None:
            flask_app.extensions.pop("icare_settings_audit_store", None)
        else:
            flask_app.extensions["icare_settings_audit_store"] = (
                self.original_settings_audit_store
            )
        if self.original_notification_preference_store is None:
            flask_app.extensions.pop(
                "icare_superadmin_notification_preference_store",
                None,
            )
        else:
            flask_app.extensions["icare_superadmin_notification_preference_store"] = (
                self.original_notification_preference_store
            )
        if self.original_notifications_store is None:
            flask_app.extensions.pop("icare_superadmin_notifications_store", None)
        else:
            flask_app.extensions["icare_superadmin_notifications_store"] = (
                self.original_notifications_store
            )

    def client_for(self, role=None):
        client = flask_app.test_client()
        if role is not None:
            identity = ROLE_IDENTITIES[role]
            with client.session_transaction() as sess:
                sess["_user_id"] = identity.id
                sess["access_token"] = ACCESS_TOKEN
                sess["refresh_token"] = REFRESH_TOKEN
                sess["username"] = identity.username
                sess["role"] = identity.role
                sess["daycare_id"] = identity.daycare_id
        return client

    def test_anonymous_requests_cannot_read_role_pages(self):
        for rule in read_rules():
            with self.subTest(endpoint=rule.endpoint):
                response = self.client_for().get(sample_path(rule))
                if is_api(rule):
                    self.assertEqual(response.status_code, 401)
                else:
                    self.assertEqual(response.status_code, 302)
                    self.assertIn("/login", response.headers["Location"])

    def test_wrong_roles_are_denied(self):
        for rule in read_rules():
            allowed = READ_ROLES[rule.endpoint]
            for role in ALL_ROLES:
                if role in allowed:
                    continue
                with self.subTest(endpoint=rule.endpoint, role=role):
                    response = self.client_for(role).get(sample_path(rule))
                    self.assertEqual(response.status_code, 403)

    def test_allowed_roles_reach_the_handler(self):
        for rule in read_rules():
            for role in READ_ROLES[rule.endpoint]:
                with self.subTest(endpoint=rule.endpoint, role=role):
                    response = self.client_for(role).get(sample_path(rule))
                    allowed_statuses = (200, 404, 503) if (
                        rule.endpoint in {
                            "announcement_attachment_api",
                            "superadmin_activity_details_api",
                        }
                    ) else (200, 503)
                    if rule.endpoint == "superadmin_messages_conversations_api":
                        allowed_statuses = (400, 503)
                    # The database rejects this fixture Admin, who has no profile row.
                    if rule.endpoint.startswith("admin_enrollment_"):
                        allowed_statuses = (200, 403, 404, 503)
                    # Same for the fixture Super Admin on this endpoint.
                    if rule.endpoint == "superadmin_help_feedback_retention_api":
                        allowed_statuses = (200, 403, 503)
                    self.assertIn(response.status_code, allowed_statuses)

    def test_admin_react_pages_csp_allows_the_configured_vite_origin(self):
        paths = (
            "/admin_dashboard",
            "/admin_activities",
            "/admin/profile",
            "/admin_students",
            "/admin_students_accounts",
            "/admin_enrollment",
            "/admin/view_enrollment/7",
            "/admin/reports",
            "/admin_teachers",
            "/admin/archived_teachers",
            "/view_teacher/7",
            "/view_admin_student/11111111-1111-4111-8111-111111111111",
            "/view_student/11111111-1111-4111-8111-111111111111",
        )

        for path in paths:
            with self.subTest(path=path):
                response = self.client_for("Admin").get(path)
                script_sources = next(
                    directive.strip().split()[1:]
                    for directive in response.headers[
                        "Content-Security-Policy"
                    ].split(";")
                    if directive.strip().startswith("script-src ")
                )

                self.assertIn(
                    flask_app.config["VITE_DEV_SERVER_ORIGIN"],
                    script_sources,
                )
                self.assertNotIn("'unsafe-inline'", script_sources)
                self.assertNotIn("https://cdn.jsdelivr.net", script_sources)

    def test_jinja_teacher_preview_override_keeps_the_legacy_csp(self):
        with patch.dict(
            flask_app.view_functions,
            {"admin_teachers": lambda: ("Jinja fixture preview", 200)},
        ):
            response = self.client_for("Admin").get("/admin_teachers")

        style_sources = next(
            directive.strip().split()[1:]
            for directive in response.headers["Content-Security-Policy"].split(";")
            if directive.strip().startswith("style-src ")
        )
        self.assertIn("https://cdn.jsdelivr.net", style_sources)

    def test_approved_admin_pages_render_exact_react_hosts(self):
        pages = (
            ("/admin_dashboard", "Admin Dashboard | iCare", 503),
            ("/admin_activities", "Activity History | iCare", 200),
            ("/admin/profile", "My profile | Admin | iCare", 200),
            ("/admin_students", "Students | Admin | iCare", 200),
            (
                "/admin_students_accounts",
                "Page unavailable | Admin | iCare",
                503,
            ),
            ("/admin_enrollment", "Enrollment | Admin | iCare", 200),
            (
                "/admin/view_enrollment/7",
                "Page unavailable | Admin | iCare",
                503,
            ),
            (
                "/admin/reports",
                "Page unavailable | Admin | iCare",
                503,
            ),
            ("/admin_teachers", "Teachers | Admin | iCare", 200),
            (
                "/admin/archived_teachers",
                "Archived Teachers | Admin | iCare",
                200,
            ),
            ("/view_teacher/7", "Teacher Profile | Admin | iCare", 200),
            (
                "/view_admin_student/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                "Student details | Admin | iCare",
                200,
            ),
            (
                "/view_student/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                "Student details | Admin | iCare",
                200,
            ),
        )

        for path, title, status in pages:
            with self.subTest(path=path):
                response = self.client_for("Admin").get(path)
                html = response.get_data(as_text=True)

                self.assertEqual(response.status_code, status)
                self.assertIn("<div id=\"root\"></div>", html)
                self.assertIn(f"<title>{title}</title>", html)
                self.assertRegex(
                    html,
                    r'<body class="[^"]*\badmin-portal\b[^"]*">',
                )
                self.assertRegex(
                    html,
                    r'<body class="[^"]*\brole-shell\b[^"]*">',
                )
                if path in (
                    "/admin_teachers",
                    "/admin/archived_teachers",
                ):
                    self.assertNotIn('id="icare-preview-data"', html)
                    self.assertNotIn("Ana Santos", html)
                    self.assertNotIn("Luis Rivera", html)
                    self.assertNotIn("fixture-only-secret", html)

        superadmin = self.client_for("SuperAdmin").get("/super_admin/dashboard")
        self.assertRegex(
            superadmin.get_data(as_text=True),
            r'<body class="[^"]*\bsuperadmin-portal\b[^"]*">',
        )
        self.assertRegex(
            superadmin.get_data(as_text=True),
            r'<body class="[^"]*\brole-shell\b[^"]*">',
        )

        for path in (
            "/admin_dashboard/extra",
            "/admin_activities/",
            "/admin/profile/extra",
            "/admin_students/extra",
            "/admin_students_accounts/",
            "/admin_enrollment/",
            "/admin/view_enrollment/not-an-int",
            "/admin/view_enrollment/7/",
            "/admin/view_enrollment/7/extra",
            "/admin/reports/",
            "/admin_teachers/",
            "/admin_teachers/extra",
            "/admin/archived_teachers/",
            "/admin/archived_teachers/extra",
            "/view_teacher/not-an-int",
            "/view_teacher/7/extra",
            "/view_admin_student/not-a-uuid",
            "/view_admin_student/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/extra",
            "/view_student/not-a-uuid",
        ):
            with self.subTest(unapproved_path=path):
                response = self.client_for("Admin").get(path)
                self.assertEqual(response.status_code, 404)

        for path in (
            "/admin_teachers",
            "/admin/archived_teachers",
            "/view_teacher/7",
        ):
            with self.subTest(write_method="POST", path=path):
                response = self.client_for("Admin").post(path)
                self.assertEqual(response.status_code, 405)

        api_response = self.client_for("Admin").get("/api/admin/students")
        self.assertEqual(api_response.status_code, 503)
        self.assertTrue(api_response.is_json)
        self.assertNotIn(b'<div id="root"></div>', api_response.data)

        for path, method in (
            ("/save_teacher", "POST"),
            ("/edit_teacher/7", "POST"),
            ("/archive_teacher/7", "GET"),
            ("/delete_teacher/7", "GET"),
            ("/restore_teacher/7", "GET"),
            ("/delete_teacher_permanent/7", "GET"),
        ):
            with self.subTest(write_path=path, method=method):
                response = self.client_for("Admin").open(path, method=method)
                self.assertEqual(response.status_code, 503)

    def test_production_host_injects_admin_and_superadmin_body_classes(self):
        original_app_env = flask_app.config.get("APP_ENV")
        original_dist_dir = flask_app.config.get("FRONTEND_DIST_DIR")

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                Path(temp_dir, "index.html").write_text(
                    '<!doctype html><html lang="en"><head><title>Built app</title>'
                    '</head><body class="superadmin-portal"><div id="root"></div>'
                    '</body></html>',
                    encoding="utf-8",
                )
                flask_app.config.update(
                    APP_ENV="production",
                    FRONTEND_DIST_DIR=temp_dir,
                )

                dashboard = self.client_for("Admin").get("/admin_dashboard")
                admin = self.client_for("Admin").get("/admin_students")
                unavailable_admin_pages = tuple(
                    self.client_for("Admin").get(path)
                    for path in (
                        "/admin_students_accounts",
                        "/admin/view_enrollment/7",
                        "/admin/reports",
                    )
                )
                teacher_pages = tuple(
                    self.client_for("Admin").get(path)
                    for path in (
                        "/admin_teachers",
                        "/admin/archived_teachers",
                        "/view_teacher/7",
                    )
                )
                superadmin = self.client_for("SuperAdmin").get(
                    "/super_admin/dashboard"
                )

            self.assertEqual(dashboard.status_code, 503)
            self.assertIn(
                '<body class="admin-portal role-shell">',
                dashboard.get_data(as_text=True),
            )
            self.assertEqual(admin.status_code, 200)
            self.assertIn(
                '<body class="admin-portal role-shell">',
                admin.get_data(as_text=True),
            )
            for response in unavailable_admin_pages:
                self.assertEqual(response.status_code, 503)
                self.assertIn(b'<div id="root"></div>', response.data)
                self.assertIn(
                    b'<body class="admin-portal role-shell">',
                    response.data,
                )
            for response in teacher_pages:
                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    '<body class="admin-portal role-shell">',
                    response.get_data(as_text=True),
                )
            self.assertEqual(superadmin.status_code, 200)
            self.assertIn(
                '<body class="superadmin-portal role-shell">',
                superadmin.get_data(as_text=True),
            )
        finally:
            if original_app_env is None:
                flask_app.config.pop("APP_ENV", None)
            else:
                flask_app.config["APP_ENV"] = original_app_env
            if original_dist_dir is None:
                flask_app.config.pop("FRONTEND_DIST_DIR", None)
            else:
                flask_app.config["FRONTEND_DIST_DIR"] = original_dist_dir

    def test_approved_student_pages_render_the_react_host_without_a_fallback(self):
        pages = (
            ("/super_admin/students", "Students | Super Admin | iCare"),
            (
                "/superadmin/students/archived",
                "Archived Students | Super Admin | iCare",
            ),
            (
                "/superadmin/students/1",
                "Student information | Super Admin | iCare",
            ),
        )

        for path, title in pages:
            with self.subTest(path=path):
                response = self.client_for("SuperAdmin").get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b'<div id="root"></div>', response.data)
                self.assertIn(title.encode(), response.data)

        for path in (
            "/super_admin/students/1",
            "/superadmin/students/not-an-id",
            "/superadmin/students/1/extra",
        ):
            with self.subTest(unapproved_path=path):
                response = self.client_for("SuperAdmin").get(path)
                self.assertEqual(response.status_code, 404)

    def test_approved_admin_record_pages_render_react_host_without_fallback(self):
        pages = (
            (
                "/superadmin/archived_admins",
                "Archived Admins | Super Admin | iCare",
            ),
            (
                "/superadmin/view_admin/1",
                "Admin information | Super Admin | iCare",
            ),
        )

        for path, title in pages:
            with self.subTest(path=path):
                response = self.client_for("SuperAdmin").get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b'<div id="root"></div>', response.data)
                self.assertIn(title.encode(), response.data)

        for path in (
            "/superadmin/archived_admins/",
            "/superadmin/archived_admins/extra",
            "/superadmin/view_admin/not-an-id",
            "/superadmin/view_admin/1/extra",
        ):
            with self.subTest(unapproved_path=path):
                response = self.client_for("SuperAdmin").get(path)
                self.assertEqual(response.status_code, 404)

    def test_approved_gamified_page_renders_react_host_without_fallback(self):
        response = self.client_for("SuperAdmin").get("/super_admin/gamified")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', response.data)
        self.assertIn(b"<title>Activity Records | Super Admin | iCare</title>", response.data)

        for path in (
            "/super_admin/gamified/",
            "/super_admin/gamified/extra",
            "/super_admin/Gamified",
        ):
            with self.subTest(unapproved_path=path):
                response = self.client_for("SuperAdmin").get(path)
                self.assertEqual(response.status_code, 404)

        anonymous = self.client_for().get("/super_admin/gamified")
        admin = self.client_for("Admin").get("/super_admin/gamified")
        self.assertEqual(anonymous.status_code, 302)
        self.assertEqual(admin.status_code, 403)
        write = self.client_for("SuperAdmin").post(
            "/super_admin/gamified/1/update",
            data={},
        )
        self.assertEqual(write.status_code, 503)
        self.assertEqual(
            write.get_data(as_text=True),
            DATABASE_UNAVAILABLE_BODY,
        )

    def test_games_activities_catalog_is_protected_and_has_no_path_fallback(self):
        response = self.client_for("SuperAdmin").get(
            "/super_admin/games-activities"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', response.data)
        self.assertIn(
            b"<title>Games &amp; Activities | Super Admin | iCare</title>",
            response.data,
        )

        for path in (
            "/super_admin/games-activities/",
            "/super_admin/games-activities/extra",
            "/super_admin/Games-Activities",
        ):
            with self.subTest(unapproved_path=path):
                self.assertEqual(
                    self.client_for("SuperAdmin").get(path).status_code,
                    404,
                )

        self.assertEqual(
            self.client_for().get("/super_admin/games-activities").status_code,
            302,
        )
        for role in ("Admin", "Teacher", "Student"):
            with self.subTest(role=role):
                self.assertEqual(
                    self.client_for(role)
                    .get("/super_admin/games-activities")
                    .status_code,
                    403,
                )
        self.assertEqual(
            self.client_for("SuperAdmin")
            .post("/super_admin/games-activities")
            .status_code,
            405,
        )

    def test_settings_page_is_protected_and_has_no_path_fallback(self):
        response = self.client_for("SuperAdmin").get("/super_admin/settings")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<div id="root"></div>', response.data)
        self.assertIn(
            b"<title>Settings | Super Admin | iCare</title>",
            response.data,
        )

        for path in (
            "/super_admin/settings/",
            "/super_admin/settings/extra",
            "/super_admin/Settings",
        ):
            with self.subTest(unapproved_path=path):
                self.assertEqual(
                    self.client_for("SuperAdmin").get(path).status_code,
                    404,
                )

        self.assertEqual(
            self.client_for().get("/super_admin/settings").status_code,
            302,
        )
        for role in ("Admin", "Teacher", "Student"):
            with self.subTest(role=role):
                self.assertEqual(
                    self.client_for(role)
                    .get("/super_admin/settings")
                    .status_code,
                    403,
                )
        self.assertEqual(
            self.client_for("SuperAdmin")
            .post("/super_admin/settings")
            .status_code,
            405,
        )

    def test_superadmin_does_not_receive_cross_role_route_access(self):
        superadmin_endpoints = {
            endpoint
            for endpoint in READ_ROLES
            if endpoint.startswith("super_admin")
            or endpoint.startswith("superadmin")
            or endpoint in {"api_barangays", "api_students"}
        }
        shared_role_endpoints = {
            "announcements_api",
            "announcements_page",
            "announcement_attachment_api",
            "announcement_unread_count_api",
            "help_feedback_page",
            "help_feedback_reports_api",
        }

        for rule in read_rules():
            with self.subTest(endpoint=rule.endpoint):
                if rule.endpoint in superadmin_endpoints:
                    continue
                if rule.endpoint in shared_role_endpoints:
                    self.assertEqual(
                        READ_ROLES[rule.endpoint],
                        frozenset({"SuperAdmin", "Admin", "Teacher", "Student"}),
                    )
                    continue
                self.assertNotIn("SuperAdmin", READ_ROLES[rule.endpoint])

    def test_deferred_writes_are_unavailable_to_anonymous_and_every_role(self):
        for rule in flask_app.url_map.iter_rules():
            if rule.endpoint not in DEFERRED_WRITE_ENDPOINTS:
                continue
            method = write_method(rule)
            for role in (None,) + ALL_ROLES:
                with self.subTest(endpoint=rule.endpoint, role=role):
                    client = self.client_for(role)
                    response = client.open(
                        sample_path(rule), method=method, data={}
                    )
                    self.assertEqual(response.status_code, 503)

    def test_mixed_endpoints_guard_reads_and_defer_writes(self):
        for rule in flask_app.url_map.iter_rules():
            if rule.endpoint not in MIXED_WRITE_ENDPOINTS:
                continue
            allowed = READ_ROLES[rule.endpoint]
            with self.subTest(endpoint=rule.endpoint):
                anonymous = self.client_for().get(sample_path(rule))
                self.assertIn(anonymous.status_code, (302, 401))
                for role in ALL_ROLES:
                    client = self.client_for(role)
                    read = client.get(sample_path(rule))
                    if role in allowed:
                        self.assertIn(read.status_code, (200, 503))
                    else:
                        self.assertEqual(read.status_code, 403)
                    write = client.post(sample_path(rule), data={})
                    self.assertEqual(write.status_code, 503)

    def test_a_session_role_without_a_trusted_identity_grants_nothing(self):
        client = flask_app.test_client()
        with client.session_transaction() as sess:
            sess["role"] = "SuperAdmin"
            sess["user_id"] = "legacy-browser-supplied-id"

        for path in ("/super_admin/dashboard", "/admin_dashboard", "/teacherdashboard", "/Dashboard"):
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login", response.headers["Location"])

    def test_game_pages_stay_public(self):
        for rule in flask_app.url_map.iter_rules():
            if not any(
                str(rule) == game or str(rule).startswith(game + "/")
                for game in PUBLIC_GAME_RULES
            ):
                continue
            with self.subTest(rule=str(rule)):
                response = self.client_for().get(sample_path(rule), follow_redirects=True)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(any(
                    response.request.path == game
                    or response.request.path.startswith(game + "/")
                    for game in PUBLIC_GAME_RULES
                ))


if __name__ == "__main__":
    unittest.main()
