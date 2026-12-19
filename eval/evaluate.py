"""
Member 3 - Task 6, step 3: evaluate variants A, B, C, D on the 15 test queries.

Needs eval/judgments.csv with grades filled in (run pool.py, then judge).
Writes eval/results.md (tables for the report) and prints them.

    python eval/evaluate.py
"""
from common import EVAL_DIR, VARIANT_NAMES, load_judgments, load_queries, run_variant
from metrics import evaluate_run

DESCRIPTIONS = {
    "A": "BM25 only",
    "B": "BM25 + semantic",
    "C": "BM25 + recency + localization",
    "D": "All four signals",
}


def main():
    queries = load_queries("test")
    qrels, unjudged = load_judgments()
    missing = [qid for qid in queries if qid not in qrels]
    if unjudged or missing:
        print(f"WARNING: {unjudged} pooled documents have no grade yet; "
              f"queries without any judgment: {missing or 'none'}\n")

    per_variant, means = {}, {}
    for v in VARIANT_NAMES:
        run = run_variant(queries, v)
        per_variant[v], means[v] = evaluate_run(run, qrels)

    lines = ["## Retrieval quality (15 test queries)", "",
             "| Variant | Signals | P@10 | MAP | nDCG@10 |", "|---|---|---|---|---|"]
    for v in VARIANT_NAMES:
        m = means[v]
        lines.append(f"| {v} | {DESCRIPTIONS[v]} | {m['P@10']:.3f} | {m['MAP']:.3f} | {m['nDCG@10']:.3f} |")

    lines += ["", "## nDCG@10 per query (for the error analysis)", "",
              "| Query | " + " | ".join(VARIANT_NAMES) + " | D - A |",
              "|---" * (len(VARIANT_NAMES) + 2) + "|"]
    for qid, q in queries.items():
        scores = [per_variant[v][qid]["nDCG@10"] for v in VARIANT_NAMES]
        diff = per_variant["D"][qid]["nDCG@10"] - per_variant["A"][qid]["nDCG@10"]
        lines.append(f"| {qid} | " + " | ".join(f"{s:.3f}" for s in scores) + f" | {diff:+.3f} |")

    worst = sorted(queries, key=lambda q: per_variant["D"][q]["nDCG@10"])[:3]
    lines += ["", "## Three weakest queries for D (error-analysis candidates)", ""]
    for qid in worst:
        q = queries[qid]
        lines.append(f"- **{qid}** ({q['text']!r}, {q['time']!r}, {q['place']!r}): "
                     f"nDCG@10 = {per_variant['D'][qid]['nDCG@10']:.3f}")

    report = "\n".join(lines)
    (EVAL_DIR / "results.md").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
