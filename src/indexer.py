import json
from pathlib import Path

from elasticsearch import helpers

from create_index import INDEX, create_index, es

create_index()
articles = json.loads(Path("data/articles.json").read_text())

actions = []
for article in articles:
    actions.append({"_index": INDEX, "_id": article["id"], "_source": article})

ok, errors = helpers.bulk(es, actions, chunk_size=1000, raise_on_error=False)
es.indices.refresh(index=INDEX)

with open("index_errors.log", "w") as f:
    for error in errors:
        f.write(str(error) + "\n")

print("Indexed      :", ok)
print("Errors       :", len(errors))
print("Docs in index:", es.count(index=INDEX)["count"])
