import csv
import json
import random
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent.parent
ARTICLES_FILE = ROOT / "data" / "articles.json"
SAMPLE_FILE = ROOT / "eval" / "temporal_sample.csv"
GOLD_FILE = ROOT / "eval" / "temporal_gold.json"
OLD_COMMIT = "2a44161"
SAMPLE_SIZE = 500
TEMPORAL_SIZE = 50
SEED = 42

CODES = {
    "usa": "United States",
    "uk": "United Kingdom",
    "uae": "United Arab Emirates",
    "ussr": "Russia",
    "west-germany": "Germany",
    "east-germany": "Germany",
    "hong-kong": "China",
    "burma": "Myanmar",
    "kampuchea": "Cambodia",
    "zaire": "Democratic Republic of the Congo",
    "congo": "Congo-Brazzaville",
    "czechoslovakia": "Czechia",
    "yugoslavia": "Serbia",
    "swaziland": "Eswatini",
    "antigua": "Antigua and Barbuda",
    "trinidad-tobago": "Trinidad and Tobago",
    "yemen-arab-republic": "Yemen",
    "yemen-demo-republic": "Yemen",
    "us-virgin-islands": "United States",
}


def to_country(code):
    return CODES.get(code, code.replace("-", " ").title())


def load(text):
    return {a["id"]: a for a in json.loads(text)}


def score(articles, ids, cache=None):
    tp = fp = fn = 0
    for i in ids:
        a = articles[i]
        gold = {to_country(p) for p in a["places"]}
        pred = {g["country"] for g in a["georeferences"] if g["country"]}
        if cache:
            place = cache.get(a["dateline"].split(",")[0].title())
            if place and place["country"]:
                pred.add(place["country"])
        tp += len(gold & pred)
        fp += len(pred - gold)
        fn += len(gold - pred)
    p = tp / (tp + fp)
    r = tp / (tp + fn)
    return p, r, 2 * p * r / (p + r)


def context(article, text):
    full = (article["title"] + ". " + article["content"]).replace("\n", " ")
    i = full.find(text)
    if i < 0:
        return ""
    return full[max(0, i - 60):i + len(text) + 60]


def make_temporal_sample(articles):
    rows = []
    for a in articles.values():
        for t in a["temporal_expressions"]:
            rows.append([a["id"], a["date"][:10], t["text"], t["value"], t["end"], context(a, t["text"]), ""])
    rows = random.Random(SEED).sample(rows, TEMPORAL_SIZE)
    with open(SAMPLE_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "article_date", "text", "value", "end", "context", "correct"])
        writer.writerows(rows)


def temporal_accuracy():
    with open(SAMPLE_FILE, encoding="utf-8") as f:
        marks = [row["correct"].strip() for row in csv.DictReader(f)]
    done = [m for m in marks if m in ("0", "1")]
    if not done:
        return None
    return marks.count("1"), len(done)


def same(a, b):
    a = a.lower().removeprefix("the ")
    b = b.lower().removeprefix("the ")
    return a in b or b in a


def temporal_gold(articles):
    gold = json.loads(GOLD_FILE.read_text())
    total = found = correct = extracted = 0
    for i, expressions in gold.items():
        left = list(articles[i]["temporal_expressions"])
        extracted += len(left)
        for g in expressions:
            total += 1
            hits = [t for t in left if same(g["text"], t["text"])]
            if hits:
                t = min(hits, key=lambda t: abs(len(t["text"]) - len(g["text"])))
                left.remove(t)
                found += 1
                if g["value"] <= t["value"] and t["end"] <= g["end"]:
                    correct += 1
    return total, found, correct, extracted


if __name__ == "__main__":
    new = load(ARTICLES_FILE.read_text())
    old = load(subprocess.run(["git", "show", OLD_COMMIT + ":data/articles.json"],
                              cwd=ROOT, capture_output=True, check=True).stdout)

    ids = sorted(i for i, a in new.items() if a["places"])
    ids = random.Random(SEED).sample(ids, SAMPLE_SIZE)

    old_cache = json.loads((ROOT / "data" / "geocode_cache.json").read_text())
    new_cache = json.loads((ROOT / "data" / "places_cache.json").read_text())

    print("Countries vs PLACES on", SAMPLE_SIZE, "articles")
    for label, use_dateline in (("Body only", False), ("Body + dateline", True)):
        print(label)
        for name, articles, cache in (("Before fix", old, old_cache), ("After fix", new, new_cache)):
            p, r, f = score(articles, ids, cache if use_dateline else None)
            print(f"  {name:11} P={p:.3f}  R={r:.3f}  F1={f:.3f}")

    print()
    total, found, correct, extracted = temporal_gold(new)
    print("Temporal expressions in 50 hand-annotated articles:", total)
    print(f"  Found      : {found}/{total} = {found / total:.2f}")
    print(f"  Precision  : {found}/{extracted} = {found / extracted:.2f}")
    print(f"  Normalised : {correct}/{found} = {correct / found:.2f} of found, {correct / total:.2f} of all")

    print()
    if not SAMPLE_FILE.exists():
        make_temporal_sample(new)
        print("Created", SAMPLE_FILE.name, "- fill the correct column with 1 or 0")
    else:
        result = temporal_accuracy()
        if result:
            print(f"Temporal accuracy: {result[0]}/{result[1]} = {result[0] / result[1]:.2f}")
        else:
            print("Fill the correct column in", SAMPLE_FILE.name)
