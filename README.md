# Smart Spatio-Temporal Document Retrieval

Search engine over the Reuters-21578 collection (21,578 news articles from 1987) that ranks results by **what** (keywords), **when** (dates) and **where** (places).
Built with Python, FastAPI, Elasticsearch, spaCy, dateparser, geopy and Sentence Transformers; the browser UI uses HTML, CSS, JavaScript, Leaflet and Canvas.

Dataset: Reuters-21578, Distribution 1.0 (free for research and teaching only).

## Project structure

```
docker-compose.yml          Elasticsearch 9.5.5 + Kibana 9.5.5
.env                        Elastic stack version
requirements.txt            Python packages (includes the spaCy model)
mapping/
  reuters_index.json        index settings, analyzers and field mappings
src/
  parser.py                 Task 1: reads the .sgm files into clean articles
  extract.py                Task 2: extracts dates and places, geocodes them, picks a geopoint
  create_index.py           Task 3: creates the index and tests the analyzers
  indexer.py                Task 4: bulk-loads the articles into Elasticsearch
  autocomplete.py           Task 5a: fuzzy title suggestions
  embed.py                  Task 5b: generates and uploads document vectors
  query_parser.py           Task 5b: shared time/place normalization
  retrieval.py              Task 5b: four-signal ranking
  georeferences.py          Task 5c: most-mentioned places
  timeline.py               Task 5d: daily document histogram
  api.py, search_api.py     REST endpoints and frontend hosting
frontend/                   interactive search, map, timeline
eval/                       extraction and retrieval evaluation
tests/                      unit and integration tests
data/
  data-project-IR/          raw files reut2-000.sgm ... reut2-021.sgm
  articles.json             output of extract.py
  places_cache.json         corrected cache used by extract.py
  geocode_cache.json        original cache retained for comparison
```

If `data/data-project-IR` is missing, download the dataset from
https://archive.ics.uci.edu/dataset/137/reuters+21578+text+categorization+collection
and put the `.sgm` files in that folder.

## Requirements

- Python 3.12
- Docker Desktop (with WSL 2 on Windows)
- About 4 GB of free RAM

## Setup

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
docker compose up -d
```

Wait until `docker compose ps` shows `ir-es` as healthy.
Elasticsearch runs on http://localhost:9200 and Kibana on http://localhost:5601.

## Run

All commands are run from the project root.

```
python src/parser.py          # optional: prints parsing statistics
python src/extract.py         # rebuild extracted data from raw .sgm files (optional with committed articles.json)
python src/indexer.py         # recreates the index and loads all articles
python src/embed.py           # fills content_vector (run after every indexer.py)
```

Expected result of `indexer.py`:

```
Indexed      : 21578
Errors       : 0
Docs in index: 21578
```

Expected embedding coverage: 21,578 of 21,578 documents, 384 dimensions each.
The model is downloaded on its first use. Local vector files in `data/` are
cached and ignored by Git. Rerun embeddings after rebuilding the index; do not
run the indexer again after embedding unless you intend to replace the index.

## Web application and tests

With the populated index running:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
python -m uvicorn src.api:app --host 127.0.0.1 --port 8001
```

Open http://127.0.0.1:8001/ for the application; API documentation is at
http://127.0.0.1:8001/docs. See [frontend/README.md](frontend/README.md).
If you set `HF_HOME` to a custom model cache, set it in the terminal used
to run tests or the API as well.

When finished, stop the API with Ctrl+C and run `docker compose stop`.
The index persists in its Docker volume; restart with `docker compose up -d`.

## Ranked retrieval and evaluation (Task 5b, Task 6)

`GET /api/search?text=&time=&place=&variant=D` ranks articles with BM25, semantic
similarity, recency and localization; variants A–D switch signals on and off.
See [docs/member3.md](docs/member3.md) for the ranking function, the API contract
and the evaluation steps. The integrated project uses fixed tuned weights; do not
retune on the test queries. After ranking or geocoding changes, back up
`eval/judgments.csv` before running:

```powershell
python eval/pool.py
python eval/review_sheet.py
# Manually grade the new rows in eval/judgments.csv (0, 1, or 2).
python eval/coverage.py --repeat
python eval/evaluate.py
```

Only use updated `eval/results.md` if coverage is complete and the grades were
reviewed. Extraction results and limitations: [eval/extraction_results.md](eval/extraction_results.md).

## Notes

- Elasticsearch security is disabled for local development only; ports are bound to 127.0.0.1.
- Geocoding uses the free Nominatim service (1 request per second); every place name is looked up once and cached.
- On Windows, use `python -m pip` instead of `pip`.
