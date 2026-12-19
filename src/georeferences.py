import json

from .create_index import INDEX, es


def get_top_georeferences() -> dict:
    # Count place mentions inside the nested georeferences field.
    body = {
        "size": 0,
        "aggs": {
            "geo": {
                "nested": {"path": "georeferences"},
                "aggs": {
                    "top_places": {
                        "terms": {
                            "field": "georeferences.text.keyword",
                            "size": 10,
                            "order": {"_count": "desc"}
                        },
                        "aggs": {
                            # Count distinct parent articles, not repeated mentions.
                            "articles": {"reverse_nested": {}},
                            "center": {
                                "geo_centroid": {"field": "georeferences.location"}
                            },
                            "country": {
                                "terms": {"field": "georeferences.country", "size": 1}
                            }
                        }
                    }
                }
            },
            # Compare with the original country labels assigned by Reuters.
            "reuters_places": {
                "terms": {"field": "places", "size": 10}
            }
        }
    }

    response = es.search(index=INDEX, body=body)
    aggregations = response["aggregations"]

    # Convert the buckets into a simple format for the API and map.
    georeferences = []
    for bucket in aggregations["geo"]["top_places"]["buckets"]:
        countries = bucket["country"]["buckets"]
        georeferences.append({
            "name": bucket["key"],
            "mention_count": bucket["doc_count"],
            "document_count": bucket["articles"]["doc_count"],
            "country": countries[0]["key"] if countries else None,
            "location": bucket["center"].get("location")
        })

    reuters_places = [
        {"name": bucket["key"], "document_count": bucket["doc_count"]}
        for bucket in aggregations["reuters_places"]["buckets"]
    ]

    return {
        "georeferences": georeferences,
        "reuters_places": reuters_places
    }


if __name__ == "__main__":
    print(json.dumps(get_top_georeferences(), indent=2))
