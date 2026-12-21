"""
Member 3 - Task 6: check that every pooled query-document pair has a grade.

    python eval/coverage.py                    # current (final) weights
    python eval/coverage.py --repeat           # also run everything twice and compare
    python eval/coverage.py --weights 10 5 5   # beta gamma delta, e.g. the pre-tuning weights

Exit code 1 if coverage is incomplete, so it can gate evaluate.py.
"""
import argparse

from common import (VARIANT_NAMES, load_judgments, load_queries, missing_judgments,
                    pool_runs)  # also puts src/ on sys.path
import retrieval


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeat", action="store_true", help="run twice and compare rankings")
    ap.add_argument("--weights", nargs=3, type=float, metavar=("BETA", "GAMMA", "DELTA"))
    args = ap.parse_args()

    if args.weights:
        beta, gamma, delta = args.weights
        retrieval.WEIGHTS.update(beta=beta, gamma=gamma, delta=delta)
    print("Weights:", retrieval.WEIGHTS)

    queries = load_queries()
    qrels, ungraded = load_judgments()
    runs = pool_runs(queries)
    missing = missing_judgments(runs, qrels)
    pooled = sum(len({d for v in VARIANT_NAMES for d in runs[v][q]}) for q in queries)
    n_missing = sum(map(len, missing.values()))

    print("\n--- Evaluation Coverage ---")
    print("Queries:", len(queries))
    print("Pooled documents:", pooled)
    print("Ungraded CSV rows:", ungraded)
    print("Missing judgments:", n_missing)
    for qid in queries:
        if qid in missing:
            which = [v for v in VARIANT_NAMES if set(runs[v][qid]) & set(missing[qid])]
            print(f"  {qid}: {', '.join(missing[qid])}   (retrieved by {''.join(which)})")

    diffs = []
    if args.repeat:
        again = pool_runs(queries)
        diffs = [(v, q) for v in VARIANT_NAMES for q in queries if runs[v][q] != again[v][q]]
        print("\nRepeat run:", "identical rankings" if not diffs else
              f"{len(diffs)} rankings differ: {diffs}")

    if diffs:
        raise SystemExit("Evaluation ranking repeat check failed.")
    if n_missing or ungraded:
        raise SystemExit("Evaluation coverage is incomplete.")
    print("Evaluation coverage is complete.")


if __name__ == "__main__":
    main()
