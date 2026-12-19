"""
Member 3 - Task 6, step 2: pick the weights on the TRAINING queries only.

Tries every combination in the grid below for variant D, scores each with the
mean nDCG@10 on T1..T3, and prints the best. Copy the winner into WEIGHTS in
src/retrieval.py, then keep it fixed for evaluate.py (handout, Task 5b).

    python eval/tune.py
"""
import itertools

from common import load_judgments, load_queries, run_variant  # also puts src/ on sys.path
import retrieval
from metrics import evaluate_run

GRID = {
    "beta": [0, 5, 10, 20],
    "gamma": [0, 2, 5, 10],
    "delta": [0, 2, 5, 10],
}


def main():
    queries = load_queries("train")
    qrels, _ = load_judgments()
    if not any(qid in qrels for qid in queries):
        print("No judgments for the training queries yet: run pool.py and grade T1..T3 first.")
        return

    original = dict(retrieval.WEIGHTS)
    results = []
    for beta, gamma, delta in itertools.product(GRID["beta"], GRID["gamma"], GRID["delta"]):
        retrieval.WEIGHTS.update(beta=beta, gamma=gamma, delta=delta)
        _, mean = evaluate_run(run_variant(queries, "D"), qrels)
        results.append((mean["nDCG@10"], mean["MAP"], beta, gamma, delta))
    retrieval.WEIGHTS.update(original)

    results.sort(reverse=True)
    print("nDCG@10   MAP    beta gamma delta")
    for ndcg, map_, b, g, d in results[:10]:
        print(f"{ndcg:.3f}   {map_:.3f}   {b:>4} {g:>5} {d:>5}")
    best = results[0]
    print(f"\nBest: beta={best[2]}, gamma={best[3]}, delta={best[4]}  -> put these in WEIGHTS")


if __name__ == "__main__":
    main()
