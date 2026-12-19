# Smart Spatio-Temporal Document Retrieval

Search engine over the Reuters-21578 collection (21,578 news articles from 1987) that ranks results by **what** (keywords), **when** (dates) and **where** (places).
Built with Python, Elasticsearch, spaCy, dateparser and geopy.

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
data/
  data-project-IR/          raw files reut2-000.sgm ... reut2-021.sgm
  articles.json             output of extract.py
  geocode_cache.json        geocoding cache (place name -> coordinates)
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
python src/extract.py         # only if data/articles.json is missing (about 15 min with the cache)
python src/create_index.py    # creates the index and prints analyzer tests
python src/indexer.py         # loads all articles into the index
python src/embed.py           # fills content_vector (run after every indexer.py)
```

Expected result of `indexer.py`:

```
Indexed      : 21578
Errors       : 0
Docs in index: 21578
```

## Ranked retrieval and evaluation (Task 5b, Task 6)

`GET /api/search?text=&time=&place=&variant=D` ranks articles with BM25, semantic
similarity, recency and localization; variants A–D switch signals on and off.
See [docs/member3.md](docs/member3.md) for the ranking function, the API contract
and the evaluation steps (`eval/pool.py`, `eval/tune.py`, `eval/evaluate.py`).

## Notes

- Elasticsearch security is disabled for local development only; ports are bound to 127.0.0.1.
- Geocoding uses the free Nominatim service (1 request per second); every place name is looked up once and cached.
- On Windows, use `python -m pip` instead of `pip`.
