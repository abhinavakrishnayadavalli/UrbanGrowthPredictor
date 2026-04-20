import { useEffect, useMemo, useState } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { fetchCities, fetchFilterMetadata, fetchSummary, fetchZones, runIngestion } from "./api";

const DEFAULT_CENTER = [12.9716, 77.5946];

function colorByScore(score) {
  if (score >= 0.67) return "#d7191c";
  if (score >= 0.4) return "#fdae61";
  return "#2c7bb6";
}

function radiusByScore(score) {
  return 6 + score * 24;
}

function App() {
  const [zones, setZones] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [categoryInput, setCategoryInput] = useState("All");
  const [startDateInput, setStartDateInput] = useState("");
  const [endDateInput, setEndDateInput] = useState("");
  const [activeFilters, setActiveFilters] = useState({ category: "All", startDate: "", endDate: "" });
  const [dateBounds, setDateBounds] = useState({ min_date: "", max_date: "" });
  const [months, setMonths] = useState(12);
  const [zoneCount, setZoneCount] = useState(120);
  const [cities, setCities] = useState([]);
  const [selectedCity, setSelectedCity] = useState("Bengaluru");
  const [customLat, setCustomLat] = useState("");
  const [customLon, setCustomLon] = useState("");

  const loadData = async (filters) => {
    try {
      setLoading(true);
      setError("");
      setMessage("");
      const [zonesResult, summaryResult] = await Promise.all([
        fetchZones(filters),
        fetchSummary()
      ]);
      setZones(zonesResult);
      setSummary(summaryResult);
      if (zonesResult.length === 0) {
        setMessage("No zones matched these filters. Try widening the date range or selecting All categories.");
      }
    } catch (err) {
      setError(err.message || "Failed loading dashboard data");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const initialize = async () => {
      try {
        const [metadata, cityResult] = await Promise.all([fetchFilterMetadata(), fetchCities()]);
        setDateBounds(metadata);
        setCities(cityResult.cities || []);
      } catch {
        // Non-blocking metadata fetch.
      }
      loadData({ category: "All", startDate: "", endDate: "" });
    };
    initialize();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const categoryStats = useMemo(() => {
    if (!summary) return {};
    return summary.category_distribution || {};
  }, [summary]);

  const handleRegenerate = async () => {
    try {
      setLoading(true);
      const parsedLat = customLat === "" ? null : Number(customLat);
      const parsedLon = customLon === "" ? null : Number(customLon);
      if ((parsedLat === null) !== (parsedLon === null)) {
        setError("Provide both custom latitude and longitude, or leave both empty.");
        setLoading(false);
        return;
      }
      await runIngestion(zoneCount, months, selectedCity, parsedLat, parsedLon);
      const metadata = await fetchFilterMetadata();
      setDateBounds(metadata);
      await loadData(activeFilters);
    } catch (err) {
      setError(err.message || "Could not regenerate data");
      setLoading(false);
    }
  };

  const handleApplyFilters = async () => {
    if (startDateInput && endDateInput && startDateInput > endDateInput) {
      setError("Start date cannot be after end date.");
      return;
    }
    const nextFilters = {
      category: categoryInput,
      startDate: startDateInput,
      endDate: endDateInput
    };
    setActiveFilters(nextFilters);
    await loadData(nextFilters);
  };

  const handleResetFilters = async () => {
    setCategoryInput("All");
    setStartDateInput("");
    setEndDateInput("");
    const reset = { category: "All", startDate: "", endDate: "" };
    setActiveFilters(reset);
    await loadData(reset);
  };

  const mapCenter = useMemo(() => {
    if (!zones.length) return DEFAULT_CENTER;
    const lat = zones.reduce((sum, z) => sum + z.latitude, 0) / zones.length;
    const lon = zones.reduce((sum, z) => sum + z.longitude, 0) / zones.length;
    return [lat, lon];
  }, [zones]);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <h1>Urban Growth Predictor</h1>
        <p className="muted">
          Predictive geospatial analytics for identifying high-growth real estate zones.
        </p>

        <div className="panel">
          <h2>Filters</h2>
          <label>
            Growth Category
            <select value={categoryInput} onChange={(e) => setCategoryInput(e.target.value)}>
              <option>All</option>
              <option>High Growth</option>
              <option>Medium Growth</option>
              <option>Low Growth</option>
            </select>
          </label>
          <label>
            Start Date
            <input
              type="date"
              value={startDateInput}
              min={dateBounds.min_date || undefined}
              max={dateBounds.max_date || undefined}
              onChange={(e) => setStartDateInput(e.target.value)}
            />
          </label>
          <label>
            End Date
            <input
              type="date"
              value={endDateInput}
              min={dateBounds.min_date || undefined}
              max={dateBounds.max_date || undefined}
              onChange={(e) => setEndDateInput(e.target.value)}
            />
          </label>
          <button onClick={handleApplyFilters}>Apply Filters</button>
          <button onClick={handleResetFilters}>Reset Filters</button>
        </div>

        <div className="panel">
          <h2>Simulate Data</h2>
          <label>
            City
            <select value={selectedCity} onChange={(e) => setSelectedCity(e.target.value)}>
              {(cities.length ? cities : [{ name: "Bengaluru" }]).map((city) => (
                <option key={city.name} value={city.name}>
                  {city.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Custom Latitude (optional)
            <input
              type="number"
              step="0.0001"
              value={customLat}
              onChange={(e) => setCustomLat(e.target.value)}
              placeholder="e.g. 19.0760"
            />
          </label>
          <label>
            Custom Longitude (optional)
            <input
              type="number"
              step="0.0001"
              value={customLon}
              onChange={(e) => setCustomLon(e.target.value)}
              placeholder="e.g. 72.8777"
            />
          </label>
          <label>
            Zones
            <input
              type="number"
              min="25"
              max="600"
              value={zoneCount}
              onChange={(e) => setZoneCount(Number(e.target.value))}
            />
          </label>
          <label>
            Months
            <input
              type="number"
              min="6"
              max="36"
              value={months}
              onChange={(e) => setMonths(Number(e.target.value))}
            />
          </label>
          <button onClick={handleRegenerate}>Regenerate Dataset</button>
        </div>

        <div className="panel">
          <h2>Summary</h2>
          {summary ? (
            <>
              <p>Total Zones: {summary.total_zones}</p>
              <p>Avg Growth Score: {summary.avg_growth_score}</p>
              <p>High: {categoryStats["High Growth"] || 0}</p>
              <p>Medium: {categoryStats["Medium Growth"] || 0}</p>
              <p>Low: {categoryStats["Low Growth"] || 0}</p>
            </>
          ) : (
            <p>No summary available</p>
          )}
        </div>
      </aside>

      <main className="map-wrapper">
        {error && <div className="error-banner">{error}</div>}
        {message && <div className="info-banner">{message}</div>}
        {loading && <div className="loading-banner">Loading predictions...</div>}
        <MapContainer
          key={`${mapCenter[0]}-${mapCenter[1]}-${zones.length}`}
          center={mapCenter}
          zoom={11}
          scrollWheelZoom
          style={{ height: "100%" }}
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          {zones.map((zone) => (
            <CircleMarker
              key={zone.zone_id}
              center={[zone.latitude, zone.longitude]}
              radius={radiusByScore(zone.growth_score)}
              pathOptions={{
                color: colorByScore(zone.growth_score),
                fillColor: colorByScore(zone.growth_score),
                fillOpacity: 0.55
              }}
            >
              <Tooltip sticky>{zone.zone_id}</Tooltip>
              <Popup>
                <strong>{zone.zone_id}</strong>
                <div>Growth Score: {zone.growth_score}</div>
                <div>Category: {zone.growth_category}</div>
                <div>Infrastructure: {zone.infra_score.toFixed(2)}</div>
                <div>Price Growth: {(zone.price_growth_rate * 100).toFixed(2)}%</div>
                <div>Rental Yield: {(zone.rental_yield_ratio * 100).toFixed(2)}%</div>
                <div>Listing Density: {zone.listing_density.toFixed(2)}</div>
                <div>Last Updated: {zone.latest_date}</div>
              </Popup>
            </CircleMarker>
          ))}
        </MapContainer>
      </main>
    </div>
  );
}

export default App;
