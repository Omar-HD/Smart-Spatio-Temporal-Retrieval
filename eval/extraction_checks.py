"""
Task 6 - extra checks on the extraction evaluation (reads only; changes nothing).

Complements eval/extraction_eval.py with:
  1. geographic P/R/F1 on three more random 500-article samples (stability);
  2. temporal normalisation under a lenient and a strict criterion;
  3. a consistency check: do the 50 marked sample rows and the gold file still
     match the current data/articles.json?
  4. validation of the canonical fixed-region coordinates.

    python eval/extraction_checks.py
"""
import csv
import json
import random
import sys
from collections import Counter
from datetime import date

import extraction_eval as E

sys.path.insert(0, str(E.ROOT / "src"))
from fixed_regions import FIXED, fixed_name


def geo_stability(articles, cache):
    ids = sorted(i for i, a in articles.items() if a["places"])
    sample = random.Random(E.SEED).sample(ids, E.SAMPLE_SIZE)
    print("Geography, primary 500-article sample (seed 42)")
    for label, data_cache in (("Title/body only", None), ("Title/body + dateline", cache)):
        p, r, f = E.score(articles, sample, data_cache)
        print(f"  {label}: P={p:.3f}  R={r:.3f}  F1={f:.3f}")
    print("Geography, title/body + dateline, other random 500-article samples")
    for seed in (1, 2, 3):
        p, r, f = E.score(articles, random.Random(seed).sample(ids, E.SAMPLE_SIZE), cache)
        print(f"  seed {seed}: P={p:.3f}  R={r:.3f}  F1={f:.3f}")


def temporal_strict(articles):
    gold = json.loads(E.GOLD_FILE.read_text())
    if len(gold) != 50:
        raise ValueError("Expected 50 gold articles")
    for i, expressions in gold.items():
        article = articles[i]
        text = (article["title"] + ". " + article["content"]).casefold()
        for name, count in Counter(g["text"].casefold() for g in expressions).items():
            if text.count(name) < count:
                raise ValueError(f"Gold text missing in article {i}: {name}")
        for g in expressions:
            start, end = date.fromisoformat(g["value"]), date.fromisoformat(g["end"])
            if start > end:
                raise ValueError(f"Reversed gold interval in article {i}: {g}")
    print("\nGold file: 50 articles, annotation surface counts and ISO intervals checked.")
    total = found = extracted = inside = same_start = exact = collapsed = 0
    for i, expressions in gold.items():
        left = list(articles[i]["temporal_expressions"])
        extracted += len(left)
        for g in expressions:
            total += 1
            hits = [t for t in left if E.same(g["text"], t["text"])]
            if not hits:
                continue
            t = min(hits, key=lambda t: abs(len(t["text"]) - len(g["text"])))
            left.remove(t)
            found += 1
            inside += g["value"] <= t["value"] <= t["end"] <= g["end"]
            same_start += t["value"] == g["value"]
            exact += (t["value"], t["end"]) == (g["value"], g["end"])
            collapsed += g["value"] != g["end"] and t["value"] == t["end"]
    print(f"\nTemporal, 50 articles in the supplied gold annotations ({total} gold expressions, {extracted} extracted)")
    print(f"  Detection   P={found / extracted:.2f}  R={found / total:.2f}  "
          f"F1={2 * found / (total + extracted):.2f}")
    print(f"  Normalisation of the {found} matched expressions:")
    print(f"    lenient (inside the gold range) {inside}/{found} = {inside / found:.2f}")
    print(f"    same start date                 {same_start}/{found} = {same_start / found:.2f}")
    print(f"    strict (exact start and end)    {exact}/{found} = {exact / found:.2f}")
    print(f"  Gold periods (month, week, quarter) returned as a single day: {collapsed}")


def sample_checks(articles):
    with open(E.SAMPLE_FILE, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    current = sum(any((t["text"], t["value"], t["end"]) == (r["text"], r["value"], r["end"])
                      for t in articles[r["id"]]["temporal_expressions"]) for r in rows)
    if len(rows) != 50 or current != len(rows) or any(r["correct"] not in ("0", "1") for r in rows):
        raise ValueError("The 50-row marked sample must match the corpus and have valid 0/1 marks")
    ones = sum(r["correct"] == "1" for r in rows)
    periods = sum(r["correct"] == "1" and r["value"] == r["end"] and is_period(r["text"]) for r in rows)
    print(f"\nSupplied annotated sample ({len(rows)} rows): {current} still match articles.json")
    print(f"  marked correct (anchor date right)        {ones}/{len(rows)} = {ones / len(rows):.2f}")
    print(f"  of these, a month or week stored as 1 day {periods}")
    print(f"  marked correct minus collapsed periods     {ones - periods}/{len(rows)} = "
          f"{(ones - periods) / len(rows):.2f}")


def is_period(text):
    """'April', 'OCTOBER 1986', 'June 1985', 'last week' - not 'February 23'."""
    words = text.lower().replace("'s", "").split()
    if words[:2] in (["last", "week"], ["this", "week"], ["next", "week"]):
        return True
    months = [m.lower() for m in E.MONTHS_FULL]
    return bool(words) and words[0] in months and (len(words) == 1 or
                                                   (len(words) == 2 and len(words[1]) == 4))


def check_fixed_regions(articles, cache):
    errors = []
    regions = 0
    for a in articles.values():
        for g in a["georeferences"]:
            name = fixed_name(g["text"])
            if name:
                regions += 1
                point = FIXED[name]
                if (g["country"] != point["country"] or
                        g["location"] != {"lat": point["lat"], "lon": point["lon"]}):
                    errors.append(f"article {a['id']}: {g['text']}")
    for name, point in cache.items():
        canonical = fixed_name(name)
        if canonical and point != FIXED[canonical]:
            errors.append(f"cache: {name}")
    print(f"\nFixed region mentions: {regions}; inconsistent coordinates/cache entries: {len(errors)}")
    if errors:
        raise SystemExit("Fixed region check failed: " + ", ".join(errors[:5]))


if __name__ == "__main__":
    E.MONTHS_FULL = ("January", "February", "March", "April", "May", "June", "July",
                     "August", "September", "October", "November", "December")
    articles = E.load(E.ARTICLES_FILE.read_text())
    cache = json.loads((E.ROOT / "data" / "places_cache.json").read_text())
    geo_stability(articles, cache)
    temporal_strict(articles)
    sample_checks(articles)
    check_fixed_regions(articles, cache)
