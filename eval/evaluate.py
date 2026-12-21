"""
Member 3 - Task 6, step 3: evaluate variants A, B, C, D on the 15 test queries.

Needs eval/judgments.csv with grades filled in (run pool.py, then judge).
Writes eval/results.md (tables for the report) and prints them.

    python eval/evaluate.py
"""
import sys

from common import (EVAL_DIR, VARIANT_NAMES, load_judgments, load_queries,
                    missing_judgments, run_variant)
from metrics import evaluate_run
import retrieval

DESCRIPTIONS = {
    "A": "BM25 only",
    "B": "BM25 + semantic",
    "C": "BM25 + recency + localization",
    "D": "All four signals",
}


def main():
    queries = load_queries("test")
    qrels, unjudged = load_judgments()
    runs = {v: run_variant(queries, v) for v in VARIANT_NAMES}

    # An ungraded document would silently count as "not relevant" and lower the
    # scores, so refuse to report numbers until every retrieved pair is graded.
    missing = missing_judgments(runs, qrels)
    n_missing = sum(map(len, missing.values()))
    if (n_missing or unjudged) and "--allow-incomplete" not in sys.argv:
        print(f"Coverage incomplete: {n_missing} retrieved pairs without a grade, "
              f"{unjudged} ungraded rows. Run pool.py, grade, then coverage.py.")
        for qid, ids in missing.items():
            print(f"  {qid}: {', '.join(ids)}")
        raise SystemExit(1)

    per_variant, means = {}, {}
    for v in VARIANT_NAMES:
        per_variant[v], means[v] = evaluate_run(runs[v], qrels)

    w = retrieval.WEIGHTS
    judged = sum(len(qrels.get(q, {})) for q in queries)
    lines = ["## Retrieval quality (15 test queries)", "",
             f"Weights (fixed, tuned on T1–T3 only): alpha={w['alpha']}, beta={w['beta']}, "
             f"gamma={w['gamma']}, delta={w['delta']}; time scale {retrieval.TIME_SCALE}, "
             f"geo scale {retrieval.GEO_SCALE}.",
             f"Judged pairs for the test queries: {judged}; retrieved but unjudged: {n_missing}.", "",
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
