import unittest

from src.autocomplete import get_suggestions


class AutocompleteTests(unittest.TestCase):
    # These integration tests use the indexed Reuters collection.
    def test_minimum_length(self):
        for query in ("", "c", "co", "  co  "):
            with self.subTest(query=query):
                self.assertEqual(get_suggestions(query), [])

    def test_prefix(self):
        results = get_suggestions("coc")
        self.assertTrue(any("cocoa" in r["title"].lower() for r in results))

    def test_typo_tolerance(self):
        results = get_suggestions("cocao")
        self.assertTrue(any("cocoa" in r["title"].lower() for r in results))

    def test_multiple_words(self):
        results = get_suggestions("oil pri")
        self.assertTrue(any(
            "oil" in r["title"].lower() and "pri" in r["title"].lower()
            for r in results
        ))

    def test_maximum_and_unique_titles(self):
        results = get_suggestions("oil")
        titles = [r["title"] for r in results]
        self.assertEqual(len(titles), 10)
        self.assertEqual(len(titles), len(set(titles)))


if __name__ == "__main__":
    unittest.main()
