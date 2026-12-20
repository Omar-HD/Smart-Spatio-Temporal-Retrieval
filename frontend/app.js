"use strict";

const $ = (id) => document.getElementById(id);
const format = (value) => Number(value).toLocaleString("en-US");

// Keep all API requests on the same FastAPI origin.
async function request(path, params = {}, signal) {
  const query = new URLSearchParams(params).toString();
  const response = await fetch(path + (query ? "?" + query : ""), { signal });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail : "Request failed (HTTP " + response.status + "). Check the filters.");
  }
  if (data === null) throw new Error("The server returned an invalid response.");
  return data;
}

function status(id, message, error = false) {
  $(id).textContent = message;
  $(id).classList.toggle("error", error);
}

function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (className) node.className = className;
  return node;
}

// Report the real connection and indexed article count.
async function loadHealth() {
  try {
    const data = await request("/api/health");
    $("document-count").textContent = format(data.document_count);
    $("collection-status").textContent = "Index: " + data.index;
    $("health").textContent = "Elasticsearch: " + data.cluster_status;
    $("health").className = "status online";
  } catch (error) {
    $("document-count").textContent = "—";
    $("collection-status").textContent = "Check Docker and the index";
    $("health").textContent = "Service unavailable";
    $("health").className = "status offline";
  }
}

// Debounce typing and cancel outdated requests to avoid stale suggestions.
let suggestionTimer;
let suggestionController;
$("title-query").addEventListener("input", () => {
  clearTimeout(suggestionTimer);
  suggestionController?.abort();
  $("suggestions").replaceChildren();
  const q = $("title-query").value.trim();
  if (q.length < 3) {
    status("suggestion-status", "Type at least 3 characters to see suggestions.");
    return;
  }
  status("suggestion-status", "Finding matching titles…");
  suggestionTimer = setTimeout(() => loadSuggestions(q), 250);
});

async function loadSuggestions(q) {
  const controller = new AbortController();
  suggestionController = controller;
  try {
    const data = await request("/api/autocomplete", { q }, controller.signal);
    if (controller.signal.aborted || q !== $("title-query").value.trim()) return;
    const rows = data.suggestions.map((result) => {
      const li = element("li");
      const button = element("button", result.title);
      button.type = "button";
      button.addEventListener("click", () => openArticle(result.id));
      li.append(button);
      return li;
    });
    $("suggestions").replaceChildren(...rows);
    status("suggestion-status", rows.length ? rows.length + " suggestions — select a title to read the article." : "No matching titles.");
  } catch (error) {
    if (!controller.signal.aborted) status("suggestion-status", error.message, true);
  }
}

// Render dataset text safely; titles can contain literal angle brackets.
let articleController;
async function openArticle(id) {
  articleController?.abort();
  const controller = new AbortController();
  articleController = controller;
  $("article-title").textContent = "Loading article…";
  $("article-meta").textContent = "";
  $("article-content").textContent = "";
  $("article-tags").textContent = "";
  if (!$("article-dialog").open) $("article-dialog").showModal();
  try {
    const article = await request("/api/articles/" + encodeURIComponent(id), {}, controller.signal);
    if (controller.signal.aborted) return;
    $("article-title").textContent = article.title || "Untitled article";
    $("article-meta").textContent = [article.date?.replace("T", " "), article.dateline, "ID: " + id].filter(Boolean).join(" • ");
    $("article-content").textContent = article.content || "No article body available.";
    const tags = [];
    if (article.places?.length) tags.push("Reuters places: " + article.places.join(", "));
    if (article.topics?.length) tags.push("Topics: " + article.topics.join(", "));
    $("article-tags").textContent = tags.join(" | ");
  } catch (error) {
    if (!controller.signal.aborted) $("article-title").textContent = error.message;
  }
}
$("close-article").addEventListener("click", () => $("article-dialog").close());
$("article-dialog").addEventListener("close", () => articleController?.abort());

// Use Member 3's ranked retrieval API; never calculate or invent scores in the UI.
let rankedController;
function resolvedPoint(point) {
  return point ? Number(point.lat).toFixed(3) + ", " + Number(point.lon).toFixed(3) : "";
}

function rankedRow(result, index) {
  const row = element("li");
  const details = element("div");
  const title = element("button", result.title || "Untitled article", "result-title");
  title.type = "button";
  title.addEventListener("click", () => openArticle(result.id));
  details.append(title, element("p", [
    result.date?.slice(0, 10), result.dateline,
    result.places?.length ? "Reuters places: " + result.places.join(", ") : "",
    result.geopoint ? "Location: " + resolvedPoint(result.geopoint) : "",
    "ID: " + result.id
  ].filter(Boolean).join(" · "), "result-meta"));
  row.append(element("span", String(index + 1).padStart(2, "0"), "result-rank"),
    details, element("span", "Score " + Number(result.score).toFixed(3), "result-score"));
  return row;
}

async function loadRanked() {
  rankedController?.abort();
  const params = Object.fromEntries([...new FormData($("ranked-form"))].map(([key, value]) => [key, value.trim()]));
  $("ranked-results").replaceChildren();
  $("ranked-resolved").textContent = "";
  if (!params.text && !params.time && !params.place) {
    $("ranked-submit").disabled = false;
    status("ranked-status", "Enter at least one of text, time or place.", true);
    return;
  }
  const controller = new AbortController();
  rankedController = controller;
  $("ranked-submit").disabled = true;
  status("ranked-status", "Searching the archive… The first semantic query may take longer.");
  try {
    const data = await request("/api/search", params, controller.signal);
    if (controller.signal.aborted) return;
    const q = data.query;
    const notes = ["Variant " + q.variant];
    if (q.time.trim()) notes.push(q.time_range ? "Time: " + q.time_range.gte + " to " + q.time_range.lte : "Time could not be resolved");
    if (q.place.trim()) notes.push(q.point ? "Place: " + resolvedPoint(q.point) : "Place could not be resolved");
    if (["A", "B"].includes(q.variant) && (q.time.trim() || q.place.trim())) {
      notes.push("This variant does not use time or place in ranking.");
    }
    if (!q.text.trim() && (["A", "B"].includes(q.variant) || (!q.time_range && !q.point))) {
      notes.push("No query-specific ranking signal was applied.");
    }
    $("ranked-resolved").textContent = notes.join(" · ");
    $("ranked-results").replaceChildren(...data.results.map(rankedRow));
    status("ranked-status", data.results.length ? data.results.length + " ranked results — select a title to read the article." : "No results.");
  } catch (error) {
    if (!controller.signal.aborted) status("ranked-status", error.message, true);
  } finally {
    if (!controller.signal.aborted) $("ranked-submit").disabled = false;
  }
}
$("ranked-form").addEventListener("submit", event => {
  event.preventDefault();
  loadRanked();
});
$("ranked-form").addEventListener("reset", () => {
  rankedController?.abort();
  $("ranked-submit").disabled = false;
  $("ranked-results").replaceChildren();
  $("ranked-resolved").textContent = "";
  status("ranked-status", "");
});

// Plot the actual geocoded positions and show both mention and document counts.
let map;
let markerLayer;
const markers = new Map();

function validLocation(place) {
  const loc = place.location;
  return loc && Number.isFinite(loc.lat) && Number.isFinite(loc.lon) &&
    Math.abs(loc.lat) <= 90 && Math.abs(loc.lon) <= 180;
}
function useLocation(place) {
  $("timeline-place").value = "";
  $("lat").value = place.location.lat.toFixed(5);
  $("lon").value = place.location.lon.toFixed(5);
  $("timeline").scrollIntoView({ behavior: "smooth" });
  loadTimeline();
}
function plotMap(places) {
  markers.clear();
  if (!window.L) {
    status("map-status", "Map library could not load. The place table and timeline filters remain available.", true);
    return;
  }
  if (!map) {
    map = L.map("map", { scrollWheelZoom: false }).setView([20, 0], 2);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).on("tileerror", () => status("map-status", "Some map tiles could not load. Stored coordinates and markers are still available.", true)).addTo(map);
    markerLayer = L.layerGroup().addTo(map);
  }
  markerLayer.clearLayers();
  status("map-status", "Coordinates are extracted automatically and may contain geocoding errors.");
  const located = places.filter(validLocation);
  const max = Math.max(1, ...located.map(place => place.mention_count));
  for (const place of located) {
    const { lat, lon } = place.location;
    const popup = element("div");
    popup.append(element("strong", place.name));
    popup.append(element("p", [
      "Stored country: " + (place.country || "Unknown"),
      format(place.mention_count) + " mentions",
      format(place.document_count) + " documents",
      "Coordinates: " + lat.toFixed(3) + ", " + lon.toFixed(3)
    ].join(" · ")));
    const button = element("button", "Filter timeline here");
    button.type = "button";
    button.addEventListener("click", () => useLocation(place));
    popup.append(button);
    const marker = L.circleMarker([lat, lon], {
      radius: 5 + 21 * Math.sqrt(place.mention_count / max),
      color: "#086d75", fillColor: "#1fa9a0", fillOpacity: 0.62, weight: 2
    }).bindPopup(popup).addTo(markerLayer);
    markers.set(place.name, marker);
  }
  if (located.length) map.fitBounds(located.map(p => [p.location.lat, p.location.lon]), { padding: [32, 32], maxZoom: 5 });
}
function showPlaceRow(place) {
  const row = element("tr");
  const label = element("td");
  const name = element("button", place.name, "place-button");
  name.type = "button";
  name.disabled = !validLocation(place);
  name.addEventListener("click", () => {
    const marker = markers.get(place.name);
    if (marker) {
      map.setView(marker.getLatLng(), 5);
      marker.openPopup();
    } else if (validLocation(place)) {
      useLocation(place);
    }
  });
  label.append(name, element("span", place.country || "Country unknown", "place-country"));
  row.append(label, element("td", format(place.mention_count), "num"), element("td", format(place.document_count), "num"));
  return row;
}
async function loadGeo() {
  $("reload-geo").disabled = true;
  status("geo-status", "Loading geographical statistics…");
  try {
    const data = await request("/api/georeferences");
    $("geo-rows").replaceChildren(...data.georeferences.map(showPlaceRow));
    $("reuters-rows").replaceChildren(...data.reuters_places.map(place => {
      const row = element("tr");
      row.append(element("td", place.name), element("td", format(place.document_count), "num"));
      return row;
    }));
    plotMap(data.georeferences);
    status("geo-status", "");
  } catch (error) {
    $("geo-rows").replaceChildren();
    $("reuters-rows").replaceChildren();
    markerLayer?.clearLayers();
    markers.clear();
    status("geo-status", error.message, true);
  } finally {
    $("reload-geo").disabled = false;
  }
}
$("reload-geo").addEventListener("click", loadGeo);

// Draw a daily histogram directly on canvas (no chart dependency).
let dailySeries = [];
let chartLayout;
function drawChart() {
  const canvas = $("timeline-chart");
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const ratio = window.devicePixelRatio || 1;
  if (!width || !height) return;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  const left = 58, top = 12, right = 12, bottom = 34;
  const w = width - left - right, h = height - top - bottom;
  if (w <= 0 || h <= 0 || !dailySeries.length) { chartLayout = null; return; }
  const peak = Math.max(1, ...dailySeries.map(day => day.count));
  const max = Math.ceil(peak / 4) * 4;
  const step = w / dailySeries.length;
  ctx.font = "11px Segoe UI, sans-serif";
  ctx.textAlign = "right";
  ctx.textBaseline = "middle";
  for (let i = 0; i <= 4; i++) {
    const y = top + h - h * i / 4;
    ctx.strokeStyle = "#dce5eb";
    ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(left + w, y); ctx.stroke();
    ctx.fillStyle = "#5e7181";
    ctx.fillText(format(max * i / 4), left - 8, y);
  }
  dailySeries.forEach((day, i) => {
    const barHeight = day.count / max * h;
    ctx.fillStyle = "#168d91";
    ctx.fillRect(left + i * step, top + h - barHeight, Math.max(0.6, step * 0.84), barHeight);
  });
  ctx.textBaseline = "top";
  ctx.fillStyle = "#5e7181";
  const ticks = Math.min(dailySeries.length, width < 520 ? 4 : 8);
  for (let i = 0; i < ticks; i++) {
    const index = Math.round(i * (dailySeries.length - 1) / Math.max(1, ticks - 1));
    ctx.textAlign = i === 0 ? "left" : i === ticks - 1 ? "right" : "center";
    ctx.fillText(dailySeries[index].date, left + index * step, top + h + 10);
  }
  chartLayout = { left, top, w, h, step };
}
$("timeline-chart").addEventListener("pointermove", (event) => {
  if (!chartLayout) return;
  const bounds = event.currentTarget.getBoundingClientRect();
  const x = event.clientX - bounds.left - chartLayout.left;
  const y = event.clientY - bounds.top - chartLayout.top;
  if (x < 0 || x >= chartLayout.w || y < 0 || y > chartLayout.h) return;
  const day = dailySeries[Math.floor(x / chartLayout.step)];
  if (day) status("chart-detail", day.date + ": " + format(day.count) + " documents");
});
window.addEventListener("resize", drawChart);

// Send only populated filters; use the backend for validation and counts.
let timelineController;
async function loadTimeline() {
  const form = $("timeline-form");
  if (!form.reportValidity()) return;
  timelineController?.abort();
  const params = Object.fromEntries([...new FormData(form)].filter(([, value]) => value.trim() !== ""));
  if (!params.lat && !params.lon && !params.place) delete params.radius_km;
  const controller = new AbortController();
  timelineController = controller;
  $("timeline-resolved").textContent = "";
  status("timeline-status", "Loading daily counts…");
  try {
    const data = await request("/api/timeline", params, controller.signal);
    if (controller.signal.aborted) return;
    dailySeries = data.series;
    const filters = data.filters;
    const notes = [];
    if (filters.text) notes.push("Text: " + filters.text);
    if (filters.start_date || filters.end_date) notes.push("Dates: " + (filters.start_date || "Any") + " to " + (filters.end_date || "Any"));
    if (filters.point) notes.push("Location: " + resolvedPoint(filters.point) + " · Radius: " + filters.radius_km + " km");
    $("timeline-resolved").textContent = notes.join(" | ");
    $("timeline-total").textContent = format(data.total_documents);
    $("active-days").textContent = format(dailySeries.filter(day => day.count > 0).length);
    const peak = dailySeries.reduce((best, day) => !best || day.count > best.count ? day : best, null);
    $("peak-day").textContent = peak?.count ? peak.date : "—";
    $("peak-count").textContent = peak?.count ? format(peak.count) + " documents" : "";
    $("timeline-rows").replaceChildren(...dailySeries.map(day => {
      const row = element("tr");
      row.append(element("td", day.date), element("td", format(day.count), "num"));
      return row;
    }));
    $("timeline-chart").setAttribute("aria-label", "Daily publication histogram: " + format(data.total_documents) + " matching documents.");
    status("timeline-status", dailySeries.length + " calendar days · UTC" + (data.total_documents === 0 ? " · No matching documents" : ""));
    status("chart-detail", "Hover over a bar to see its date and count.");
    drawChart();
  } catch (error) {
    if (controller.signal.aborted) return;
    dailySeries = [];
    $("timeline-total").textContent = "—";
    $("active-days").textContent = "—";
    $("peak-day").textContent = "—";
    $("peak-count").textContent = "";
    $("timeline-rows").replaceChildren();
    status("timeline-status", error.message, true);
    status("chart-detail", "");
    drawChart();
  }
}
$("timeline-form").addEventListener("submit", (event) => {
  event.preventDefault();
  loadTimeline();
});
$("timeline-form").addEventListener("reset", () => setTimeout(loadTimeline, 0));

// Load the collection overview when the page opens.
loadHealth();
loadGeo();
loadTimeline();
