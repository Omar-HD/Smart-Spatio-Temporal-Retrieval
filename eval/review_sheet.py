"""
Member 3 - Task 6: reading material for manual relevance judgments.

Writes eval/review_sheet.md with, for every row of eval/judgments.csv that has
no grade yet: the query (text, time, place), the article id, title, date,
dateline, places, georeference and the FULL article text.

The sheet only helps people read. The grades are decided by the team and typed
into the "grade" column of eval/judgments.csv:
    0 = not relevant
    1 = partly relevant (matches some of text / time / place)
    2 = fully relevant to the query's text, time AND place

    python eval/review_sheet.py            # ungraded rows only
    python eval/review_sheet.py Q14 Q10    # also re-check all rows of these queries
"""
import csv
import json
import sys

from common import EVAL_DIR, JUDGMENTS_FILE, ROOT

ARTICLES_FILE = ROOT / "data" / "articles.json"
OUT_FILE = EVAL_DIR / "review_sheet.md"


def main(recheck=()):
    articles = {a["id"]: a for a in json.loads(ARTICLES_FILE.read_text(encoding="utf-8"))}
    with open(JUDGMENTS_FILE, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f)
                if r["grade"].strip() == "" or r["qid"] in recheck]

    lines = ["# Relevance review sheet", "",
             "Grade in `eval/judgments.csv` (column `grade`): "
             "0 = not relevant, 1 = partly relevant, 2 = fully relevant to text, time and place.",
             f"Rows to review: {len(rows)}", ""]
    current = None
    for r in rows:
        if r["qid"] != current:
            current = r["qid"]
            lines += ["---", "",
                      f"## {r['qid']}: text = \"{r['query_text']}\" · time = \"{r['query_time'] or '—'}\" "
                      f"· place = \"{r['query_place'] or '—'}\"", ""]
        a = articles.get(r["doc_id"], {})
        gp = a.get("geopoint")
        where = f"{gp['lat']:.2f}, {gp['lon']:.2f} (from {a.get('geopoint_source')})" if gp else "none"
        status = f"current grade {r['grade']}" if r["grade"].strip() else "NOT GRADED"
        lines += [
            f"### {r['qid']} · doc {r['doc_id']} · {status}",
            f"**{a.get('title') or r['title'] or '(no title)'}**  ",
            f"Date: {(a.get('date') or r['date'])[:10]} · Dateline: {a.get('dateline') or '—'}  ",
            f"Places tag: {', '.join(a.get('places') or []) or '—'} · Georeference: {where}",
            "",
            "> " + (a.get("content") or "(no body text)").replace("\n", "\n> "),
            "",
        ]
    OUT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} rows to {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main(recheck=set(sys.argv[1:]))
