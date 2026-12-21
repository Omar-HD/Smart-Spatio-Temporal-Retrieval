import copy
import unittest

from src.fixed_regions import FIXED, fixed_name
from src.repair_fixed_regions import repair


class FixedRegionTests(unittest.TestCase):
    def test_case_insensitive_aliases(self):
        for value in ("Middle East", "the middle east", "MIDDLE EAST", "the Middle east"):
            self.assertEqual(fixed_name(value), "Middle East")
        for value in ("Gulf", "PERSIAN GULF", "the Arabian gulf"):
            self.assertEqual(fixed_name(value), "Persian Gulf")
        self.assertIsNone(fixed_name("Baltimore"))

    def test_repair_preserves_representative_geopoint(self):
        old = {"lat": 39.3014159, "lon": -76.5888477, "country": "United States"}
        articles = [{"id": "1", "title": "Article", "content": "Text", "date": "1987-03-01",
                     "geopoint_source": "dateline", "geopoint": {"lat": 1, "lon": 2},
                     "georeferences": [{"text": "the middle east", "country": old["country"],
                                        "location": {"lat": old["lat"], "lon": old["lon"]}}]}]
        original = copy.deepcopy(articles)
        cache = {"middle east": old}
        self.assertEqual(repair(articles, cache), (1, 1, 3))
        self.assertEqual(articles[0]["georeferences"][0]["location"], {"lat": 29.0, "lon": 41.0})
        self.assertIsNone(articles[0]["georeferences"][0]["country"])
        self.assertEqual(cache["middle east"], FIXED["Middle East"])
        for key in ("title", "content", "date", "geopoint", "geopoint_source"):
            self.assertEqual(articles[0][key], original[0][key])
        self.assertEqual(repair(articles, cache), (0, 0, 0))

    def test_refuses_to_change_unknown_representative_geopoint(self):
        article = {"id": "1", "geopoint_source": "body", "georeferences": [
            {"text": "Middle East", "country": "United States", "location": {"lat": 1, "lon": 2}}
        ]}
        original = copy.deepcopy(article)
        with self.assertRaises(ValueError):
            repair([article], {})
        self.assertEqual(article, original)


if __name__ == "__main__":
    unittest.main()
