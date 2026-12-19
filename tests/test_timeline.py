import json
import unittest
from collections import Counter
from pathlib import Path

from src.timeline import get_documents_over_time


class TimelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Calculate the expected daily counts directly from the collection.
        path = Path(__file__).resolve().parents[1] / "data" / "articles.json"
        articles = json.loads(path.read_text(encoding="utf-8"))
        cls.expected = Counter(a["date"][:10] for a in articles)
        cls.total = len(articles)
        cls.result = get_documents_over_time()

    def test_complete_daily_series(self):
        series = self.result["series"]
        self.assertEqual(len(series), 237)
        self.assertEqual(series[0]["date"], "1987-02-26")
        self.assertEqual(series[-1]["date"], "1987-10-20")
        for day in series:
            self.assertEqual(day["count"], self.expected[day["date"]])
        self.assertEqual(self.result["total_documents"], self.total)
        self.assertEqual(sum(day["count"] for day in series), self.total)

    def test_date_filter(self):
        result = get_documents_over_time(
            start_date="1987-02-26", end_date="1987-02-26"
        )
        self.assertEqual(result["total_documents"], self.expected["1987-02-26"])
        self.assertEqual(sum(day["count"] for day in result["series"][1:]), 0)

    def test_text_filter(self):
        result = get_documents_over_time(text="crude oil")
        self.assertGreater(result["total_documents"], 0)
        self.assertLess(result["total_documents"], self.total)

    def test_location_filter(self):
        result = get_documents_over_time(lat=40.7128, lon=-74.006, radius_km=50)
        self.assertGreater(result["total_documents"], 0)
        self.assertLess(result["total_documents"], self.total)

    def test_combined_filters(self):
        result = get_documents_over_time(
            text="oil", start_date="1987-03-01", end_date="1987-03-31",
            lat=40.7128, lon=-74.006, radius_km=50
        )
        self.assertGreater(result["total_documents"], 0)
        self.assertEqual(
            sum(day["count"] for day in result["series"]),
            result["total_documents"]
        )
        self.assertTrue(all(
            day["date"].startswith("1987-03")
            for day in result["series"] if day["count"]
        ))

    def test_invalid_filters(self):
        with self.assertRaises(ValueError):
            get_documents_over_time(lat=40)
        with self.assertRaises(ValueError):
            get_documents_over_time(start_date="1987-04-01", end_date="1987-03-01")


if __name__ == "__main__":
    unittest.main()
