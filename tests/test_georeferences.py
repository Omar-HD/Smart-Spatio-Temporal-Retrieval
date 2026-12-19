import json
import unittest
from collections import Counter
from pathlib import Path

from src.georeferences import get_top_georeferences


class GeoreferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use the processed collection as an independent reference.
        data = Path(__file__).resolve().parents[1] / "data" / "articles.json"
        cls.articles = json.loads(data.read_text(encoding="utf-8"))
        cls.result = get_top_georeferences()

        cls.mentions = Counter()
        cls.documents = Counter()
        cls.labels = Counter()
        for article in cls.articles:
            names = [g["text"] for g in article["georeferences"]]
            cls.mentions.update(names)
            cls.documents.update(set(names))
            cls.labels.update(set(article["places"]))

    def test_top_ten_places(self):
        expected = sorted(self.mentions.items(), key=lambda x: (-x[1], x[0]))[:10]
        actual = [
            (g["name"], g["mention_count"])
            for g in self.result["georeferences"]
        ]
        self.assertEqual(actual, expected)

    def test_distinct_document_counts(self):
        for g in self.result["georeferences"]:
            self.assertEqual(g["document_count"], self.documents[g["name"]])
            self.assertLessEqual(g["document_count"], g["mention_count"])

    def test_map_coordinates(self):
        for g in self.result["georeferences"]:
            point = g["location"]
            self.assertIsNotNone(point)
            self.assertTrue(-90 <= point["lat"] <= 90)
            self.assertTrue(-180 <= point["lon"] <= 180)

    def test_reuters_labels(self):
        expected = sorted(self.labels.items(), key=lambda x: (-x[1], x[0]))[:10]
        actual = [
            (p["name"], p["document_count"])
            for p in self.result["reuters_places"]
        ]
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
