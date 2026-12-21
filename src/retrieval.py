"""
Member 3 - Task 5b: ranked spatio-temporal retrieval.

    score(d, q) = alpha*BM25 + beta*cos + gamma*time_decay + delta*geo_decay

Variants (Task 6):
    A  BM25 only
    B  BM25 + semantic
    C  BM25 + recency + localization
    D  all four signals (final system)

Usage:
    python src/retrieval.py            # top-10 of Q1..Q5 with variant D
    python src/retrieval.py A          # same with variant A
"""
import sys
from datetime import date
from functools import lru_cache

# Works both as a script (python src/retrieval.py) and inside the API package (src.retrieval).
try:
    from .query_parser import parse_place, parse_time
except ImportError:
    from query_parser import parse_place, parse_time

# Weights and decay scales. Tune them on a few training queries, then keep them
# FIXED for the evaluation (handout, Task 5b).
WEIGHTS = {
    "alpha": 1.0,    # BM25 (unbounded, usually 5..40)
    "beta": 20.0,    # semantic: knn score is in [0, 1]
    "gamma": 2.0,    # time decay is in [0, 1]
    "delta": 5.0,    # geo decay is in [0, 1]
}
TIME_SCALE = "7d"      # sigma_t: 7 days away from the query period -> score 0.5
GEO_SCALE = "500km"    # sigma_g: 500 km away from the query place  -> score 0.5

KNN_K = 100
KNN_CANDIDATES = 500

VARIANTS = {
    "A": {"semantic": False, "spatiotemporal": False},
    "B": {"semantic": True,  "spatiotemporal": False},
    "C": {"semantic": False, "spatiotemporal": True},
    "D": {"semantic": True,  "spatiotemporal": True},
}


# ---------- the four signals ----------

def lexical_clause(text):
    """Signal 1: BM25 over title and content, title counts 3x."""
    return {
        "multi_match": {
            "query": text,
            "fields": ["title^3", "content"],
            "boost": WEIGHTS["alpha"],
        }
    }


def semantic_clause(query_vector):
    """Signal 2: cosine similarity with content_vector (kNN inside the query)."""
    return {
        "knn": {
            "field": "content_vector",
            "query_vector": query_vector,
            "k": KNN_K,
            "num_candidates": KNN_CANDIDATES,
            "boost": WEIGHTS["beta"],
        }
    }


def time_function(time_range):
    """Signal 3: Gaussian decay on date, centred on the middle of the query period.
    offset = half the period, so every day inside the period gets the full score."""
    start = date.fromisoformat(time_range["gte"])
    end = date.fromisoformat(time_range["lte"])
    middle = start + (end - start) / 2
    half_days = (end - start).days // 2
    return {
        "gauss": {
            "date": {
                "origin": middle.isoformat() + "T00:00:00",
                "offset": f"{half_days}d",
                "scale": TIME_SCALE,
            }
        },
        "weight": WEIGHTS["gamma"],
    }


def geo_function(point):
    """Signal 4: Gaussian decay on geopoint, centred on the query place.
    The exists filter matters: ES gives a decay score of 1 to documents
    WITHOUT the field, so they would look like perfect matches."""
    return {
        "filter": {"exists": {"field": "geopoint"}},
        "gauss": {"geopoint": {"origin": point, "scale": GEO_SCALE}},
        "weight": WEIGHTS["delta"],
    }


# ---------- putting them together ----------

def build_query(text, time_range, point, variant, query_vector=None):
    """Build the Elasticsearch query for one (text, time, place) tuple and one variant."""
    cfg = VARIANTS[variant]
    has_text = bool(text and text.strip())

    # what + meaning
    should = []
    if has_text:
        should.append(lexical_clause(text))
        if cfg["semantic"] and query_vector is not None:
            should.append(semantic_clause(query_vector))
    base = {"bool": {"should": should}} if should else {"match_all": {}}

    # when + where
    functions = []
    if cfg["spatiotemporal"]:
        if time_range:
            functions.append(time_function(time_range))
        if point:
            functions.append(geo_function(point))

    if not functions:
        return base
    return {
        "function_score": {
            "query": base,
            "functions": functions,
            "score_mode": "sum",   # gamma*time + delta*geo
            "boost_mode": "sum",   # + (alpha*BM25 + beta*cos)
        }
    }


@lru_cache(maxsize=256)
def embed_query(text):
    """Same model as the documents. Cached, so evaluation/tuning embed each query once."""
    try:
        from .embed import embed
    except ImportError:
        from embed import embed
    return embed([text])[0].tolist()


def search(text="", time="", place="", variant="D", size=10):
    """Main entry point (the API endpoint calls this).
    Returns {"query": {...parsed...}, "results": [...]}"""
    try:
        from .create_index import INDEX, es
    except ImportError:
        from create_index import INDEX, es

    time_range = parse_time(time)
    point = parse_place(place)
    vector = None
    if VARIANTS[variant]["semantic"] and text and text.strip():
        vector = embed_query(text)

    query = build_query(text, time_range, point, variant, vector)
    response = es.search(
        index=INDEX,
        query=query,
        size=size,
        # Equal scores are ordered by article id, so ties come out the same on
        # every machine and after every re-index (otherwise Lucene's internal
        # doc order decides, and the evaluation pool is not reproducible).
        sort=[{"_score": "desc"}, {"id": "asc"}],
        source=["title", "date", "dateline", "places", "geopoint", "geopoint_source"],
    )
    results = [
        {"id": h["_id"], "score": round(h["_score"], 3), **h["_source"]}
        for h in response["hits"]["hits"]
    ]
    return {
        "query": {"text": text, "time": time, "place": place, "variant": variant,
                  "time_range": time_range, "point": point},
        "results": results,
    }


SAMPLE_QUERIES = {
    "Q1": ("cocoa harvest", "February 1987", "Brazil"),
    "Q2": ("oil prices OPEC", "last week of March 1987", "Persian Gulf"),
    "Q3": ("interest rates", "", "Tokyo"),
    "Q4": ("grain exports", "April 1987", ""),
    "Q5": ("", "15 June 1987", "London"),
}


if __name__ == "__main__":
    variant = sys.argv[1].upper() if len(sys.argv) > 1 else "D"
    for qid, (text, time, place) in SAMPLE_QUERIES.items():
        out = search(text, time, place, variant)
        q = out["query"]
        print(f"\n=== {qid} [{variant}] text={text!r} time={time!r} place={place!r}")
        print(f"    time_range={q['time_range']}  point={q['point']}")
        for rank, r in enumerate(out["results"], 1):
            print(f"{rank:2}. {r['score']:7.3f}  {r['date'][:10]}  {r['title'][:60]}")
