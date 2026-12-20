# Reuters Explorer frontend

From the repository root, with the Python virtual environment active and
Elasticsearch running with the populated Reuters index and document embeddings:

```powershell
python -m uvicorn src.api:app --host 127.0.0.1 --port 8001
```

Open http://127.0.0.1:8001/ in a browser.

The UI uses browser-native HTML, CSS, JavaScript and Canvas. Leaflet 1.9.4
is loaded from unpkg with an exact version; the OpenStreetMap tile layer
requires an internet connection. No Node.js packages are required.
The geographic table remains available if Leaflet fails to load.

- Title suggestions and article details use the autocomplete and article APIs.
- Geographic analytics show stored top-10 georeferences, mentions, distinct
  documents, and original Reuters place labels.
- Ranked search calls `GET /api/search` with optional text/time/place fields,
  variant A–D and result limit. The UI displays real scores, parsed query
  metadata, and links to article details. Time/place affect ranking only in C/D;
  unresolved inputs are reported rather than presented as applied signals.
- The histogram calls `GET /api/timeline` with optional text/time/place filters,
  or explicit dates and coordinates with a radius. It reuses the same query
  parser. A time expression cannot be combined with explicit dates; a place
  name cannot be combined with explicit coordinates. The geographic filter
  uses the indexed article geopoint. Map selection sets explicit coordinates.
- Geocoding inaccuracies reflect the indexed extraction data and are not
  silently corrected by the frontend.
