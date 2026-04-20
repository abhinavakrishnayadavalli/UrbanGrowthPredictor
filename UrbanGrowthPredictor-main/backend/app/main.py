from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ZONES_FILE = DATA_DIR / "zones.csv"

WEIGHTS = {
    "infrastructure": 0.35,
    "price_trend": 0.30,
    "rental_demand": 0.20,
    "listing_density_inverse": 0.15,
}

CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


class IngestRequest(BaseModel):
    zone_count: int = Field(default=120, ge=25, le=600)
    months: int = Field(default=12, ge=6, le=36)
    city: str = Field(default="Bengaluru")
    center_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    center_lon: float | None = Field(default=None, ge=-180.0, le=180.0)


class WeightConfig(BaseModel):
    infrastructure: float = Field(default=0.35, ge=0.0, le=1.0)
    price_trend: float = Field(default=0.30, ge=0.0, le=1.0)
    rental_demand: float = Field(default=0.20, ge=0.0, le=1.0)
    listing_density_inverse: float = Field(default=0.15, ge=0.0, le=1.0)


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _normalize(series: pd.Series) -> pd.Series:
    span = series.max() - series.min()
    if span == 0:
        return pd.Series(np.zeros(len(series)), index=series.index)
    return (series - series.min()) / span


def _classify(score: float) -> Literal["High Growth", "Medium Growth", "Low Growth"]:
    if score >= 0.67:
        return "High Growth"
    if score >= 0.40:
        return "Medium Growth"
    return "Low Growth"


def _resolve_center(city: str, center_lat: float | None, center_lon: float | None) -> tuple[float, float]:
    if center_lat is not None and center_lon is not None:
        return center_lat, center_lon
    return CITY_CENTERS.get(city, CITY_CENTERS["Bengaluru"])


def _simulate_dataset(zone_count: int, months: int, center: tuple[float, float]) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    city_center_lat, city_center_lon = center
    start_date = pd.Timestamp(date.today().replace(day=1)) - pd.DateOffset(months=months - 1)
    rows: list[dict] = []

    for i in range(zone_count):
        zone_id = f"ZONE-{i + 1:03d}"
        lat = city_center_lat + rng.normal(0, 0.09)
        lon = city_center_lon + rng.normal(0, 0.09)
        infra_base = np.clip(rng.normal(65, 18), 5, 100)
        listing_base = np.clip(rng.normal(280, 130), 20, 900)
        price_base = np.clip(rng.normal(5200, 1600), 1500, 14500)
        rental_base = np.clip(rng.normal(64, 20), 10, 100)

        for m in range(months):
            dt = (start_date + pd.DateOffset(months=m)).date().isoformat()
            momentum = m / max(1, months - 1)
            infra_score = np.clip(infra_base + 18 * momentum + rng.normal(0, 4), 0, 100)
            price_psf = np.clip(price_base * (1 + 0.025 * momentum) + rng.normal(0, 120), 1200, 18000)
            rental_demand = np.clip(rental_base + 10 * momentum + rng.normal(0, 5), 0, 100)
            listing_density = np.clip(listing_base + rng.normal(0, 28), 5, 1100)
            rental_price = np.clip(price_psf * rng.uniform(0.005, 0.010), 12, 250)
            zoning_change = int(rng.choice([0, 1], p=[0.83, 0.17]))

            rows.append(
                {
                    "zone_id": zone_id,
                    "date": dt,
                    "latitude": round(float(lat), 6),
                    "longitude": round(float(lon), 6),
                    "infra_score": round(float(infra_score), 2),
                    "price_per_sqft": round(float(price_psf), 2),
                    "rental_price_per_sqft": round(float(rental_price), 2),
                    "rental_demand": round(float(rental_demand), 2),
                    "listing_density": round(float(listing_density), 2),
                    "zoning_change": zoning_change,
                }
            )
    return pd.DataFrame(rows)


def _compute_scores(df: pd.DataFrame, weight_cfg: dict[str, float]) -> pd.DataFrame:
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date", "zone_id", "latitude", "longitude"])
    df = df.fillna(df.median(numeric_only=True))
    df = df.sort_values(["zone_id", "date"])

    grouped = df.groupby("zone_id", as_index=False).agg(
        latitude=("latitude", "last"),
        longitude=("longitude", "last"),
        infra_score=("infra_score", "mean"),
        listing_density=("listing_density", "mean"),
        rental_demand=("rental_demand", "mean"),
        price_start=("price_per_sqft", "first"),
        price_end=("price_per_sqft", "last"),
        rental_price_mean=("rental_price_per_sqft", "mean"),
        zoning_change_count=("zoning_change", "sum"),
        latest_date=("date", "last"),
    )

    grouped["price_growth_rate"] = (
        (grouped["price_end"] - grouped["price_start"]) / grouped["price_start"].replace(0, np.nan)
    ).fillna(0)
    grouped["rental_yield_ratio"] = (grouped["rental_price_mean"] * 12) / grouped["price_end"].replace(0, np.nan)
    grouped["rental_yield_ratio"] = grouped["rental_yield_ratio"].fillna(0)
    grouped["infrastructure_impact"] = np.clip(
        grouped["infra_score"] * (1 + grouped["zoning_change_count"] * 0.06), 0, 100
    )
    grouped["listing_density_inverse"] = 1 / (1 + grouped["listing_density"])

    grouped["infra_score_n"] = _normalize(grouped["infrastructure_impact"])
    grouped["price_growth_rate_n"] = _normalize(grouped["price_growth_rate"])
    grouped["rental_yield_ratio_n"] = _normalize(grouped["rental_yield_ratio"])
    grouped["listing_density_inverse_n"] = _normalize(grouped["listing_density_inverse"])

    grouped["growth_score"] = (
        grouped["infra_score_n"] * weight_cfg["infrastructure"]
        + grouped["price_growth_rate_n"] * weight_cfg["price_trend"]
        + grouped["rental_yield_ratio_n"] * weight_cfg["rental_demand"]
        + grouped["listing_density_inverse_n"] * weight_cfg["listing_density_inverse"]
    )
    grouped["growth_score"] = grouped["growth_score"].round(4)
    grouped["growth_category"] = grouped["growth_score"].apply(_classify)
    grouped["latest_date"] = grouped["latest_date"].dt.date.astype(str)
    return grouped


def _load_or_create_data() -> pd.DataFrame:
    _ensure_data_dir()
    if not ZONES_FILE.exists():
        seed = _simulate_dataset(zone_count=120, months=12, center=CITY_CENTERS["Bengaluru"])
        seed.to_csv(ZONES_FILE, index=False)
    return pd.read_csv(ZONES_FILE)


app = FastAPI(
    title="Predictive Urban Growth API",
    description="Data ingestion, feature engineering, and growth hotspot prediction APIs.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "time": datetime.utcnow().isoformat()}


@app.post("/api/ingest/simulate")
def ingest_simulated_data(payload: IngestRequest) -> dict[str, int | str]:
    center = _resolve_center(payload.city, payload.center_lat, payload.center_lon)
    df = _simulate_dataset(zone_count=payload.zone_count, months=payload.months, center=center)
    _ensure_data_dir()
    df.to_csv(ZONES_FILE, index=False)
    return {
        "rows_written": len(df),
        "zones": payload.zone_count,
        "months": payload.months,
        "city": payload.city,
    }


@app.post("/api/compute-scores")
def compute_scores(weights: WeightConfig | None = None) -> dict[str, str | int]:
    raw_df = _load_or_create_data()
    weight_cfg = weights.model_dump() if weights else WEIGHTS
    total = sum(weight_cfg.values())
    if not np.isclose(total, 1.0, atol=1e-6):
        raise HTTPException(status_code=400, detail="Weights must sum to 1.0")

    scored = _compute_scores(raw_df, weight_cfg)
    scored.to_csv(DATA_DIR / "zone_scores.csv", index=False)
    return {"message": "Scores computed", "zones_scored": len(scored)}


@app.get("/api/zones")
def get_zones(
    category: str | None = Query(default=None),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> list[dict]:
    raw_df = _load_or_create_data()
    if start_date:
        raw_df = raw_df[pd.to_datetime(raw_df["date"]) >= pd.to_datetime(start_date)]
    if end_date:
        raw_df = raw_df[pd.to_datetime(raw_df["date"]) <= pd.to_datetime(end_date)]

    scored = _compute_scores(raw_df, WEIGHTS)
    if category:
        scored = scored[scored["growth_category"].str.lower() == category.lower()]

    return scored.to_dict(orient="records")


@app.get("/api/zones/{zone_id}")
def get_zone_detail(zone_id: str) -> dict:
    raw_df = _load_or_create_data()
    zone_history = raw_df[raw_df["zone_id"] == zone_id].copy()
    if zone_history.empty:
        raise HTTPException(status_code=404, detail=f"Zone {zone_id} not found")

    zone_history["date"] = pd.to_datetime(zone_history["date"]).dt.date.astype(str)
    scored = _compute_scores(raw_df, WEIGHTS)
    zone_score = scored[scored["zone_id"] == zone_id].to_dict(orient="records")
    if not zone_score:
        raise HTTPException(status_code=404, detail=f"No score found for {zone_id}")

    return {"zone": zone_score[0], "history": zone_history.to_dict(orient="records")}


@app.get("/api/summary")
def get_summary() -> dict:
    scored = _compute_scores(_load_or_create_data(), WEIGHTS)
    category_counts = scored["growth_category"].value_counts().to_dict()
    return {
        "total_zones": int(len(scored)),
        "avg_growth_score": float(scored["growth_score"].mean().round(4)),
        "category_distribution": category_counts,
    }


@app.get("/api/filter-metadata")
def get_filter_metadata() -> dict:
    raw = _load_or_create_data().copy()
    raw["date"] = pd.to_datetime(raw["date"], errors="coerce")
    raw = raw.dropna(subset=["date"])
    if raw.empty:
        return {"min_date": None, "max_date": None}
    return {
        "min_date": raw["date"].min().date().isoformat(),
        "max_date": raw["date"].max().date().isoformat(),
    }


@app.get("/api/cities")
def get_supported_cities() -> dict:
    return {"cities": [{"name": name, "lat": lat, "lon": lon} for name, (lat, lon) in CITY_CENTERS.items()]}
