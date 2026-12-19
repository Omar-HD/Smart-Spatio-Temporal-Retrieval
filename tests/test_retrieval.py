"""Member 3 - unit tests for ranked retrieval. No Elasticsearch or model needed.

    python -m unittest tests.test_retrieval
"""
import math
import sys
import unittest
from pathlib import Path

from src.query_parser import parse_time
from src.retrieval import VARIANTS, build_query

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from metrics import average_precision, evaluate_run, ndcg_at_k, precision_at_k  # noqa: E402

POINT = {"lat": -10.33, "lon": -53.2}
VECTOR = [0.1] * 384


class QueryTimeTests(unittest.TestCase):
    # A query time is a period: these forms must become full date ranges.
    def test_month(self):
        self.assertEqual(parse_time("February 1987"), {"gte": "1987-02-01", "lte": "1987-02-28"})

    def test_last_week_of_month(self):
        self.assertEqual(parse_time("last week of March 1987"), {"gte": "1987-03-25", "lte": "1987-03-31"})

    def test_single_day(self):
        expected = {"gte": "1987-06-15", "lte": "1987-06-15"}
        self.assertEqual(parse_time("15 June 1987"), expected)
        self.assertEqual(parse_time("June 15, 1987"), expected)

    def test_year(self):
        self.assertEqual(parse_time("1987"), {"gte": "1987-01-01", "lte": "1987-12-31"})

    def test_empty(self):
        self.assertIsNone(parse_time(""))
        self.assertIsNone(parse_time("   "))


class QueryBuilderTests(unittest.TestCase):
    def build(self, variant, text="cocoa harvest"):
        return build_query(text, parse_time("February 1987"), POINT, variant, VECTOR)

    def test_a_is_bm25_only(self):
        q = self.build("A")
        clauses = q["bool"]["should"]
        self.assertEqual(len(clauses), 1)
        self.assertEqual(clauses[0]["multi_match"]["fields"], ["title^3", "content"])

    def test_b_adds_semantic(self):
        clauses = self.build("B")["bool"]["should"]
        self.assertEqual([list(c)[0] for c in clauses], ["multi_match", "knn"])
        self.assertEqual(clauses[1]["knn"]["field"], "content_vector")

    def test_c_adds_time_and_place(self):
        fs = self.build("C")["function_score"]
        self.assertEqual(len(fs["query"]["bool"]["should"]), 1)        # no knn
        self.assertEqual(fs["score_mode"], "sum")
        self.assertEqual(fs["boost_mode"], "sum")
        date_fn, geo_fn = fs["functions"]
        # whole of February gets the full score: centre mid-month, offset half the month
        self.assertEqual(date_fn["gauss"]["date"]["origin"], "1987-02-14T00:00:00")
        self.assertEqual(date_fn["gauss"]["date"]["offset"], "13d")
        # docs without a geopoint must not get a free perfect score
        self.assertEqual(geo_fn["filter"], {"exists": {"field": "geopoint"}})

    def test_d_uses_all_four(self):
        fs = self.build("D")["function_score"]
        self.assertEqual(len(fs["query"]["bool"]["should"]), 2)
        self.assertEqual(len(fs["functions"]), 2)

    def test_empty_text_ranks_by_time_and_place(self):          # Q5
        q = build_query("", parse_time("15 June 1987"), POINT, "D", None)
        self.assertEqual(q["function_score"]["query"], {"match_all": {}})

    def test_missing_parts_are_left_out(self):                  # Q3: no time
        fs = build_query("interest rates", None, POINT, "C")["function_score"]
        self.assertEqual(len(fs["functions"]), 1)
        self.assertIn("geopoint", fs["functions"][0]["gauss"])

    def test_all_variants_known(self):
        self.assertEqual(sorted(VARIANTS), ["A", "B", "C", "D"])


class MetricTests(unittest.TestCase):
    # Hand-checked example: grades a=2, c=1, d=2 are relevant; d is never retrieved.
    qrels = {"a": 2, "b": 0, "c": 1, "d": 2}
    ranking = ["a", "b", "c", "x", "y", "z", "p", "q", "r", "s"]

    def test_precision_at_10(self):
        self.assertEqual(precision_at_k(self.ranking, self.qrels), 0.2)

    def test_average_precision(self):
        # relevant at rank 1 (1/1) and rank 3 (2/3), divided by 3 relevant docs
        self.assertAlmostEqual(average_precision(self.ranking, self.qrels), (1 + 2 / 3) / 3)

    def test_ndcg(self):
        ideal = 2 + 2 / math.log2(3) + 1 / 2
        self.assertAlmostEqual(ndcg_at_k(self.ranking, self.qrels), 2.5 / ideal)
        self.assertAlmostEqual(ndcg_at_k(["a", "d", "c"], self.qrels), 1.0)

    def test_no_relevant_docs(self):
        self.assertEqual(average_precision(self.ranking, {}), 0.0)
        self.assertEqual(ndcg_at_k(self.ranking, {}), 0.0)

    def test_map_is_mean_of_ap(self):
        _, mean = evaluate_run({"q1": ["a", "d", "c"], "q2": self.ranking},
                               {"q1": self.qrels, "q2": self.qrels})
        self.assertAlmostEqual(mean["MAP"], (1 + (1 + 2 / 3) / 3) / 2)


if __name__ == "__main__":
    unittest.main()
