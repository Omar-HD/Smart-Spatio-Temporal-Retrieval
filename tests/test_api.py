import unittest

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
