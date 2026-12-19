"""Member 3 - API tests for /api/search. Need Elasticsearch with the populated
index and content_vector (run indexer.py, then embed.py), like tests/test_api.py.

    python -m unittest tests.test_search_api
"""
import unittest

import httpx

from src.api import app


class SearchApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()

    async def search(self, **params):
        response = await self.client.get("/api/search", params=params, timeout=120)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def test_q1_full_tuple(self):
        data = await self.search(text="cocoa harvest", time="February 1987", place="Brazil")
        self.assertEqual(data["query"]["time_range"], {"gte": "1987-02-01", "lte": "1987-02-28"})
        self.assertIsNotNone(data["query"]["point"])
        self.assertLessEqual(len(data["results"]), 10)
        titles = " ".join(r["title"].lower() for r in data["results"])
        self.assertIn("cocoa", titles)

    async def test_every_variant(self):
        for variant in "ABCD":
            data = await self.search(text="oil prices OPEC", time="last week of March 1987",
                                     place="Persian Gulf", variant=variant)
            self.assertTrue(data["results"], variant)
            scores = [r["score"] for r in data["results"]]
            self.assertEqual(scores, sorted(scores, reverse=True), variant)

    async def test_q5_without_text(self):
        data = await self.search(time="15 June 1987", place="London")
        self.assertTrue(data["results"])
        self.assertTrue(data["results"][0]["date"].startswith("1987-06-1"))

    async def test_empty_query_rejected(self):
        response = await self.client.get("/api/search")
        self.assertEqual(response.status_code, 422)

    async def test_bad_variant_rejected(self):
        response = await self.client.get("/api/search", params={"text": "oil", "variant": "E"})
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
