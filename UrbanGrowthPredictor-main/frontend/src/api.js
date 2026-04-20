const API_BASE = (import.meta.env.VITE_API_BASE || "http://localhost:8000/api").replace(/\/$/, "");

function formatFetchError(err) {
  if (err instanceof TypeError) {
    return `Cannot connect to backend at ${API_BASE}. Start FastAPI server and retry.`;
  }
  return err.message || "Network request failed";
}

export async function fetchZones(filters = {}) {
  try {
    const params = new URLSearchParams();
    if (filters.category && filters.category !== "All") params.set("category", filters.category);
    if (filters.startDate) params.set("start_date", filters.startDate);
    if (filters.endDate) params.set("end_date", filters.endDate);

    const response = await fetch(`${API_BASE}/zones?${params.toString()}`);
    if (!response.ok) throw new Error("Unable to load zones");
    return response.json();
  } catch (err) {
    throw new Error(formatFetchError(err));
  }
}

export async function fetchSummary() {
  try {
    const response = await fetch(`${API_BASE}/summary`);
    if (!response.ok) throw new Error("Unable to load summary");
    return response.json();
  } catch (err) {
    throw new Error(formatFetchError(err));
  }
}

export async function fetchFilterMetadata() {
  try {
    const response = await fetch(`${API_BASE}/filter-metadata`);
    if (!response.ok) throw new Error("Unable to load filter metadata");
    return response.json();
  } catch (err) {
    throw new Error(formatFetchError(err));
  }
}

export async function fetchCities() {
  try {
    const response = await fetch(`${API_BASE}/cities`);
    if (!response.ok) throw new Error("Unable to load city options");
    return response.json();
  } catch (err) {
    throw new Error(formatFetchError(err));
  }
}

export async function runIngestion(zoneCount = 120, months = 12, city = "Bengaluru", centerLat = null, centerLon = null) {
  try {
    const response = await fetch(`${API_BASE}/ingest/simulate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        zone_count: zoneCount,
        months,
        city,
        center_lat: centerLat,
        center_lon: centerLon
      })
    });
    if (!response.ok) throw new Error("Ingestion failed");
    return response.json();
  } catch (err) {
    throw new Error(formatFetchError(err));
  }
}
