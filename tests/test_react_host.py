import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from app import _react_page_response, app as flask_app


class ReactAssetRouteTests(unittest.TestCase):
    def setUp(self):
        self.original_dist = flask_app.config.get("FRONTEND_DIST_DIR")
        self.temp_dir = tempfile.TemporaryDirectory()
        self.dist_dir = Path(self.temp_dir.name) / "dist"
        (self.dist_dir / "assets").mkdir(parents=True)
        (self.dist_dir / "src").mkdir()
        (self.dist_dir / "assets" / "app.js").write_text(
            "export const ready = true;", encoding="utf-8"
        )
        (self.dist_dir / "index.html").write_text(
            "<main>protected document</main>", encoding="utf-8"
        )
        (self.dist_dir / "src" / "main.jsx").write_text(
            "source file", encoding="utf-8"
        )
        flask_app.config["FRONTEND_DIST_DIR"] = str(self.dist_dir)
        self.client = flask_app.test_client()

    def tearDown(self):
        if self.original_dist is None:
            flask_app.config.pop("FRONTEND_DIST_DIR", None)
        else:
            flask_app.config["FRONTEND_DIST_DIR"] = self.original_dist
        self.temp_dir.cleanup()

    def test_built_asset_route_is_public_and_serves_only_asset_directory(self):
        response = self.client.get("/frontend-assets/assets/app.js")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"export const ready = true;")
        response.close()

    def test_built_asset_route_does_not_serve_html_source_or_traversal_paths(self):
        for path in (
            "/frontend-assets/index.html",
            "/frontend-assets/assets/main.jsx",
            "/frontend-assets/assets/../index.html",
            "/frontend-assets/assets/%2e%2e/index.html",
            "/frontend-assets/assets/%2e%2e/src/main.jsx",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 404)

    def test_production_page_hands_escaped_page_data_to_react(self):
        (self.dist_dir / "index.html").write_text(
            "<html><head><title>x</title></head><body><div></div></body></html>",
            encoding="utf-8",
        )
        data = {"page": "teacher-students", "name": "</script><b>"}
        with patch.dict(flask_app.config, {"APP_ENV": "production"}):
            with flask_app.test_request_context("/teacher/students"):
                document, status, _ = _react_page_response("T", page_data=data)

        self.assertEqual(status, 200)
        self.assertNotIn("</script><b>", document)
        payload = re.search(
            r'<script id="icare-preview-data" type="application/json">(.*?)</script></body>',
            document,
        )
        self.assertEqual(json.loads(payload[1]), data)


if __name__ == "__main__":
    unittest.main()
