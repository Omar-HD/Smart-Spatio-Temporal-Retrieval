"""
Member 3 - Step 1: generate sentence embeddings and fill the content_vector field.

Run AFTER src/indexer.py (the indexer recreates the index, which wipes the vectors):
    python src/embed.py

The vectors are cached in data/embeddings.npy, so re-running after a re-index
only re-uploads them (seconds) instead of re-computing them (minutes).
"""
import json
from pathlib import Path

import numpy as np
from elasticsearch import helpers

# Works both as a script (python src/embed.py) and inside the API package (src.embed).
try:
    from .create_index import INDEX, es
except ImportError:
    from create_index import INDEX, es

ROOT = Path(__file__).parent.parent
ARTICLES_FILE = ROOT / "data" / "articles.json"
VECTORS_FILE = ROOT / "data" / "embeddings.npy"
IDS_FILE = ROOT / "data" / "embedding_ids.json"

MODEL_NAME = "all-MiniLM-L6-v2"   # 384 dimensions = "dims" in the mapping

_model = None


def get_model():
    """Load the model once, on first use (so importing this file is cheap).
    retrieval.py uses the same model to embed queries.
    device="cpu": the Mac GPU backend (MPS) crashes on some macOS versions; CPU is stable."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(MODEL_NAME, device="cpu")
    return _model


def article_text(article):
    """The text we embed: title + content (BRIEF articles have a title only)."""
    title = article.get("title", "")
    content = article.get("content", "")
    return f"{title}. {content}" if content else title


def embed(texts):
    """Turn a list of strings into unit-length vectors (so dot product = cosine)."""
    return get_model().encode(
        texts,
        batch_size=64,
        normalize_embeddings=True,
        show_progress_bar=True,
    )


def load_or_compute(articles):
    """Reuse the cached vectors if they belong to the same articles, otherwise compute them."""
    ids = [a["id"] for a in articles]
    if VECTORS_FILE.exists() and IDS_FILE.exists():
        if json.loads(IDS_FILE.read_text()) == ids:
            print("Using cached vectors from", VECTORS_FILE.name)
            return np.load(VECTORS_FILE)

    print(f"Computing {len(articles)} embeddings with {MODEL_NAME} ...")
    vectors = embed([article_text(a) for a in articles])
    np.save(VECTORS_FILE, vectors)
    IDS_FILE.write_text(json.dumps(ids))
    return vectors


def upload(articles, vectors):
    """Partial update: add content_vector to documents that are already indexed."""
    actions = (
        {
            "_op_type": "update",
            "_index": INDEX,
            "_id": a["id"],
            "doc": {"content_vector": v.tolist()},
        }
        for a, v in zip(articles, vectors)
    )
    ok, errors = helpers.bulk(es, actions, chunk_size=500, raise_on_error=False)
    es.indices.refresh(index=INDEX)
    return ok, errors


def check():
    """Print how many docs have a vector, and run one semantic test query."""
    with_vector = es.count(index=INDEX, query={"exists": {"field": "content_vector"}})["count"]
    total = es.count(index=INDEX)["count"]
    print(f"Docs with content_vector: {with_vector} / {total}")

    query = "cocoa harvest in Brazil"
    result = es.search(
        index=INDEX,
        knn={
            "field": "content_vector",
            "query_vector": embed([query])[0].tolist(),
            "k": 5,
            "num_candidates": 100,
        },
        source=["title"],
    )
    print(f"\nTop-5 semantic results for '{query}':")
    for hit in result["hits"]["hits"]:
        print(f"  {hit['_score']:.3f}  {hit['_source']['title']}")


def load_articles():
    """Embeddings need only id, title and content: use Member 1's articles.json
    (the same file indexer.py loads), so ids and order match the index."""
    return json.loads(ARTICLES_FILE.read_text())


if __name__ == "__main__":
    articles = load_articles()
    vectors = load_or_compute(articles)
    print("Vectors shape:", vectors.shape)          # expected (21578, 384)

    ok, errors = upload(articles, vectors)
    print("Updated:", ok, "| Errors:", len(errors))
    for e in errors[:5]:
        print("  ", e)

    check()
