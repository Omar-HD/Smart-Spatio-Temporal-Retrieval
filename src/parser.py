import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

DATA_DIR = Path(__file__).parent.parent / "data" / "data-project-IR"

missing = Counter()


def clean(text):
    text = re.sub(r"[\x00-\x1f]", " ", text)
    return " ".join(text.split())


def get_text(doc, tag):
    found = doc.find(tag)
    if found:
        return clean(found.get_text())
    return ""


def get_list(doc, tag):
    found = doc.find(tag)
    if found:
        return [d.get_text() for d in found.find_all("d")]
    return []


def parse_date(text):
    day, time = text.split()[:2]
    try:
        d = datetime.strptime(day + " " + time[:8], "%d-%b-%Y %H:%M:%S")
    except ValueError:
        d = datetime.strptime(day, "%d-%b-%Y")
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def parse_authors(text):
    if not text:
        return []
    text = re.sub(r"^by ", "", text, flags=re.I)
    text = text.split(",")[0]
    authors = []
    for name in text.split(" and "):
        parts = name.split()
        authors.append({
            "first_name": " ".join(parts[:-1]),
            "last_name": parts[-1],
            "email": None,
        })
    return authors


def parse_article(doc):
    doc_type = doc.find("text").get("type", "NORM")
    title = get_text(doc, "title")
    content = get_text(doc, "body")
    dateline = get_text(doc, "dateline").strip(" -")

    if not title:
        missing["title"] += 1
    if not content:
        missing["body"] += 1
    if not dateline:
        missing["dateline"] += 1

    if doc_type == "UNPROC":
        lines = [clean(line) for line in doc.find("text").get_text().splitlines()]
        lines = [line for line in lines if line]
        title = lines[0] if lines else ""
        content = " ".join(lines[1:])

    content = re.sub(r"\s*reuters?$", "", content, flags=re.I)

    return {
        "id": doc["newid"],
        "title": title,
        "content": content,
        "date": parse_date(get_text(doc, "date")),
        "dateline": dateline,
        "places": get_list(doc, "places"),
        "topics": get_list(doc, "topics"),
        "authors": parse_authors(get_text(doc, "author")),
        "type": doc_type,
    }


def read_articles():
    articles = []
    for path in sorted(DATA_DIR.glob("*.sgm")):
        soup = BeautifulSoup(path.read_text(encoding="latin-1"), "html.parser")
        for doc in soup.find_all("reuters"):
            articles.append(parse_article(doc))
    return articles


if __name__ == "__main__":
    articles = read_articles()
    print("Articles read    :", len(articles))
    print("Missing title    :", missing["title"])
    print("Missing body     :", missing["body"])
    print("Missing dateline :", missing["dateline"])
    print("With author      :", sum(1 for a in articles if a["authors"]))
    print()
    print(json.dumps(articles[0], indent=2)[:600])
