import unittest
from unittest.mock import patch

import httpx

from src.api import app


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # Send HTTP requests to the API without starting a separate server.
        transport = httpx.ASGITransport(app=app)
        self.client = httpx.AsyncClient(
            transport=transport, base_url="http://test"
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_health(self):
        response = await self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["document_count"], 21578)

    async def test_autocomplete(self):
        response = await self.client.get("/api/autocomplete", params={"q": "cocao"})
        self.assertEqual(response.status_code, 200)
        suggestions = response.json()["suggestions"]
        self.assertLessEqual(len(suggestions), 10)
        self.assertTrue(any("cocoa" in r["title"].lower() for r in suggestions))

    async def test_short_autocomplete(self):
        response = await self.client.get("/api/autocomplete", params={"q": "co"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["suggestions"], [])

    async def test_article_details(self):
        response = await self.client.get("/api/articles/1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "BAHIA COCOA REVIEW")
        self.assertNotIn("content_vector", response.json())

    async def test_missing_article(self):
        response = await self.client.get("/api/articles/999999")
        self.assertEqual(response.status_code, 404)

    async def test_georeferences(self):
        response = await self.client.get("/api/georeferences")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["georeferences"]), 10)
        self.assertEqual(len(response.json()["reuters_places"]), 10)

    async def test_timeline(self):
        response = await self.client.get("/api/timeline")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["series"]), 237)
        self.assertEqual(response.json()["total_documents"], 21578)

    async def test_filtered_timeline(self):
        response = await self.client.get("/api/timeline", params={
            "start_date": "1987-02-26", "end_date": "1987-02-26"
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total_documents"], 229)

    async def test_natural_timeline_matches_explicit_dates(self):
        # Compare real Elasticsearch counts for the same time period.
        natural = await self.client.get("/api/timeline", params={"time": "April 1987"})
        explicit = await self.client.get("/api/timeline", params={
            "start_date": "1987-04-01", "end_date": "1987-04-30"
        })
        self.assertEqual(natural.status_code, 200, natural.text)
        self.assertEqual(explicit.status_code, 200, explicit.text)
        self.assertEqual(natural.json(), explicit.json())
        self.assertGreater(natural.json()["total_documents"], 0)

    async def test_natural_timeline_full_tuple(self):
        # Exercise parameter normalization and forwarding without a network geocoder.
        with patch("src.api.parse_place", return_value={"lat": 26.0, "lon": 52.0}), \
             patch("src.api.get_documents_over_time", return_value={"series": [], "total_documents": 0}) as timeline:
            response = await self.client.get("/api/timeline", params={
                "text": "crude oil", "time": "last week of March 1987",
                "place": "Persian Gulf", "radius_km": 1000
            })
        self.assertEqual(response.status_code, 200, response.text)
        timeline.assert_called_once_with(text="crude oil", start_date="1987-03-25",
            end_date="1987-03-31", lat=26.0, lon=52.0, radius_km=1000)
        self.assertEqual(response.json()["filters"]["point"], {"lat": 26.0, "lon": 52.0})

    async def test_natural_place_matches_explicit_coordinates(self):
        natural = await self.client.get("/api/timeline", params={
            "text": "oil", "time": "March 1987", "place": "Persian Gulf", "radius_km": 1500
        })
        self.assertEqual(natural.status_code, 200, natural.text)
        point = natural.json()["filters"]["point"]
        self.assertEqual(point, {"lat": 26.0, "lon": 52.0})
        explicit = await self.client.get("/api/timeline", params={
            "text": "oil", "start_date": "1987-03-01", "end_date": "1987-03-31",
            **point, "radius_km": 1500
        })
        self.assertEqual(explicit.status_code, 200, explicit.text)
        self.assertEqual(natural.json(), explicit.json())

    async def test_conflicting_timeline_filters(self):
        for params in (
            {"time": "April 1987", "start_date": "1987-04-01"},
            {"place": "Brazil", "lat": -10, "lon": -50},
        ):
            with self.subTest(params=params):
                response = await self.client.get("/api/timeline", params=params)
                self.assertEqual(response.status_code, 422)

    async def test_unresolved_timeline_filters(self):
        for field, parser in (("time", "parse_time"), ("place", "parse_place")):
            with self.subTest(field=field), patch("src.api." + parser, return_value=None):
                response = await self.client.get("/api/timeline", params={field: "unrecognized"})
                self.assertEqual(response.status_code, 422)

    async def test_invalid_natural_date(self):
        for path in ("/api/timeline", "/api/search"):
            with self.subTest(path=path):
                response = await self.client.get(path, params={"time": "31 February 1987"})
                self.assertEqual(response.status_code, 422)

    async def test_invalid_timeline(self):
        for params in (
            {"lat": 40},
            {"lat": 99, "lon": 30},
            {"start_date": "1987-04-01", "end_date": "1987-03-01"},
            {"start_date": "invalid"},
            {"radius_km": -1}
        ):
            with self.subTest(params=params):
                response = await self.client.get("/api/timeline", params=params)
                self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
