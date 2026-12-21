"""Member 3 - tests for the evaluation pool logic. No Elasticsearch needed.

    python -m unittest tests.test_eval
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from common import missing_judgments  # noqa: E402
from pool import merge_pool  # noqa: E402

QUERIES = {
    "Q1": {"text": "cocoa harvest", "time": "February 1987", "place": "Brazil", "split": "test"},
    "Q2": {"text": "oil prices OPEC", "time": "", "place": "", "split": "test"},
}


def row(qid, doc_id, grade):
    return {"qid": qid, "split": "test", "query_text": "", "query_time": "", "query_place": "",
            "doc_id": doc_id, "title": "old title", "date": "", "dateline": "", "places": "",
            "grade": grade}


def doc(title="new"):
    return {"title": title, "date": "1987-02-26T00:00:00", "dateline": "X", "places": ["brazil"]}


class MergePoolTests(unittest.TestCase):
    def setUp(self):
        self.old = [row("Q1", "1", "2"), row("Q1", "50", "0"), row("Q2", "7", "1")]

    def test_existing_grades_never_change(self):
        pooled = {"Q1": {"1": doc(), "9": doc()}, "Q2": {"7": doc()}}
        rows, _ = merge_pool(self.old, pooled, QUERIES)
        grades = {(r["qid"], r["doc_id"]): r["grade"] for r in rows}
        self.assertEqual(grades[("Q1", "1")], "2")
        self.assertEqual(grades[("Q2", "7")], "1")

    def test_judged_rows_no_longer_retrieved_are_kept(self):
        rows, _ = merge_pool(self.old, {"Q1": {"9": doc()}, "Q2": {}}, QUERIES)
        self.assertIn(("Q1", "50"), {(r["qid"], r["doc_id"]) for r in rows})

    def test_only_new_pairs_are_added_ungraded(self):
        pooled = {"Q1": {"1": doc(), "9": doc("NEW ONE")}, "Q2": {"7": doc(), "3": doc()}}
        rows, new = merge_pool(self.old, pooled, QUERIES)
        self.assertEqual(sorted(new), [("Q1", "9"), ("Q2", "3")])
        added = {(r["qid"], r["doc_id"]): r for r in rows if (r["qid"], r["doc_id"]) in new}
        self.assertTrue(all(r["grade"] == "" for r in added.values()))
        self.assertEqual(added[("Q1", "9")]["title"], "NEW ONE")
        self.assertEqual(added[("Q1", "9")]["query_place"], "Brazil")
        self.assertEqual(len(rows), len(self.old) + 2)

    def test_old_titles_untouched(self):
        rows, _ = merge_pool(self.old, {"Q1": {"1": doc("changed")}, "Q2": {}}, QUERIES)
        r = next(r for r in rows if (r["qid"], r["doc_id"]) == ("Q1", "1"))
        self.assertEqual(r["title"], "old title")

    def test_rows_sorted_by_query_then_id(self):
        pooled = {"Q1": {"10": doc(), "2": doc()}, "Q2": {}}
        rows, _ = merge_pool(self.old, pooled, QUERIES)
        keys = [(r["qid"], int(r["doc_id"])) for r in rows]
        self.assertEqual(keys, sorted(keys))


class MissingJudgmentTests(unittest.TestCase):
    def test_missing_pairs_across_variants(self):
        runs = {"A": {"Q1": ["1", "2"]}, "D": {"Q1": ["2", "30", "4"]}}
        qrels = {"Q1": {"1": 2, "2": 0}}
        self.assertEqual(missing_judgments(runs, qrels), {"Q1": ["4", "30"]})

    def test_complete(self):
        runs = {"A": {"Q1": ["1"]}}
        self.assertEqual(missing_judgments(runs, {"Q1": {"1": 0}}), {})


if __name__ == "__main__":
    unittest.main()
