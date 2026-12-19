"""
Member 3 - Task 6: retrieval measures.

Judgments are graded 0/1/2 (0 = not relevant, 1 = partly, 2 = fully).
- Precision@k and MAP need a yes/no answer: grade >= 1 counts as relevant.
- nDCG@k uses the grades themselves, so a "fully relevant" document at the top
  is worth more than a "partly relevant" one.

`ranking` = list of doc ids in the order the system returned them.
`qrels`   = {doc_id: grade} for one query (unjudged docs count as 0).
"""
import math

RELEVANT = 1   # minimum grade that counts as relevant for P@k and MAP


def precision_at_k(ranking, qrels, k=10):
    """Fraction of the top-k results that are relevant."""
    top = ranking[:k]
    hits = sum(1 for d in top if qrels.get(d, 0) >= RELEVANT)
    return hits / k


def average_precision(ranking, qrels):
    """Mean of the precision values at each rank where a relevant doc appears,
    divided by ALL relevant docs known for the query (also the ones we missed)."""
    total_relevant = sum(1 for g in qrels.values() if g >= RELEVANT)
    if total_relevant == 0:
        return 0.0
    hits, score = 0, 0.0
    for rank, d in enumerate(ranking, 1):
        if qrels.get(d, 0) >= RELEVANT:
            hits += 1
            score += hits / rank
    return score / total_relevant


def dcg(grades):
    """Discounted cumulative gain: a grade at rank r is divided by log2(r + 1)."""
    return sum(g / math.log2(r + 1) for r, g in enumerate(grades, 1))


def ndcg_at_k(ranking, qrels, k=10):
    """DCG of our top-k divided by the DCG of the best possible top-k."""
    gains = [qrels.get(d, 0) for d in ranking[:k]]
    ideal = sorted(qrels.values(), reverse=True)[:k]
    best = dcg(ideal)
    return dcg(gains) / best if best > 0 else 0.0


def evaluate_run(run, qrels_all, k=10):
    """run = {qid: [doc ids]}, qrels_all = {qid: {doc_id: grade}}.
    Returns per-query scores and the mean over queries (MAP = mean of AP)."""
    per_query = {}
    for qid, ranking in run.items():
        qrels = qrels_all.get(qid, {})
        per_query[qid] = {
            "P@10": precision_at_k(ranking, qrels, k),
            "AP": average_precision(ranking, qrels),
            "nDCG@10": ndcg_at_k(ranking, qrels, k),
        }
    n = len(per_query) or 1
    mean = {
        "P@10": sum(s["P@10"] for s in per_query.values()) / n,
        "MAP": sum(s["AP"] for s in per_query.values()) / n,
        "nDCG@10": sum(s["nDCG@10"] for s in per_query.values()) / n,
    }
    return per_query, mean
