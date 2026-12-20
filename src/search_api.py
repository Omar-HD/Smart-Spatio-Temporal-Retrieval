"""
Member 3 - ranked spatio-temporal retrieval endpoint (Task 5b).

A FastAPI router, included by the main app in api.py:
    GET /api/search?text=oil prices OPEC&time=last week of March 1987&place=Persian Gulf&variant=D

Any of text / time / place may be empty. Response:
    {"query":   {"text", "time", "place", "variant", "size",
                 "time_range": {"gte", "lte"} | null, "point": {"lat", "lon"} | null},
     "results": [{"id", "score", "title", "date", "dateline", "places",
                  "geopoint", "geopoint_source"}, ...]}
"""
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from .retrieval import search

router = APIRouter()


@router.get("/api/search", tags=["Search"])
def ranked_search(
    text: str = Query(default="", max_length=500, description="What: keywords"),
    time: str = Query(default="", max_length=100, description="When: e.g. 'last week of March 1987'"),
    place: str = Query(default="", max_length=200, description="Where: e.g. 'Persian Gulf'"),
    variant: Literal["A", "B", "C", "D"] = Query(
        default="D", description="A=BM25, B=+semantic, C=+time/place, D=all four"),
    size: int = Query(default=10, ge=1, le=100),
):
    if not (text.strip() or time.strip() or place.strip()):
        raise HTTPException(status_code=422, detail="Give at least one of text, time or place.")
    try:
        result = search(text, time, place, variant, size)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    result["query"]["size"] = size
    return result
