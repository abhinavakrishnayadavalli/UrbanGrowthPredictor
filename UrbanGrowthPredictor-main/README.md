# Predictive Urban Growth Modeling for Real Estate Investment

This project implements a complete **Predictive Geospatial Analytics Engine** to identify future high-growth real estate zones using municipal and market signals.

It includes:
- a backend ingestion + analytics API,
- an explainable growth scoring model,
- and a frontend geospatial dashboard with interactive filters and map visualization.

---

## 1) Problem Alignment

The system is designed for the exact use case in the prompt:
- Aggregate fragmented municipal + market indicators
- Normalize and engineer decision-ready features
- Predict growth potential by zone
- Visualize hotspots on an interactive map
- Support exploratory filtering for investment analysis

---

## 2) Technology Stack

- **Frontend:** React (Vite), React-Leaflet, Leaflet
- **Backend:** FastAPI, Pandas, NumPy
- **Modeling:** Explainable weighted scoring (deterministic and auditable)
- **Storage:** CSV-based structured data store (easy to replace with PostgreSQL/MongoDB)

---

## 3) System Architecture

`Data Sources -> Ingestion Layer -> Processing Engine -> Prediction Model -> API Layer -> Geospatial Dashboard`

### Components
- `backend/app/main.py`:
  - data simulation/ingestion
  - preprocessing + feature engineering
  - growth scoring + classification
  - REST API endpoints
- `frontend/src/App.jsx`:
  - map rendering
  - zone overlays (color/radius intensity)
  - category/date filters
  - metric popups and dashboard summary

---

## 4) Data Model

### Raw Ingested Schema (time-series rows)
- `zone_id`
- `date`
- `latitude`
- `longitude`
- `infra_score`
- `price_per_sqft`
- `rental_price_per_sqft`
- `rental_demand`
- `listing_density`
- `zoning_change`

### Engineered Zone-Level Features
- `price_growth_rate`
- `rental_yield_ratio`
- `infrastructure_impact`
- `listing_density_inverse`
- normalized variants of all scoring inputs

---

## 5) Prediction / Scoring Model

The model is intentionally simple and explainable for investor confidence and business review.

### Weighted Growth Score
```text
Growth Score =
  0.35 * infrastructure_score_normalized
+ 0.30 * price_growth_rate_normalized
+ 0.20 * rental_yield_ratio_normalized
+ 0.15 * listing_density_inverse_normalized
```

### Category Rules
- `High Growth`: score >= 0.67
- `Medium Growth`: 0.40 <= score < 0.67
- `Low Growth`: score < 0.40

---

## 6) API Documentation

Base URL: `http://localhost:8000`

### `GET /api/health`
Service status check.

### `POST /api/ingest/simulate`
Generate mock municipal + market dataset.

Request body:
```json
{
  "zone_count": 120,
  "months": 12,
  "city": "Bengaluru",
  "center_lat": null,
  "center_lon": null
}
```
Notes:
- `city` supports built-in city presets (see `/api/cities`).
- `center_lat` and `center_lon` are optional custom coordinates.
- If custom coordinates are provided, they override city center.

### `POST /api/compute-scores`
Computes and persists zone scores using default or custom weights.

Example body:
```json
{
  "infrastructure": 0.35,
  "price_trend": 0.30,
  "rental_demand": 0.20,
  "listing_density_inverse": 0.15
}
```
> Weights must sum to `1.0`.

### `GET /api/zones`
Returns zone-wise predictions with optional filters:
- `category` (`High Growth`, `Medium Growth`, `Low Growth`)
- `start_date` (`YYYY-MM-DD`)
- `end_date` (`YYYY-MM-DD`)

### `GET /api/zones/{zone_id}`
Returns zone-level prediction and historical records.

### `GET /api/summary`
Returns total zones, average growth score, and category distribution.

### `GET /api/cities`
Returns supported city presets and center coordinates used by the simulator.

### `GET /api/filter-metadata`
Returns dataset date boundaries (`min_date`, `max_date`) for safe filter selection in UI.

Interactive OpenAPI docs: `http://localhost:8000/docs`

---

## 7) Frontend Dashboard Features

- Interactive geospatial map centered on city coordinates
- Color-based growth intensity:
  - **Red** -> High growth
  - **Yellow/Orange** -> Medium growth
  - **Blue** -> Low growth
- Radius scales with growth score (heatmap-like effect)
- Filters:
  - Growth category
  - Date range
- Tooltip + popup metrics:
  - growth score, class, infra score, price growth, rental yield, listing density
- Dataset regeneration controls:
  - city selection
  - optional custom latitude/longitude
  - number of zones
  - time window in months
- map auto-centers to the generated zone cluster

---

## 8) Setup and Run

## Prerequisites
- Python 3.10+ (or compatible with installed dependencies)
- Node.js 18+

### Step A: Run Backend
```bash
cd backend
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Step B: Run Frontend
```bash
cd frontend
npm install
npm run dev
```

Optional API base override (`frontend/.env`):
```env
VITE_API_BASE=http://127.0.0.1:8000/api
```

### Access
- Dashboard: `http://localhost:5173`
- API docs: `http://localhost:8000/docs`

---

## 9) Quick Test Flow

1. Open dashboard and verify map loads zones.
2. Change category filter to `High Growth`.
3. Set date range and apply filters.
4. In `Simulate Data`, choose a different city (or provide custom lat/lon).
5. Click `Regenerate Dataset` with desired zone/month values.
6. Confirm map re-centers and summary updates for the new location.
7. Check API docs and run `/api/zones` directly.

---

## 10) Non-Functional Design Notes

- Modular backend functions for ingestion, scoring, and API exposure
- Scalable for medium datasets (vectorized Pandas operations)
- Explainable outputs for decision support (transparent weighted model)
- Easy migration path from CSV to relational/noSQL persistence

---

## 11) Future Improvements

- Replace simulated ingestion with real APIs/scrapers
- Add PostgreSQL or MongoDB persistence
- Add true heatmap tile layer plugin
- Add optional ML baseline (Linear Regression / Random Forest) and compare with weighted model
- Add authentication and role-based views for enterprise deployment
