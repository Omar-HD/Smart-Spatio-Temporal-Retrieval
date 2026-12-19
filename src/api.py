from datetime import date
from pathlib import Path

from elastic_transport import TransportError
from elasticsearch import ApiError, NotFoundError
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .autocomplete import get_suggestions
from .create_index import INDEX, es
from .georeferences import get_top_georeferences
from .search_api import router as search_router
from .timeline import get_documents_over_time


app = FastAPI(
    title="Smart Spatio-Temporal Retrieval",
    description="Search and analytics services for the Reuters collection."
)


# Task 5b (Member 3): ranked spatio-temporal retrieval, GET /api/search.
app.include_router(search_router)


# Serve the frontend from the same origin as the REST API.
FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
app.mount("/static", StaticFiles(directory=FRONTEND), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(FRONTEND / "index.html")


# Return clear HTTP errors when Elasticsearch is unavailable.
@app.exception_handler(TransportError)
async def connection_error(request, exc):
    return JSONResponse(
        status_code=503,
        content={"detail": "Elasticsearch is unavailable."}
    )


@app.exception_handler(ApiError)
async def elasticsearch_error(request, exc):
    return JSONResponse(
        status_code=502,
        content={"detail": "Elasticsearch could not process the request."}
    )


@app.get("/api/health", tags=["System"])
def health():
    status = es.cluster.health(index=INDEX)["status"]
    if status == "red":
        raise HTTPException(status_code=503, detail="Elasticsearch index is unhealthy.")
    return {
        "status": "ok",
        "index": INDEX,
        "cluster_status": status,
        "document_count": es.count(index=INDEX)["count"]
    }


# Task 5a: Provide title suggestions as the user types.
@app.get("/api/autocomplete", tags=["Search"])
def autocomplete(q: str = Query(default="", max_length=200)):
    return {"query": q, "suggestions": get_suggestions(q)}


# Read the original article when the user selects a result.
@app.get("/api/articles/{article_id}", tags=["Search"])
def article_details(article_id: str):
    try:
        article = dict(es.get(index=INDEX, id=article_id)["_source"])
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Article not found.")
    article.pop("content_vector", None)
    return article


# Task 5c: Provide statistics and coordinates for the map.
@app.get("/api/georeferences", tags=["Analytics"])
def georeferences():
    return get_top_georeferences()


# Task 5d: Accept optional normalized text, date and location filters.
@app.get("/api/timeline", tags=["Analytics"])
def timeline(
    text: str = Query(default="", max_length=500),
    start_date: date | None = None,
    end_date: date | None = None,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lon: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float = Query(default=500, gt=0, le=20000)
):
    try:
        return get_documents_over_time(
            text=text,
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
            lat=lat,
            lon=lon,
            radius_km=radius_km
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
