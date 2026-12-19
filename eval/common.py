"""Shared helpers for the evaluation scripts (Member 3, Task 6)."""
import csv
import json
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).parent
ROOT = EVAL_DIR.parent
sys.path.insert(0, str(ROOT / "src"))           # so we can import retrieval.py

QUERIES_FILE = EVAL_DIR / "queries.json"
JUDGMENTS_FILE = EVAL_DIR / "judgments.csv"

POOL_DEPTH = 20                                  # handout: pool the top-20 of every variant
VARIANT_NAMES = ["A", "B", "C", "D"]

JUDGMENT_COLUMNS = ["qid", "split", "query_text", "query_time", "query_place",
                    "doc_id", "title", "date", "dateline", "places", "grade"]


def load_queries(split=None):
    """{qid: {"text", "time", "place", "split"}} for 'test', 'train' or both."""
    data = json.loads(QUERIES_FILE.read_text())
    out = {}
    for name, queries in data.items():
        if split in (None, name):
            for qid, q in queries.items():
                out[qid] = {**q, "split": name}
    return out


def load_judgments():
    """{qid: {doc_id: grade}} from judgments.csv; rows without a grade are skipped."""
    qrels, unjudged = {}, 0
    if not JUDGMENTS_FILE.exists():
        return qrels, unjudged
    with open(JUDGMENTS_FILE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            grade = row["grade"].strip()
            if grade == "":
                unjudged += 1
                continue
            qrels.setdefault(row["qid"], {})[row["doc_id"]] = int(grade)
    return qrels, unjudged


def run_variant(queries, variant, depth=POOL_DEPTH):
    """{qid: [doc ids in rank order]} for one variant."""
    from retrieval import search
    run = {}
    for qid, q in queries.items():
        out = search(q["text"], q["time"], q["place"], variant, size=depth)
        run[qid] = [r["id"] for r in out["results"]]
    return run
