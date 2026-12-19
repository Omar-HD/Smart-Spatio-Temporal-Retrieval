# Reuters Explorer frontend

From the repository root, with the Python virtual environment active and
Elasticsearch running with the populated Reuters index:

```powershell
python -m uvicorn src.api:app --host 127.0.0.1 --port 8001 --reload
```

Open http://127.0.0.1:8001/ in a browser.

The UI uses browser-native HTML, CSS, JavaScript and Canvas. Leaflet 1.9.4
is loaded from unpkg with an exact version; the OpenStreetMap tile layer
requires an internet connection. No Node.js packages are required.
The geographic table remains available if Leaflet fails to load.

- Title suggestions and article details use the autocomplete and article APIs.
- Geographic analytics show stored top-10 georeferences, mentions, distinct
  documents, and original Reuters place labels.
- The histogram accepts text, normalized dates, and a coordinate/radius filter.
  The spatial filter uses the indexed article geopoint.
- Ranked retrieval integration is pending Member 3's API contract.
  No placeholder search results or ranking scores are generated.
- Geocoding inaccuracies reflect the indexed extraction data and are not
  silently corrected by the frontend.
