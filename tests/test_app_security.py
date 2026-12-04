import unittest

from app import _react_page_response, app as flask_app


class AppSecurityTests(unittest.TestCase):
    def setUp(self):
        self.client = flask_app.test_client()

    def test_session_cookie_configuration_is_secure_and_named(self):
        self.assertEqual(flask_app.config["SESSION_COOKIE_NAME"], "icare_session")
        self.assertTrue(flask_app.config["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(flask_app.config["SESSION_COOKIE_SAMESITE"], "Lax")

    def test_secret_supabase_key_is_not_in_flask_config(self):
        self.assertNotIn("SUPABASE_SECRET_KEY", flask_app.config)

    def test_login_template_does_not_render_a_server_secret(self):
        with flask_app.test_request_context("/login"):
            document = _react_page_response("Login", login_messages=[])
        html = str(document)

        self.assertNotIn("SUPABASE_SECRET_KEY", html)
        self.assertNotIn("sb_secret_", html)

    def test_security_headers_are_set_on_responses(self):
        response = self.client.get("/login")

        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(
            response.headers["Referrer-Policy"],
            "strict-origin-when-cross-origin",
        )
        self.assertIn(
            "default-src 'self'",
            response.headers["Content-Security-Policy"],
        )

    @staticmethod
    def _csp_directives(response):
        directives = {}
        policy = response.headers["Content-Security-Policy"]
        for directive in policy.split(";"):
            name, _, values = directive.strip().partition(" ")
            if name:
                directives[name] = set(values.split())
        return directives

    def test_react_pages_use_only_local_styles_and_fonts(self):
        login_directives = self._csp_directives(self.client.get("/login"))
        superadmin_directives = self._csp_directives(
            self.client.get("/super_admin/dashboard")
        )

        self.assertFalse(
            any(
                "fonts.googleapis.com" in allowed
                or "fonts.gstatic.com" in allowed
                for allowed in login_directives.values()
            )
        )
        self.assertEqual(
            superadmin_directives["style-src"],
            {"'self'", "'unsafe-inline'"},
        )
        self.assertEqual(
            superadmin_directives["font-src"],
            {"'self'", "data:"},
        )
        self.assertFalse(
            any(
                "fonts.googleapis.com" in allowed
                or "fonts.gstatic.com" in allowed
                or "cdn.jsdelivr.net" in allowed
                for allowed in superadmin_directives.values()
            )
        )
        self.assertNotIn(
            "https://fonts.googleapis.com",
            superadmin_directives["script-src"],
        )

    def test_hsts_is_added_only_in_production(self):
        original_environment = flask_app.config["APP_ENV"]
        try:
            flask_app.config["APP_ENV"] = "development"
            development_response = self.client.get("/login")
            self.assertNotIn(
                "Strict-Transport-Security",
                development_response.headers,
            )

            flask_app.config["APP_ENV"] = "production"
            production_response = self.client.get("/login")
            self.assertIn(
                "max-age=31536000",
                production_response.headers["Strict-Transport-Security"],
            )
        finally:
            flask_app.config["APP_ENV"] = original_environment


if __name__ == "__main__":
    unittest.main()
