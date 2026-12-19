import unittest

import httpx

from src.api import app


class FrontendTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    # Verify that FastAPI serves the HTML and its local assets.
    async def test_home_page(self):
        response = await self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response.headers["content-type"])
        self.assertIn("Reuters Explorer", response.text)
        self.assertIn('id="title-query"', response.text)
        self.assertIn('id="map"', response.text)
        self.assertIn('id="timeline-chart"', response.text)

    async def test_frontend_assets(self):
        for path in ("/static/styles.css", "/static/app.js"):
            with self.subTest(path=path):
                response = await self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.text.strip())

    async def test_api_documentation_preserved(self):
        response = await self.client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        paths = response.json()["paths"]
        for path in ("/api/health", "/api/autocomplete", "/api/georeferences", "/api/timeline", "/api/articles/{article_id}"):
            self.assertIn(path, paths)


if __name__ == "__main__":
    unittest.main()
