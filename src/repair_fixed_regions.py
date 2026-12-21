"""Repair cached fixed-region coordinates without rerunning NLP.

The affected registered records in the December 20 dataset use dateline
geopoints. Their representative locations, text, timestamps and embeddings
must not change. Abort if a different dataset needs a more general repair.

Run from the project root:
    python src/repair_fixed_regions.py           # preview only
    python src/repair_fixed_regions.py --apply   # repair stored JSON and cache
"""
import argparse
import json
from pathlib import Path

try:
    from .fixed_regions import FIXED, fixed_name
except ImportError:
    from fixed_regions import FIXED, fixed_name

ROOT = Path(__file__).resolve().parents[1]
ARTICLES = ROOT / "data" / "articles.json"
CACHE = ROOT / "data" / "places_cache.json"


def repair(articles, cache):
    changes = []
    cache_changes = []
    for article in articles:
        for mention in article["georeferences"]:
            name = fixed_name(mention["text"])
            if not name:
                continue
            point = FIXED[name]
            location = {"lat": point["lat"], "lon": point["lon"]}
            if mention["country"] == point["country"] and mention["location"] == location:
                continue
            # This targeted repair deliberately leaves representative geopoints
            # unchanged. A non-dateline record needs individual review.
            if article["geopoint_source"] != "dateline":
                raise ValueError(f"Review article {article['id']} before repair: non-dateline geopoint")
            changes.append((article["id"], mention, point, location))

    for name in sorted(set(cache) | set(FIXED)):
        canonical = fixed_name(name)
        if canonical and cache.get(name) != FIXED[canonical]:
            cache_changes.append((name, FIXED[canonical]))

    for _, mention, point, location in changes:
        mention["country"] = point["country"]
        mention["location"] = location
    for name, point in cache_changes:
        cache[name] = dict(point)

    return len(changes), len({id_ for id_, *_ in changes}), len(cache_changes)


def write_json(path, value):
    temp = path.with_name(path.name + ".repair.tmp")
    temp.write_text(json.dumps(value), encoding="utf-8")
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    articles = json.loads(ARTICLES.read_text(encoding="utf-8"))
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    if len(articles) != 21578 or len({a["id"] for a in articles}) != 21578:
        raise SystemExit("Expected all 21,578 unique Reuters articles.")
    mentions, docs, cache_entries = repair(articles, cache)
    print(f"Region mentions to correct: {mentions}")
    print(f"Affected documents: {docs}")
    print(f"Cache entries to correct: {cache_entries}")
    print("Representative geopoints, titles, content and dates unchanged.")
    if args.apply:
        if mentions:
            write_json(ARTICLES, articles)
        if cache_entries:
            write_json(CACHE, cache)
        print("Repair applied. Rebuild the index and upload cached embeddings.")
    else:
        print("Preview only. Use --apply to write the repair.")


if __name__ == "__main__":
    main()
