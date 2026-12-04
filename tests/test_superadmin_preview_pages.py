import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.auth import DATABASE_UNAVAILABLE_BODY
from app import app as flask_app
import ui_preview
from ui_preview import configure_fixture_preview


ADMIN_RECORD_FIELDS = {
    "id",
    "first_name",
    "middle_name",
    "surname",
    "username",
    "created_at",
    "birth_date",
    "age",
    "gender",
    "mobile",
    "email",
    "barangay",
    "street",
}
GAMIFIED_ACTIVITY_FIELDS = {
    "id",
    "student_id",
    "activity_name",
    "progress",
    "score",
}


class SuperAdminAdminPreviewTests(unittest.TestCase):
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

    def superadmin_client(self):
        client = flask_app.test_client()
        response = client.get("/login?preview_role=SuperAdmin")
        self.assertEqual(response.status_code, 302)
        return client

    def preview_payload(self, response):
        html = response.get_data(as_text=True)
        match = re.search(
            r'<script id="icare-preview-data" type="application/json">'
            r"(.*?)</script>",
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        return json.loads(match.group(1)), html

    def test_admin_record_pages_receive_only_safe_local_fixture_fields(self):
        client = self.superadmin_client()
        pages = (
            (
                "/superadmin/archived_admins",
                "Archived Admins | Super Admin | iCare",
            ),
            (
                "/superadmin/view_admin/42",
                "Admin information | Super Admin | iCare",
            ),
        )

        for path, title in pages:
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    f"<title>{title}</title>",
                    response.get_data(as_text=True),
                )

                preview_data, html = self.preview_payload(response)
                self.assertEqual(preview_data["page"], "superadmin-admins")
                self.assertEqual(preview_data["admins"], [])
                self.assertEqual(len(preview_data["archivedAdmins"]), 1)
                record = preview_data["archivedAdmins"][0]
                self.assertEqual(set(record), ADMIN_RECORD_FIELDS)
                self.assertEqual(record["id"], 42)
                self.assertEqual(record["username"], "mia.santos")
                self.assertEqual(record["first_name"], "Mia")
                self.assertEqual(record["surname"], "Santos")
                self.assertNotIn("plain_password", preview_data)
                self.assertNotIn("fixture-only-secret", html)

    def test_original_admin_record_handlers_do_not_embed_preview_fixtures(self):
        client = self.superadmin_client()
        preview_handlers = {
            endpoint: flask_app.view_functions[endpoint]
            for endpoint in (
                "superadmin_archived_admins",
                "superadmin_view_admin",
            )
        }
        try:
            for endpoint in preview_handlers:
                flask_app.view_functions[endpoint] = self.original_view_functions[
                    endpoint
                ]

            for path in (
                "/superadmin/archived_admins",
                "/superadmin/view_admin/42",
            ):
                with self.subTest(path=path):
                    response = client.get(path)
                    html = response.get_data(as_text=True)
                    self.assertEqual(response.status_code, 200)
                    self.assertNotIn('id="icare-preview-data"', html)
                    self.assertNotIn("mia.santos", html)
                    self.assertNotIn("Mia Claire Santos", html)
                    self.assertNotIn("mia.santos@example.test", html)
        finally:
            flask_app.view_functions.update(preview_handlers)

    def test_admin_preview_pages_keep_authorization_and_write_responses(self):
        paths = (
            "/superadmin/archived_admins",
            "/superadmin/view_admin/42",
        )
        anonymous = flask_app.test_client()
        for path in paths:
            with self.subTest(path=path, role="anonymous"):
                self.assertEqual(anonymous.get(path).status_code, 302)

        admin = flask_app.test_client()
        admin.get("/login?preview_role=Admin")
        for path in paths:
            with self.subTest(path=path, role="Admin"):
                self.assertEqual(admin.get(path).status_code, 403)

        superadmin = self.superadmin_client()
        for path in (
            "/superadmin/archive_admin/42",
            "/superadmin/restore_admin/42",
            "/superadmin/delete_admin/42",
        ):
            with self.subTest(path=path, method="POST"):
                response = superadmin.post(path, data={})
                self.assertEqual(response.status_code, 503)
                self.assertEqual(
                    response.get_data(as_text=True),
                    DATABASE_UNAVAILABLE_BODY,
                )

    def test_gamified_page_receives_only_fixed_preview_activity_fields(self):
        response = self.superadmin_client().get("/super_admin/gamified")

        self.assertEqual(response.status_code, 200)
        preview_data, html = self.preview_payload(response)
        self.assertEqual(preview_data["page"], "superadmin-gamified")
        self.assertEqual(len(preview_data["activities"]), 1)
        activity = preview_data["activities"][0]
        self.assertEqual(set(activity), GAMIFIED_ACTIVITY_FIELDS)
        self.assertEqual(activity["id"], 3)
        self.assertEqual(activity["student_id"], 21)
        self.assertEqual(activity["activity_name"], "Shape sorting")
        self.assertEqual(activity["progress"], 75)
        self.assertEqual(activity["score"], 8)
        self.assertNotIn("fixture-only-secret", html)

    def test_gamified_preview_keeps_authorization_and_write_response(self):
        path = "/super_admin/gamified"
        self.assertEqual(flask_app.test_client().get(path).status_code, 302)

        admin = flask_app.test_client()
        admin.get("/login?preview_role=Admin")
        self.assertEqual(admin.get(path).status_code, 403)

        superadmin = self.superadmin_client()
        response = superadmin.post("/super_admin/gamified/3/update", data={})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_data(as_text=True), DATABASE_UNAVAILABLE_BODY)

    def test_production_gamified_host_does_not_embed_preview_fixtures(self):
        original_environment = flask_app.config["APP_ENV"]
        original_dist = flask_app.config.get("FRONTEND_DIST_DIR")
        with tempfile.TemporaryDirectory() as temporary:
            dist_dir = Path(temporary)
            (dist_dir / "index.html").write_text(
                '<!doctype html><html lang="en"><head>'
                "<title>Build title</title></head>"
                '<body><div id="root"></div><script src="/frontend-assets/'
                'assets/app.js"></script></body></html>',
                encoding="utf-8",
            )
            flask_app.config["APP_ENV"] = "production"
            flask_app.config["FRONTEND_DIST_DIR"] = str(dist_dir)
            try:
                response = self.superadmin_client().get("/super_admin/gamified")
            finally:
                flask_app.config["APP_ENV"] = original_environment
                if original_dist is None:
                    flask_app.config.pop("FRONTEND_DIST_DIR", None)
                else:
                    flask_app.config["FRONTEND_DIST_DIR"] = original_dist

        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('id="icare-preview-data"', html)
        self.assertNotIn("Shape sorting", html)
        self.assertNotIn("superadmin-gamified", html)


class PreviewServerBindingTests(unittest.TestCase):
    @patch.object(ui_preview.app, "run")
    def test_fixture_server_binds_to_loopback_only(self, app_run):
        ui_preview.run_preview_server()

        app_run.assert_called_once_with(
            host="127.0.0.1",
            port=8765,
            debug=False,
            use_reloader=False,
        )


if __name__ == "__main__":
    unittest.main()
