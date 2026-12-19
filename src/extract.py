import json
import re
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import dateparser
import spacy
from geopy.extra.rate_limiter import RateLimiter
from geopy.geocoders import Nominatim

from parser import read_articles

LIMIT = None

ROOT = Path(__file__).parent.parent
CACHE_FILE = ROOT / "data" / "geocode_cache.json"
OUTPUT_FILE = ROOT / "data" / "articles.json"

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
PARTS = {"early": 5, "mid": 15, "late": 25}
YEAR_PARTS = {"early": 2, "mid": 6, "late": 11}
WEEK_RE = re.compile(r"week end(?:ed|ing) (.+)", re.I)

nlp = spacy.load("en_core_web_lg")
geocode = RateLimiter(Nominatim(user_agent="ir-project-reuters", timeout=10).geocode, min_delay_seconds=1)

cache = {}
if CACHE_FILE.exists():
    cache = json.loads(CACHE_FILE.read_text())


def find_place(name):
    if name not in cache:
        loc = geocode(name, language="en", addressdetails=True)
        if loc:
            cache[name] = {
                "lat": loc.latitude,
                "lon": loc.longitude,
                "country": loc.raw["address"].get("country"),
            }
        else:
            cache[name] = None
        CACHE_FILE.write_text(json.dumps(cache))
    return cache[name]


def to_date(text, base):
    d = dateparser.parse(text, settings={"RELATIVE_BASE": base, "PREFER_DAY_OF_MONTH": "first"})
    if d and 1900 <= d.year <= 2000:
        return d
    return None


def get_dates(doc, base):
    dates = []
    for ent in doc.ents:
        if ent.label_ != "DATE":
            continue
        text = ent.text
        is_year = text.isdigit() and len(text) == 4
        if not is_year and not any(c.isalpha() for c in text):
            continue

        words = text.split()
        week = WEEK_RE.search(text)
        start = end = None

        if week:
            end = to_date(week.group(1), base)
            if end:
                start = end - timedelta(days=6)
        elif words[0].lower() in PARTS and len(words) > 1:
            part = words[0].lower()
            rest = " ".join(words[1:])
            start = to_date(rest, base)
            if start and ("year" in rest.lower() or rest.isdigit()):
                start = end = start.replace(month=YEAR_PARTS[part], day=1)
            elif start:
                start = end = start.replace(day=PARTS[part])
        else:
            start = end = to_date(text, base)

        if start:
            dates.append({
                "text": text,
                "value": start.strftime("%Y-%m-%d"),
                "end": end.strftime("%Y-%m-%d"),
            })
    return dates


def get_places(doc):
    places = []
    for ent in doc.ents:
        if ent.label_ not in ("GPE", "LOC", "FAC"):
            continue
        words = ent.text.split()
        if words[-1].rstrip(".").title() in MONTHS:
            words = words[:-1]
        name = " ".join(words)
        if not name:
            continue
        p = find_place(name)
        if p:
            places.append({
                "text": name,
                "country": p["country"],
                "location": {"lat": p["lat"], "lon": p["lon"]},
            })
    return places


def get_geopoint(article):
    city = article["dateline"].split(",")[0].title()
    if city and find_place(city):
        return find_place(city), "dateline"
    if article["georeferences"]:
        top = Counter(g["text"] for g in article["georeferences"]).most_common(1)[0][0]
        return find_place(top), "body"
    if article["places"]:
        country = find_place(article["places"][0].replace("-", " "))
        if country:
            return country, "places"
    return None, "none"


def extract(article, doc):
    base = datetime.fromisoformat(article["date"])
    article["temporal_expressions"] = get_dates(doc, base)
    article["georeferences"] = get_places(doc)
    point, source = get_geopoint(article)
    if point:
        article["geopoint"] = {"lat": point["lat"], "lon": point["lon"]}
    article["geopoint_source"] = source


if __name__ == "__main__":
    articles = read_articles()[:LIMIT]
    texts = [a["title"] + ". " + a["content"] for a in articles]

    for i, (article, doc) in enumerate(zip(articles, nlp.pipe(texts)), 1):
        extract(article, doc)
        if i % 500 == 0:
            print("processed", i)

    OUTPUT_FILE.write_text(json.dumps(articles))

    print("Done:", len(articles))
    print("Places looked up:", len(cache))
    print(Counter(a["geopoint_source"] for a in articles))
    print()
    print(json.dumps(articles[0]["temporal_expressions"], indent=2))
