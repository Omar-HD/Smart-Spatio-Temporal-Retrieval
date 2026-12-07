import json
from pathlib import Path

from elasticsearch import Elasticsearch

es = Elasticsearch("http://localhost:9200")
INDEX = "reuters"
MAPPING = Path(__file__).parent.parent / "mapping" / "reuters_index.json"


def create_index():
    config = json.loads(MAPPING.read_text())
    es.indices.delete(index=INDEX, ignore_unavailable=True)
    es.indices.create(index=INDEX, settings=config["settings"], mappings=config["mappings"])


def show_tokens(field, text):
    result = es.indices.analyze(index=INDEX, field=field, text=text)
    print(field, "->", [t["token"] for t in result["tokens"]])


if __name__ == "__main__":
    create_index()
    print("Index created:", INDEX)
    show_tokens("content", "Showers continued throughout the week in <b>Bahia</b>")
    show_tokens("title", "BAHIA COCOA REVIEW")
    show_tokens("title.autocomplete", "Cocoa")
