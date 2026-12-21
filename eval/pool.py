"""
Member 3 - Task 6: build / extend the judgment pool.

For every query (15 test + 3 training) run the four variants with the CURRENT
(final, fixed) weights, take the top-20 of each, and merge the union into
eval/judgments.csv. The team grades new rows by hand (shared task):
    0 = not relevant, 1 = partly relevant, 2 = fully relevant to text, time AND place

Safe to re-run:
- an existing grade is never changed (matched on qid + doc_id);
- judged rows that are no longer retrieved are KEPT (their grades stay valid
  and still count as known relevant documents for MAP);
- new pairs get an empty grade and are listed at the end.

Back up eval/judgments.csv first (outside the repository), then:
    python eval/pool.py
    python eval/review_sheet.py      # reading material for the new pairs
"""
import csv

from common import (JUDGMENT_COLUMNS, JUDGMENTS_FILE, POOL_DEPTH, VARIANT_NAMES,
                    load_judgments, load_queries)


def read_rows():
    if not JUDGMENTS_FILE.exists():
        return []
    with open(JUDGMENTS_FILE, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def merge_pool(old_rows, pooled, queries):
    """old_rows: rows already in judgments.csv.
    pooled: {qid: {doc_id: result dict}} retrieved now.
    Returns (rows, new_pairs). Old rows are kept as they are; only pairs that are
    not in the file yet are added, with an empty grade."""
    rows = [dict(r) for r in old_rows]
    known = {(r["qid"], r["doc_id"]) for r in rows}
    new_pairs = []
    for qid, docs in pooled.items():
        q = queries[qid]
        for doc_id, r in docs.items():
            if (qid, doc_id) in known:
                continue
            known.add((qid, doc_id))
            new_pairs.append((qid, doc_id))
            rows.append({
                "qid": qid, "split": q["split"],
                "query_text": q["text"], "query_time": q["time"], "query_place": q["place"],
                "doc_id": doc_id,
                "title": r.get("title", ""),
                "date": (r.get("date") or "")[:10],
                "dateline": r.get("dateline") or "",
                "places": " ".join(r.get("places") or []),
                "grade": "",
            })
    order = {qid: i for i, qid in enumerate(queries)}
    rows.sort(key=lambda r: (order.get(r["qid"], len(order)), int(r["doc_id"])))
    return rows, new_pairs


def retrieve_pool(queries):
    from retrieval import search
    pooled = {}
    for qid, q in queries.items():
        docs = pooled.setdefault(qid, {})
        for variant in VARIANT_NAMES:
            out = search(q["text"], q["time"], q["place"], variant, size=POOL_DEPTH)
            for r in out["results"]:
                docs.setdefault(r["id"], r)
    return pooled


def main():
    queries = load_queries()
    load_judgments()  # reject invalid or duplicate existing grades before writing
    old_rows = read_rows()
    old_grades = {(r["qid"], r["doc_id"]): r["grade"] for r in old_rows}

    pooled = retrieve_pool(queries)
    rows, new_pairs = merge_pool(old_rows, pooled, queries)

    # Guard: no existing grade may change.
    after = {(r["qid"], r["doc_id"]): r["grade"] for r in rows}
    assert all(after[k] == g for k, g in old_grades.items()), "an existing grade changed"

    with open(JUDGMENTS_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=JUDGMENT_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    in_pool = sum(len(d) for d in pooled.values())
    todo = sum(1 for r in rows if r["grade"].strip() == "")
    print(f"Current pool: {in_pool} query-document pairs over {len(queries)} queries")
    print(f"Rows in {JUDGMENTS_FILE.name}: {len(rows)} (was {len(old_rows)}), "
          f"existing grades kept: {sum(1 for g in old_grades.values() if g.strip())}")
    print(f"New pairs added: {len(new_pairs)} | rows still to grade: {todo}")
    for qid in queries:
        ids = sorted((d for q, d in new_pairs if q == qid), key=int)
        if ids:
            print(f"  {qid}: {', '.join(ids)}")


if __name__ == "__main__":
    main()
