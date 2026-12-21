"""Offline tests for the final evaluation coverage and grade guards."""
import csv
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
import common
import importlib.util

spec = importlib.util.spec_from_file_location("ir_coverage", Path(__file__).resolve().parents[1] / "eval" / "coverage.py")
coverage_script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(coverage_script)
import evaluate

QUERIES = {
    "Q1": {"split": "test"},
    "T1": {"split": "train"},
}
RUNS = {v: {"Q1": ["1"], "T1": ["2"]} for v in common.VARIANT_NAMES}


class GradeGuards(unittest.TestCase):
    def check_csv(self, rows):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "judgments.csv"
            with path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["qid", "doc_id", "grade"])
                writer.writerows(rows)
            with patch.object(common, "JUDGMENTS_FILE", path):
                return common.load_judgments()

    def test_valid_and_blank_grades(self):
        self.assertEqual(
            self.check_csv([["Q1", "1", "0"], ["Q1", "2", "2"], ["Q1", "3", ""]]),
            ({"Q1": {"1": 0, "2": 2}}, 1),
        )

    def test_invalid_grade_rejected(self):
        with self.assertRaisesRegex(ValueError, "Invalid grade"):
            self.check_csv([["Q1", "1", "3"]])

    def test_duplicate_pair_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate judgment"):
            self.check_csv([["Q1", "1", "0"], ["Q1", "1", "2"]])


class CoverageGuards(unittest.TestCase):
    def test_missing_training_pair_blocks_final_report(self):
        with patch.object(evaluate, "load_queries", return_value=QUERIES), \
             patch.object(evaluate, "load_judgments", return_value=({"Q1": {"1": 2}}, 0)), \
             patch.object(evaluate, "pool_runs", return_value=RUNS), \
             patch.object(evaluate, "EVAL_DIR", Path("/unused")), \
             self.assertRaises(SystemExit):
            evaluate.main()

    def test_nonrepeatable_pool_fails_even_if_first_run_is_graded(self):
        second = {v: dict(run) for v, run in RUNS.items()}
        second["D"]["T1"] = ["3"]
        with patch.object(sys, "argv", ["coverage.py", "--repeat"]), \
             patch.object(coverage_script, "load_queries", return_value=QUERIES), \
             patch.object(coverage_script, "load_judgments", return_value=({"Q1": {"1": 2}, "T1": {"2": 2}}, 0)), \
             patch.object(coverage_script, "pool_runs", side_effect=[RUNS, second]), \
             self.assertRaisesRegex(SystemExit, "repeat check failed"):
            coverage_script.main()


if __name__ == "__main__":
    unittest.main()
