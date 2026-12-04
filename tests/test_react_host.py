from pathlib import Path
import tempfile
import unittest

from app import app as flask_app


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


if __name__ == "__main__":
    unittest.main()
