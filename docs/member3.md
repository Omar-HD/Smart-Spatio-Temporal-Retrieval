# Member 3 — Ranked Retrieval & Semantic Search (Ghaith Fouqhaa)

Task 5b (ranked spatio-temporal retrieval) and the retrieval part of Task 6.

## Files

| File | What it does |
|---|---|
| `src/embed.py` | Embeds title + content with `all-MiniLM-L6-v2` (384 dims), caches them in `data/embeddings.npy`, writes them into `content_vector` |
| `src/query_parser.py` | Query time → date range, query place → coordinates, reusing Member 1's extractors (`extract.find_place`, `extract.get_dates`) |
| `src/retrieval.py` | The four signals, variants A/B/C/D, `search()` |
| `src/search_api.py` | `GET /api/search`, included by `src/api.py` |
| `eval/queries.json` | 15 test queries (Q1–Q15) + 3 training queries (T1–T3) |
| `eval/metrics.py` | P@10, AP/MAP, nDCG@10 |
| `eval/pool.py` | Top-20 of every variant → merged into `eval/judgments.csv`; never changes an existing grade |
| `eval/review_sheet.py` | Full article text for every ungraded pair → `eval/review_sheet.md` (reading aid only) |
| `eval/coverage.py` | Checks that every pooled pair has a grade (`--repeat`: reproducibility) |
| `eval/tune.py` | Picks the weights on T1–T3 only |
| `eval/evaluate.py` | Final tables → `eval/results.md`; refuses to run while pairs are unjudged |
| `tests/test_retrieval.py`, `tests/test_eval.py` | Unit tests (no Elasticsearch needed) |
| `tests/test_search_api.py` | API tests (need the populated index) |

## Run order

```bash
docker compose up -d
python src/indexer.py          # recreates the index -> always run embed.py after it
python src/embed.py            # ~10 min the first time, seconds afterwards (cache)
python src/retrieval.py A      # top-10 of Q1..Q5, BM25 only
python src/retrieval.py D      # top-10 of Q1..Q5, all four signals
python -m uvicorn src.api:app --port 8001   # then /docs or /api/search?text=...
python -m unittest tests.test_retrieval tests.test_search_api
```

Evaluation (the order matters):

```bash
python eval/pool.py            # 1. pool with the default weights; the team grades (0/1/2)
python eval/tune.py            # 2. best weights on T1..T3 -> copy into WEIGHTS in src/retrieval.py
cp eval/judgments.csv ~/judgments_backup.csv
python eval/pool.py            # 3. RE-POOL with the final weights: adds only the new pairs
python eval/review_sheet.py    # 4. read the new articles, grade them by hand in judgments.csv
python eval/coverage.py        # 5. must print "Evaluation coverage is complete."
python eval/evaluate.py        # 6. -> eval/results.md (tables for the report)
```

For the already tuned, integrated project, keep the committed weights fixed (do not rerun tune.py). Start at step 3 after rebuilding the index if the dataset changed. On Windows back up the CSV with Copy-Item.

Step 3 is needed because changing the weights changes the top-20 of B, C and D:
documents retrieved only with the final weights were never graded, and an ungraded
document would silently count as not relevant.

## API contract (for the frontend)

`GET /api/search?text=&time=&place=&variant=D&size=10` — any of text/time/place may be
empty, but not all three (422). `variant` is A, B, C or D.

```json
{
  "query": {"text": "oil prices OPEC", "time": "last week of March 1987", "place": "Persian Gulf",
            "variant": "D", "size": 10,
            "time_range": {"gte": "1987-03-25", "lte": "1987-03-31"},
            "point": {"lat": 26.0, "lon": 52.0}},
  "results": [{"id": "1234", "score": 31.2, "title": "...", "date": "1987-03-27T10:15:00",
               "dateline": "KUWAIT, March 27", "places": ["kuwait"],
               "geopoint": {"lat": 29.3, "lon": 47.9}, "geopoint_source": "dateline"}]
}
```

## Ranking function

score(d, q) = α·BM25 + β·cos + γ·time_decay + δ·geo_decay

| Signal | Elasticsearch | Notes |
|---|---|---|
| BM25 | `multi_match` on `title^3`, `content` | title counts 3× |
| Semantic | `knn` query on `content_vector`, k=100 | score = (1 + cos) / 2, in [0, 1] |
| Recency | `gauss` on `date`, scale 7d, offset = half the query period | every day inside the period scores 1 |
| Localization | `gauss` on `geopoint`, scale 500km | `exists` filter: ES would give docs **without** a geopoint a perfect 1 |

`function_score` with `score_mode: sum` and `boost_mode: sum` adds the parts.
BM25 is unbounded (≈5–40) while the other three are in [0, 1], so β, γ, δ are larger than α.
Missing parts of the query are left out; an empty text becomes `match_all`
(Q5 is ranked by time and place only).

Query times are periods: "February 1987" → the whole month, "last week of March 1987" →
25–31 March. Other expressions go through Member 1's `get_dates` (spaCy + dateparser),
with relative dates resolved against 20 Oct 1987, the end of the collection.

## Evaluation protocol

- Pool: union of the top-20 of A, B, C, D per query.
- Grades: 0 = not relevant, 1 = partly, 2 = fully relevant to text, time and place.
- P@10 and MAP count grade ≥ 1 as relevant; nDCG@10 uses the grades 0/1/2 (linear gains). MAP uses top-20 rankings and all known judged relevant documents per query.
- Weights are tuned on T1–T3 only and kept fixed for Q1–Q15.
- After tuning, the pool must be extended with the final weights' top-20. Run
  the coverage check and manually judge all new pairs before reporting 100% coverage.
- Ties in the returned scores are broken by article id. Approximate kNN candidate selection, index builds and model/library versions can still vary; verify the pool on the final machine using coverage.py --repeat.

## Notes

- The collection only has articles from 26 Feb, March, April, June
  (1, 2, 15, 16, 18, 19, 29) and 19–20 October 1987; the queries use these periods.
- The old `geocode_cache.json` mapped "Soviet Union" to Austria. The corrected
  extractor maps it to Russia using `places_cache.json` (a modern-country
  approximation, not an exact historical boundary). Persian Gulf now uses
  the fixed representative point (26.0, 52.0). Recheck retrieval evaluation
  against the corrected data and manually review newly pooled results.
- On macOS the model runs on the CPU: the MPS (GPU) backend crashed on this machine.
