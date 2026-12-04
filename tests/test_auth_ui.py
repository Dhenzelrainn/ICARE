import json
from pathlib import Path
import re
import tempfile
import unittest

from app import app as flask_app


class AuthUiHostTests(unittest.TestCase):
    def setUp(self):
        self.original_values = {
            key: flask_app.config.get(key)
            for key in (
                "APP_ENV",
                "AUTH_LOGIN_ENABLED",
                "FRONTEND_DIST_DIR",
                "VITE_DEV_SERVER_ORIGIN",
            )
        }
        flask_app.config.update(
            APP_ENV="development",
            AUTH_LOGIN_ENABLED=True,
            VITE_DEV_SERVER_ORIGIN="http://127.0.0.1:5173",
        )
        self.client = flask_app.test_client()

    def tearDown(self):
        for key, value in self.original_values.items():
            if value is None:
                flask_app.config.pop(key, None)
            else:
                flask_app.config[key] = value

    def test_login_get_serves_the_react_host_with_login_context(self):
        response = self.client.get("/login")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("<title>iCare Daycare | Login</title>", html)
        self.assertIn('<body class="login-page">', html)
        self.assertIn('<div id="root"></div>', html)
        self.assertIn('name="csrf-token"', html)
        self.assertIn('href="/static/css/login.css"', html)
        self.assertIn("http://127.0.0.1:5173/src/main.jsx", html)
        self.assertIn('id="icare-login-messages"', html)
        self.assertNotIn("<form", html)

        script_sources = next(
            directive.split()[1:]
            for directive in response.headers["Content-Security-Policy"].split(";")
            if directive.strip().startswith("script-src ")
        )
        self.assertIn("http://127.0.0.1:5173", script_sources)
        self.assertNotIn("'unsafe-inline'", script_sources)

    def test_root_alias_serves_the_react_login_host(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn('<body class="login-page">', response.get_data(as_text=True))

    def test_login_flash_messages_are_serialized_as_safe_json(self):
        unsafe_message = '</script><img src=x onerror="alert(1)">'
        with self.client.session_transaction() as stored_session:
            stored_session["_flashes"] = [("error", unsafe_message)]

        response = self.client.get("/login")
        html = response.get_data(as_text=True)
        match = re.search(
            r'<script id="icare-login-messages" type="application/json">'
            r"(.*?)</script>",
            html,
            re.DOTALL,
        )

        self.assertIsNotNone(match)
        self.assertEqual(json.loads(match.group(1)), [["error", unsafe_message]])
        self.assertNotIn(unsafe_message, html)

    def test_production_login_host_injects_local_styles_and_safe_messages(self):
        unsafe_message = '</script><script>bad()</script>'
        with tempfile.TemporaryDirectory() as temp_dir:
            dist_dir = Path(temp_dir)
            (dist_dir / "index.html").write_text(
                '<!doctype html><html lang="en"><head><title>Built app</title>'
                '</head><body class="superadmin-portal"><div id="root"></div>'
                '<script type="module" src="/assets/app.js"></script>'
                "</body></html>",
                encoding="utf-8",
            )
            flask_app.config.update(
                APP_ENV="production",
                FRONTEND_DIST_DIR=str(dist_dir),
            )
            with self.client.session_transaction() as stored_session:
                stored_session["_flashes"] = [("error", unsafe_message)]

            response = self.client.get("/login")
            html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("<title>iCare Daycare | Login</title>", html)
        self.assertIn('<body class="login-page">', html)
        self.assertIn('href="/static/css/login.css"', html)
        self.assertIn('name="csrf-token"', html)
        self.assertIn("/assets/app.js", html)
        self.assertNotIn(unsafe_message, html)
        self.assertIn(r"\u003c/script\u003e", html)
        self.assertIn(
            "max-age=31536000",
            response.headers["Strict-Transport-Security"],
        )


if __name__ == "__main__":
    unittest.main()
