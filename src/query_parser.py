"""
Member 3 - query analyzer (Task 5b).

The handout requires that a place or date in a QUERY is normalised exactly like
one in a DOCUMENT, so this file reuses Member 1's Task 2 extractors (extract.py):

    parse_place("Persian Gulf")            -> {"lat": 36.32, "lon": 50.01}
        uses extract.find_place: same geocode cache + Nominatim as the documents.

    parse_time("last week of March 1987") -> {"gte": "1987-03-25", "lte": "1987-03-31"}
        A query time is a PERIOD, not one day, so common period forms
        ("February 1987", "last week of March 1987", "15 June 1987", "1987")
        become a full range. Anything else ("early April 1987",
        "the week ended March 22, 1987") goes through extract.get_dates,
        Member 1's spaCy + dateparser normaliser, which returns value .. end.
"""
import calendar
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

# Relative expressions in a query ("last month") are resolved against the end of
# the collection, the same way documents use their own <DATE>.
QUERY_BASE = datetime(1987, 10, 20)

MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
MONTHS.update({name.lower(): i for i, name in enumerate(calendar.month_abbr) if name})
MONTH_RE = "|".join(MONTHS)

_extract = None


def extractors():
    """Import Member 1's extract.py once, on first use (it loads spaCy, ~2 s).
    extract.py uses absolute imports, so src/ must be on sys.path."""
    global _extract
    if _extract is None:
        src = str(Path(__file__).parent)
        if src not in sys.path:
            sys.path.insert(0, src)
        import extract
        _extract = extract
    return _extract


def _month_range(year, month):
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _period(text):
    """Period forms -> (start, end) dates, or None."""
    t = " ".join(text.lower().replace(",", " ").split())

    m = re.fullmatch(rf"(first|last) week of ({MONTH_RE}) (\d{{4}})", t)
    if m:
        start, end = _month_range(int(m.group(3)), MONTHS[m.group(2)])
        if m.group(1) == "first":
            return start, start + timedelta(days=6)
        return end - timedelta(days=6), end

    m = re.fullmatch(rf"(\d{{1,2}}) ({MONTH_RE}) (\d{{4}})", t) or \
        re.fullmatch(rf"({MONTH_RE}) (\d{{1,2}}) (\d{{4}})", t)
    if m:
        a, b, year = m.groups()
        day, month = (a, b) if a.isdigit() else (b, a)
        d = date(int(year), MONTHS[month], int(day))
        return d, d

    m = re.fullmatch(rf"({MONTH_RE}) (\d{{4}})", t)
    if m:
        return _month_range(int(m.group(2)), MONTHS[m.group(1)])

    if re.fullmatch(r"\d{4}", t):
        return date(int(t), 1, 1), date(int(t), 12, 31)
    return None


def parse_time(text):
    """Return {"gte": "YYYY-MM-DD", "lte": "YYYY-MM-DD"} or None if empty / not understood."""
    if not text or not text.strip():
        return None
    period = _period(text)
    if period:
        return {"gte": period[0].isoformat(), "lte": period[1].isoformat()}

    ex = extractors()
    found = ex.get_dates(ex.nlp(text), QUERY_BASE)              # Member 1's normaliser
    if found:
        return {"gte": found[0]["value"], "lte": found[0]["end"]}
    d = ex.to_date(text, QUERY_BASE)                            # spaCy saw no DATE entity
    if d:
        return {"gte": d.strftime("%Y-%m-%d"), "lte": d.strftime("%Y-%m-%d")}
    return None


def parse_place(text):
    """Return {"lat": .., "lon": ..} or None, using Member 1's geocoder and cache."""
    if not text or not text.strip():
        return None
    try:
        p = extractors().find_place(text.strip())
    except Exception as e:                 # offline / rate-limited: rank without the place
        print(f"[query_parser] could not geocode {text!r}: {e}")
        return None
    return {"lat": p["lat"], "lon": p["lon"]} if p else None
