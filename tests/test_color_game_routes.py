import unittest
from unittest.mock import patch

from app import app


class ColorGameRouteTests(unittest.TestCase):
    def test_public_color_menus_serve_the_react_host(self):
        with patch.dict(app.config, {"APP_ENV": "development"}):
            client = app.test_client()
            for path in (
                "/colors",
                "/colors/easycolors",
                "/colors/mediumcolors",
                "/colors/hardcolors",
                "/colors/extremecolors",
            ):
                with self.subTest(path=path):
                    response = client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(b'id="root"', response.data)
                    self.assertIn(b"/src/main.jsx", response.data)

    def test_all_twelve_public_color_rounds_serve_react(self):
        with patch.dict(app.config, {"APP_ENV": "development"}):
            client = app.test_client()
            for prefix in (
                "/colors/easy/",
                "/colors/medium_round",
                "/colors/hard_round",
                "/colors/extreme_round",
            ):
                for number in (1, 2, 3):
                    path = f"{prefix}{number}"
                    with self.subTest(path=path):
                        response = client.get(path)
                        self.assertEqual(response.status_code, 200)
                        self.assertIn(b'id="root"', response.data)
                        self.assertIn(b"/src/main.jsx", response.data)
