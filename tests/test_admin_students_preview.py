import unittest

from app import app as flask_app
from ui_preview import configure_fixture_preview


STUDENT_ID = "00000000-0000-4000-8000-000000000001"
MISSING_STUDENT_ID = "00000000-0000-4000-8000-000000000099"
STUDENT_FIELDS = {"id", "first_name", "last_name", "created_at"}


class AdminStudentPreviewTests(unittest.TestCase):
    def setUp(self):
        self.original_view_functions = flask_app.view_functions.copy()
        self.original_auth_enabled = flask_app.config.get(
            "AUTH_LOGIN_ENABLED", False
        )
        self.original_testing = flask_app.config.get("TESTING", False)
        self.original_provider = flask_app.extensions.get("icare_auth_provider")
        self.original_before_request = {
            key: list(callbacks)
            for key, callbacks in flask_app.before_request_funcs.items()
        }
        configure_fixture_preview()

    def tearDown(self):
        flask_app.view_functions.clear()
        flask_app.view_functions.update(self.original_view_functions)
        flask_app.config["AUTH_LOGIN_ENABLED"] = self.original_auth_enabled
        flask_app.config["TESTING"] = self.original_testing
        if self.original_provider is None:
            flask_app.extensions.pop("icare_auth_provider", None)
        else:
            flask_app.extensions["icare_auth_provider"] = self.original_provider
        flask_app.before_request_funcs.clear()
        flask_app.before_request_funcs.update(self.original_before_request)

    def signed_in_client(self, role):
        client = flask_app.test_client()
        response = client.get(f"/login?preview_role={role}")
        self.assertEqual(response.status_code, 302)
        return client

    def test_admin_student_preview_api_filters_and_returns_only_approved_fields(self):
        client = self.signed_in_client("Admin")

        response = client.get("/api/admin/students?search=%20ava%20")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["search"], "ava")
        self.assertEqual(len(payload["data"]), 1)
        self.assertEqual(set(payload["data"][0]), STUDENT_FIELDS)
        self.assertEqual(payload["data"][0]["id"], STUDENT_ID)

        no_match = client.get("/api/admin/students?search=Noah")
        self.assertEqual(no_match.status_code, 200)
        self.assertEqual(no_match.get_json(), {"data": [], "search": "Noah"})

    def test_admin_student_preview_detail_returns_record_and_safe_not_found(self):
        client = self.signed_in_client("Admin")

        response = client.get(f"/api/admin/students/{STUDENT_ID}")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.get_json()["data"]), STUDENT_FIELDS)
        self.assertEqual(response.get_json()["data"]["id"], STUDENT_ID)

        missing = client.get(f"/api/admin/students/{MISSING_STUDENT_ID}")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(
            missing.get_json(),
            {"error": "Student record not found."},
        )

    def test_preview_student_apis_keep_the_existing_authorization_and_methods(self):
        paths = (
            "/api/admin/students",
            f"/api/admin/students/{STUDENT_ID}",
        )
        anonymous = flask_app.test_client()
        for path in paths:
            with self.subTest(path=path, role="anonymous"):
                response = anonymous.get(path)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(
                    response.get_json(),
                    {"error": "Authentication required."},
                )

        teacher = self.signed_in_client("Teacher")
        for path in paths:
            with self.subTest(path=path, role="Teacher"):
                response = teacher.get(path)
                self.assertEqual(response.status_code, 403)
                self.assertEqual(
                    response.get_json(),
                    {"error": "Unauthorized."},
                )

        admin = self.signed_in_client("Admin")
        for path in paths:
            with self.subTest(path=path, method="POST"):
                self.assertEqual(
                    admin.post(path).status_code,
                    405,
                )

    def test_student_document_routes_remain_admin_only_and_do_not_embed_fixtures(self):
        paths = (
            "/admin_students",
            f"/view_admin_student/{STUDENT_ID}",
            f"/view_student/{STUDENT_ID}",
        )
        anonymous = flask_app.test_client()
        teacher = self.signed_in_client("Teacher")
        admin = self.signed_in_client("Admin")

        for path in paths:
            with self.subTest(path=path, role="anonymous"):
                self.assertEqual(anonymous.get(path).status_code, 302)

            with self.subTest(path=path, role="Teacher"):
                self.assertEqual(teacher.get(path).status_code, 403)

            with self.subTest(path=path, role="Admin"):
                response = admin.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b'<div id="root"></div>', response.data)
                self.assertNotIn(b"Ava Reyes", response.data)

    def test_original_student_apis_do_not_serve_local_preview_records(self):
        client = self.signed_in_client("Admin")
        preview_handlers = {
            endpoint: flask_app.view_functions[endpoint]
            for endpoint in ("admin_students_api", "admin_student_api")
        }
        try:
            for endpoint in preview_handlers:
                flask_app.view_functions[endpoint] = (
                    self.original_view_functions[endpoint]
                )

            responses = (
                client.get("/api/admin/students"),
                client.get(f"/api/admin/students/{STUDENT_ID}"),
            )
            for response in responses:
                with self.subTest(status=response.status_code):
                    self.assertEqual(response.status_code, 503)
                    self.assertNotIn(b"Ava Reyes", response.data)
        finally:
            flask_app.view_functions.update(preview_handlers)
