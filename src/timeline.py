import argparse
import json
import math
from datetime import date, timedelta

from .create_index import INDEX, es

START = "1987-02-26"
END = "1987-10-20"


def get_documents_over_time(
    text: str = "",
    start_date: str | None = None,
    end_date: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    radius_km: float = 500
) -> dict:
    # Apply optional text, date and location filters.
    filters = []
    if text.strip():
        filters.append({
            "multi_match": {
                "query": text.strip(),
                "fields": ["title", "content"],
                "operator": "and"
            }
        })

    # Use an inclusive date range, ending at the next day's midnight.
    start = date.fromisoformat(start_date) if start_date else None
    end = date.fromisoformat(end_date) if end_date else None
    if start and end and start > end:
        raise ValueError("start_date must not be after end_date")

    date_range = {}
    if start:
        date_range["gte"] = f"{start.isoformat()}T00:00:00"
    if end:
        next_day = end + timedelta(days=1)
        date_range["lt"] = f"{next_day.isoformat()}T00:00:00"
    if date_range:
        filters.append({"range": {"date": date_range}})

    # Restrict results to articles near the requested coordinates.
    if (lat is None) != (lon is None):
        raise ValueError("Both lat and lon are required")
    if lat is not None:
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("Invalid coordinates")
        if not math.isfinite(radius_km) or radius_km <= 0:
            raise ValueError("radius_km must be positive")
        filters.append({
            "geo_distance": {
                "distance": f"{radius_km}km",
                "geopoint": {"lat": lat, "lon": lon}
            }
        })

    # Keep every calendar day, including days with zero articles.
    body = {
        "size": 0,
        "track_total_hits": True,
        "query": {"bool": {"filter": filters}} if filters else {"match_all": {}},
        "aggs": {
            "articles_per_day": {
                "date_histogram": {
                    "field": "date",
                    "calendar_interval": "1d",
                    "time_zone": "UTC",
                    "min_doc_count": 0,
                    "extended_bounds": {
                        "min": f"{START}T00:00:00",
                        "max": f"{END}T00:00:00"
                    }
                }
            }
        }
    }

    response = es.search(index=INDEX, body=body)
    buckets = response["aggregations"]["articles_per_day"]["buckets"]

    # Return daily counts in chronological order for the chart.
    return {
        "total_documents": response["hits"]["total"]["value"],
        "series": [
            {"date": bucket["key_as_string"][:10], "count": bucket["doc_count"]}
            for bucket in buckets
        ]
    }


if __name__ == "__main__":
    # Support quick filtered and unfiltered tests from the terminal.
    parser = argparse.ArgumentParser()
    parser.add_argument("--text", default="")
    parser.add_argument("--start-date")
    parser.add_argument("--end-date")
    parser.add_argument("--lat", type=float)
    parser.add_argument("--lon", type=float)
    parser.add_argument("--radius-km", type=float, default=500)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    full = args.full
    del args.full
    result = get_documents_over_time(**vars(args))

    if full:
        print(json.dumps(result, indent=2))
    else:
        print(json.dumps({
            "total_documents": result["total_documents"],
            "days": len(result["series"]),
            "days_with_articles": sum(day["count"] > 0 for day in result["series"]),
            "peak_day": max(result["series"], key=lambda day: day["count"]),
            "first_day": result["series"][0],
            "last_day": result["series"][-1]
        }, indent=2))
