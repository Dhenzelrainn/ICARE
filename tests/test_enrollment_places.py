import io
import unittest
from unittest.mock import patch

from shared.enrollment import places


class PlacesTests(unittest.TestCase):
    def setUp(self):
        places.barangays.cache_clear()
        self.addCleanup(places.barangays.cache_clear)

    def test_names_are_trimmed_and_sorted(self):
        body = io.BytesIO(b'[{"name": "Santa Clara Sur "}, {"name": "Aplaya"}]')
        with patch.dict("os.environ", {"PSGC_API_BASE_URL": "https://example.test/api"}), \
                patch.object(places, "urlopen", return_value=body) as fetch:
            self.assertEqual(places.barangays(), ["Aplaya", "Santa Clara Sur"])
        self.assertEqual(
            fetch.call_args.args[0].full_url,
            "https://example.test/api/cities-municipalities/0403422000/barangays",
        )

    def test_an_empty_answer_is_unavailable_and_not_cached(self):
        with patch.dict("os.environ", {"PSGC_API_BASE_URL": "https://example.test/api"}), \
                patch.object(places, "urlopen", side_effect=lambda *a, **k: io.BytesIO(b"[]")):
            for _ in range(2):
                with self.assertRaises(places.PlacesUnavailable):
                    places.barangays()

    def test_missing_setting_is_unavailable(self):
        with patch.dict("os.environ", {"PSGC_API_BASE_URL": ""}):
            with self.assertRaises(places.PlacesUnavailable):
                places.barangays()


if __name__ == "__main__":
    unittest.main()
