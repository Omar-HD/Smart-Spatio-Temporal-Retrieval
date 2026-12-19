import json
import sys

from .create_index import INDEX, es


def get_suggestions(query: str) -> list[dict[str, str]]:
    # Wait until the user has entered at least three characters.
    query = query.strip()
    if len(query) < 3:
        return []

    # Prefer exact prefixes, while allowing spelling mistakes.
    body = {
        "size": 10,
        "_source": ["id", "title"],
        "query": {
            "bool": {
                "should": [
                    {
                        "match": {
                            "title.autocomplete": {
                                "query": query,
                                "operator": "and",
                                "boost": 4
                            }
                        }
                    },
                    {
                        "match": {
                            "title.autocomplete": {
                                "query": query,
                                "operator": "and",
                                "fuzziness": "AUTO",
                                "fuzzy_transpositions": True
                            }
                        }
                    },
                    {
                        "match": {
                            "title": {
                                "query": query,
                                "operator": "and"
                            }
                        }
                    }
                ],
                "minimum_should_match": 1
            }
        },
        # Return each exact title once, ranked by relevance.
        "collapse": {"field": "title.keyword"},
        "sort": [{"_score": "desc"}, {"id": "asc"}]
    }

    # Execute the query and return the fields needed by the UI.
    response = es.search(index=INDEX, body=body)
    return [
        {"id": hit["_source"]["id"], "title": hit["_source"]["title"]}
        for hit in response["hits"]["hits"]
    ]


if __name__ == "__main__":
    # Allow quick testing from the terminal.
    for query in sys.argv[1:]:
        print(f"Query: {query!r}")
        print(json.dumps(get_suggestions(query), indent=2))
