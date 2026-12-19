"""
Member 3 - Task 6, step 1: build the judgment pool.

For every query (15 test + 3 training) run the four variants, take the top-20
of each, and put the union in eval/judgments.csv with an empty "grade" column.
The team then fills in the grades by hand (shared task):
    0 = not relevant, 1 = partly relevant, 2 = fully relevant to text, time AND place

Re-running keeps every grade that is already filled in.

    python eval/pool.py
"""
import csv

from common import (JUDGMENT_COLUMNS, JUDGMENTS_FILE, POOL_DEPTH, VARIANT_NAMES,
                    load_queries)


def existing_grades():
    if not JUDGMENTS_FILE.exists():
        return {}
    with open(JUDGMENTS_FILE, newline="", encoding="utf-8") as f:
        return {(r["qid"], r["doc_id"]): r["grade"] for r in csv.DictReader(f)}


def build_pool():
    from retrieval import search
    queries = load_queries()
    old = existing_grades()
    rows = []
    for qid, q in queries.items():
        pooled = {}                                   # doc_id -> doc info (dedup)
        for variant in VARIANT_NAMES:
            out = search(q["text"], q["time"], q["place"], variant, size=POOL_DEPTH)
            for r in out["results"]:
                pooled.setdefault(r["id"], r)
        for doc_id, r in sorted(pooled.items(), key=lambda x: int(x[0])):
            rows.append({
                "qid": qid, "split": q["split"],
                "query_text": q["text"], "query_time": q["time"], "query_place": q["place"],
                "doc_id": doc_id,
                "title": r.get("title", ""),
                "date": r.get("date", "")[:10],
                "dateline": r.get("dateline", ""),
                "places": " ".join(r.get("places", [])),
                "grade": old.get((qid, doc_id), ""),
            })
        print(f"{qid}: {len(pooled)} documents in pool")

    with open(JUDGMENTS_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=JUDGMENT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    todo = sum(1 for r in rows if r["grade"] == "")
    print(f"\nWrote {len(rows)} rows to {JUDGMENTS_FILE.name} ({todo} still to judge)")


if __name__ == "__main__":
    build_pool()
