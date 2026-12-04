from html import unescape
import re
import unittest
from urllib.parse import urljoin
from unittest.mock import patch

from app import app


class LegacyGameRouteTests(unittest.TestCase):
    categories = {
        "animals": "animals",
        "bodyparts": "body",
        "daysmonths": "days",
        "fruitsveg": "fruits",
        "numbers": "numbers",
        "opposites": "opp",
        "weather": "weather",
    }

    def test_all_difficulty_and_round_pages_are_public_and_have_resolvable_links(self):
        client = app.test_client()
        for category, stem in self.categories.items():
            menu_path = f"/{category}"
            paths = [menu_path]
            for difficulty in ("easy", "medium", "hard", "extreme"):
                prefix = f"{menu_path}/{difficulty}{stem}"
                paths.append(f"{prefix}.html")
                paths.extend(f"{prefix}_r{round_number}.html" for round_number in range(1, 4))

            menu_alias = f"{menu_path}/{category}.html"
            for path in paths:
                with self.subTest(path=path):
                    response = client.get(path)
                    self.assertEqual(response.status_code, 200)
                    document = response.get_data(as_text=True)
                    self.assertIn("<title>", document)
                    base = re.search(r'<base href="([^"]+)">', document)
                    base_path = urljoin(path, unescape(base[1])) if base else path
                    for target in re.findall(r"""["']([a-zA-Z]+(?:_r[1-3])?\.html)["']""", document):
                        destination = urljoin(base_path, target)
                        if destination == menu_alias:
                            self.assertEqual(client.get(destination).location, menu_path)
                        else:
                            self.assertIn(destination, paths, f"Broken game link from {path}")

    def test_unregistered_game_filenames_still_return_not_found(self):
        response = app.test_client().get("/animals/missing.html")
        self.assertEqual(response.status_code, 404)

    def test_all_learning_game_menus_serve_the_react_document(self):
        with patch.dict(app.config, {"APP_ENV": "development"}):
            client = app.test_client()
            for category, stem in {**self.categories, "letters": "letters", "shapes": "shapes"}.items():
                extension = "" if category in {"letters", "shapes"} else ".html"
                paths = [f"/{category}"] + [
                    f"/{category}/{level}{stem}{extension}"
                    for level in ("easy", "medium", "hard", "extreme")
                ]
                for path in paths:
                    with self.subTest(path=path):
                        response = client.get(path)
                        self.assertEqual(response.status_code, 200)
                        self.assertIn(b'id="root"', response.data)
                        self.assertIn(b"/src/main.jsx", response.data)

    def test_migrated_game_rounds_serve_the_react_document(self):
        with patch.dict(app.config, {"APP_ENV": "development"}):
            client = app.test_client()
            for category, stem, suffix in (
                ("shapes", "shapes", ""),
                ("letters", "letters", ""),
                ("animals", "animals", ".html"),
                ("bodyparts", "body", ".html"),
                ("daysmonths", "days", ".html"),
                ("fruitsveg", "fruits", ".html"),
                ("numbers", "numbers", ".html"),
                ("opposites", "opp", ".html"),
                ("weather", "weather", ".html"),
            ):
                for level in ("easy", "medium", "hard", "extreme"):
                    for number in (1, 2, 3):
                        path = f"/{category}/{level}{stem}_r{number}{suffix}"
                        with self.subTest(path=path):
                            response = client.get(path)
                            self.assertEqual(response.status_code, 200)
                            self.assertIn(b'id="root"', response.data)
                            self.assertIn(b"/src/main.jsx", response.data)
