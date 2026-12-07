import json
from collections import Counter
from datetime import datetime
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


MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def get_dates(doc, base):
    dates = []
    for ent in doc.ents:
        if ent.label_ != "DATE":
            continue
        is_year = ent.text.isdigit() and len(ent.text) == 4
        if not is_year and not any(c.isalpha() for c in ent.text):
            continue
        d = dateparser.parse(ent.text, settings={"RELATIVE_BASE": base, "PREFER_DAY_OF_MONTH": "first"})
        if d and 1900 <= d.year <= 2000:
            dates.append({"text": ent.text, "value": d.strftime("%Y-%m-%d")})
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


articles = read_articles()[:LIMIT]
texts = [a["title"] + ". " + a["content"] for a in articles]

for i, (article, doc) in enumerate(zip(articles, nlp.pipe(texts)), 1):
    base = datetime.fromisoformat(article["date"])
    article["temporal_expressions"] = get_dates(doc, base)
    article["georeferences"] = get_places(doc)
    point, source = get_geopoint(article)
    if point:
        article["geopoint"] = {"lat": point["lat"], "lon": point["lon"]}
    article["geopoint_source"] = source
    if i % 500 == 0:
        print("processed", i)

OUTPUT_FILE.write_text(json.dumps(articles))

print("Done:", len(articles))
print("Places looked up:", len(cache))
print(Counter(a["geopoint_source"] for a in articles))
print()
print(json.dumps(articles[0]["temporal_expressions"], indent=2))
print(json.dumps(articles[0]["georeferences"], indent=2))