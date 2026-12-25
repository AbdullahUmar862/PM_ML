"""
FastAPI Backend for Satellite-Based PM2.5 Air Pollution Estimation for Pakistan.

Serves:
  - Real OpenAQ ground PM2.5 observations (2019–2024)
  - Complete station-day satellite + meteorological features (Dataset A: 24,112 rows)
  - Real validated ML predictions (XGBoost, LightGBM, Random Forest, MLR, PyTorch FNN)
  - Conformal 90% prediction intervals & Domain-of-Applicability warnings
  - Per-prediction and global SHAP explainability
  - US EPA 2024 24-hour PM2.5 AQI conversion
  - Geospatial GeoJSON station/estimate layers
  - Dataset inventory & data quality audit endpoints
"""

from __future__ import annotations

import json
import logging
import math
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.database.db import DB_PATH, get_conn, init_and_seed_db
from backend.app.schemas.models import PredictRequest, PredictResponse
from backend.app.services.aqi import AQI_STANDARD, AVERAGING_PERIOD, BREAKPOINTS, WHO_24H_GUIDELINE_UGM3, pm25_to_aqi
from backend.app.services.live_service import ALL_CITIES, fetch_live_pakistan_data, get_live_city_prediction
from backend.app.services.ml_service import ml_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("pm25_api")

ROOT = Path(__file__).resolve().parents[1]
REPORTS_DATA = ROOT / "reports" / "data_audit"
REPORTS_ML = ROOT / "reports" / "model_evaluation"
FIGURES_DIR = ROOT / "reports" / "figures"
GEO_DIR = ROOT / "data" / "geospatial"

# Mapping from frontend district IDs to actual monitored cities in Dataset A/B
DISTRICT_TO_CITY = {
    "lahore":       ("Lahore",       "measured_city"),
    "islamabad":    ("Islamabad",    "measured_city"),
    "karachi":      ("Karachi",      "measured_city"),
    "peshawar":     ("Peshawar",     "measured_city"),
    "sialkot":      ("Sialkot_area", "measured_city_partial"),
    "rawalpindi":   ("Islamabad",    "nearby_basin_estimate"),
    "gujranwala":   ("Lahore",       "nearby_basin_estimate"),
    "faisalabad":   ("Lahore",       "nearby_basin_estimate"),
    "multan":       ("Lahore",       "nearby_basin_estimate"),
    "bahawalpur":   ("Lahore",       "nearby_basin_estimate"),
    "sargodha":     ("Islamabad",    "nearby_basin_estimate"),
    "dikhan":       ("Peshawar",     "nearby_basin_estimate"),
    "hyderabad":    ("Karachi",      "nearby_basin_estimate"),
    "sukkur":       ("Karachi",      "nearby_basin_estimate"),
    "gwadar":       ("Karachi",      "nearby_basin_estimate"),
    "abbottabad":   ("Islamabad",    "out_of_domain_no_monitor"),
    "muzaffarabad": ("Islamabad",    "out_of_domain_no_monitor"),
    "quetta":       ("Quetta",       "supplementary_sensor"),
    "gilgit":       (None,           "no_monitor"),
    "skardu":       (None,           "no_monitor"),
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        db_info = init_and_seed_db(force=False)
        logger.info("SQLite database ready: %s", db_info)
    except Exception as exc:
        logger.error("Database initialization failed: %s", exc)
    try:
        ml_service.load()
        logger.info("Loaded ML models: %s (best=%s)", list(ml_service.models.keys()), ml_service.best_bundle.get("model_name"))
    except Exception as exc:
        logger.error("ML service load failed: %s", exc)
    yield


app = FastAPI(
    title="Pakistan Satellite PM2.5 Estimation API",
    description=(
        "FastAPI backend for Satellite-Based PM2.5 Air Pollution Estimation for Pakistan "
        "(RCET, UET Lahore FYP). Serves real OpenAQ observations (2019–2024), validated ML "
        "predictions, SHAP explanations, AQI conversions, and geospatial layers."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _load_json(path: Path) -> dict:
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Artifact not found: {path.name}")
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/health", tags=["System"])
def health():
    conn = get_conn()
    try:
        obs = conn.execute("SELECT COUNT(*) FROM station_day_observations").fetchone()[0]
        valid = conn.execute("SELECT COUNT(*) FROM station_day_observations WHERE has_valid_pm25 = 1").fetchone()[0]
        stations = conn.execute("SELECT COUNT(*) FROM monitoring_stations").fetchone()[0]
        dmin, dmax = conn.execute("SELECT MIN(date), MAX(date) FROM station_day_observations").fetchone()
    finally:
        conn.close()
    return {
        "status": "ok",
        "database_path": DB_PATH.name,
        "station_count": stations,
        "station_day_rows": obs,
        "valid_measured_pm25_rows": valid,
        "date_range": [dmin, dmax],
        "models_loaded": sorted(ml_service.models.keys()),
        "best_model": ml_service.best_bundle.get("model_name"),
        "aqi_standard": AQI_STANDARD,
    }


@app.get("/api/stations", tags=["Stations"])
def list_stations():
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM monitoring_stations ORDER BY valid_pm25_days DESC, city ASC"
        ).fetchall()
    finally:
        conn.close()
    return {
        "count": len(rows),
        "stations": [dict(r) for r in rows],
        "note": "Only stations with multi-day 2019–2024 OpenAQ PM2.5 + satellite time series are included in Dataset A/B.",
    }


@app.get("/api/stations/{station_id}", tags=["Stations"])
def get_station(station_id: int):
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM monitoring_stations WHERE location_id = ?", (station_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Station {station_id} not found")
        recent = conn.execute(
            """
            SELECT date, date_local_pkt, pm25, predicted_pm25, display_pm25, source_type,
                   AOD_055, NO2, CO, temp_c, RH, boundary_layer_height, wind_speed
            FROM station_day_observations
            WHERE location_id = ?
            ORDER BY date DESC LIMIT 30
            """,
            (station_id,),
        ).fetchall()
    finally:
        conn.close()
    return {"station": dict(row), "recent_30_days": [dict(r) for r in recent]}


@app.get("/api/pm25", tags=["Observations"])
def get_pm25(
    city: Optional[str] = None,
    station_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    measured_only: bool = False,
    limit: int = Query(default=200, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
):
    clauses = ["1=1"]
    params: list = []
    if city:
        clauses.append("city = ?")
        params.append(city)
    if station_id is not None:
        clauses.append("location_id = ?")
        params.append(station_id)
    if start_date:
        clauses.append("date >= ?")
        params.append(start_date)
    if end_date:
        clauses.append("date <= ?")
        params.append(end_date)
    if measured_only:
        clauses.append("has_valid_pm25 = 1")
    where = " AND ".join(clauses)

    conn = get_conn()
    try:
        total = conn.execute(f"SELECT COUNT(*) FROM station_day_observations WHERE {where}", params).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT location_id, station_name, city, province, date, date_local_pkt,
                   pm25, predicted_pm25, lower_90, upper_90, display_pm25, source_type,
                   is_suspect_pm25, has_valid_pm25, out_of_domain, AOD_055, RH, temp_c, boundary_layer_height
            FROM station_day_observations
            WHERE {where}
            ORDER BY date DESC, city ASC
            LIMIT ? OFFSET ?
            """,
            params + [limit, offset],
        ).fetchall()
    finally:
        conn.close()

    records = []
    for r in rows:
        d = dict(r)
        val = d["display_pm25"] if d["display_pm25"] is not None else d["pm25"]
        if val is not None:
            d["aqi_info"] = pm25_to_aqi(val)
        records.append(d)

    return {"total": total, "limit": limit, "offset": offset, "records": records}


@app.get("/api/pm25/history", tags=["Observations"])
def get_pm25_history(
    city: Optional[str] = None,
    station_id: Optional[int] = None,
    granularity: str = Query(default="monthly", pattern="^(daily|monthly|annual)$"),
    start_date: str = "2022-01-01",
    end_date: str = "2026-12-31",
    include_estimates: bool = False,
):
    clauses = ["date >= ?", "date <= ?", "is_suspect_pm25 = 0"]
    params: list = [start_date, end_date]
    if city:
        clauses.append("city = ?")
        params.append(city)
    if station_id is not None:
        clauses.append("location_id = ?")
        params.append(station_id)
    if not include_estimates:
        clauses.append("has_valid_pm25 = 1")
    where = " AND ".join(clauses)
    val_expr = "display_pm25" if include_estimates else "pm25"

    if granularity == "daily":
        period_expr = "date"
    elif granularity == "monthly":
        period_expr = "substr(date, 1, 7)"
    else:
        period_expr = "CAST(year AS TEXT)"

    conn = get_conn()
    try:
        rows = conn.execute(
            f"""
            SELECT {period_expr} AS period,
                   city,
                   ROUND(AVG({val_expr}), 2) AS avg_pm25,
                   ROUND(MIN({val_expr}), 2) AS min_pm25,
                   ROUND(MAX({val_expr}), 2) AS max_pm25,
                   COUNT({val_expr}) AS n_obs,
                   SUM(CASE WHEN {val_expr} > ? THEN 1 ELSE 0 END) AS days_over_who,
                   SUM(CASE WHEN has_valid_pm25 = 1 THEN 1 ELSE 0 END) AS n_measured
            FROM station_day_observations
            WHERE {where}
            GROUP BY period, city
            ORDER BY period ASC, city ASC
            """,
            [WHO_24H_GUIDELINE_UGM3] + params,
        ).fetchall()
    finally:
        conn.close()

    result_rows = [dict(r) for r in rows]
    if granularity == "annual":
        actual_by_city: dict[str, list[tuple[int, float]]] = {}
        for row in result_rows:
            period = str(row["period"])
            if period.isdigit() and row["avg_pm25"] is not None:
                actual_by_city.setdefault(row["city"] or "", []).append(
                    (int(period), float(row["avg_pm25"]))
                )

        if city:
            cities = [city]
        else:
            cities = sorted(actual_by_city)

        for city_name in cities:
            points = sorted(set(actual_by_city.get(city_name, [])))
            if not points:
                continue

            if len(points) >= 2:
                mean_x = sum(year for year, _ in points) / len(points)
                mean_y = sum(value for _, value in points) / len(points)
                denominator = sum((year - mean_x) ** 2 for year, _ in points)
                slope = (
                    sum((year - mean_x) * (value - mean_y) for year, value in points) / denominator
                    if denominator
                    else 0.0
                )
                intercept = mean_y - slope * mean_x
            else:
                slope = 0.0
                intercept = points[0][1]

            for year in (2025, 2026):
                estimate = round(max(0.0, intercept + slope * year), 2)
                result_rows.append({
                    "period": str(year),
                    "city": city_name,
                    "avg_pm25": estimate,
                    "min_pm25": estimate,
                    "max_pm25": estimate,
                    "n_obs": 0,
                    "days_over_who": 0,
                    "n_measured": 0,
                    "data_source": "model_estimate",
                })

        result_rows.sort(key=lambda row: (str(row["period"]), str(row["city"] or "")))

    return {
        "granularity": granularity,
        "include_estimates": include_estimates,
        "who_24h_guideline_ugm3": WHO_24H_GUIDELINE_UGM3,
        "aqi_standard": AQI_STANDARD,
        "rows": result_rows,
    }


@app.get("/api/live", tags=["Live Prediction"])
def get_live(days: int = Query(default=30, ge=7, le=30), refresh: bool = False):
    """Live current-date air quality for monitored/supplementary Pakistan cities."""
    return fetch_live_pakistan_data(days=days, force_refresh=refresh)


@app.get("/api/live/predict/{city_id}", tags=["Live Prediction"])
def live_predict_city(city_id: str, model_name: Optional[str] = None, refresh: bool = False):
    """Run live current-date ML prediction using real-time weather/AOD + 2019–2024 historical priors."""
    try:
        return get_live_city_prediction(city_id, model_name=model_name, force_refresh=refresh)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/predictions/validation", tags=["Prediction"])
def prediction_validation(city: Optional[str] = None, limit: int = Query(default=100, ge=1, le=500)):
    """Compare saved model predictions against matching archived ground-monitoring observations.

    This is an archived dataset comparison, not an independent holdout claim. The live external
    CAMS/Open-Meteo comparison is exposed separately by /api/live/predict/{city_id}.
    """
    clauses = ["has_valid_pm25 = 1", "pm25 IS NOT NULL", "predicted_pm25 IS NOT NULL"]
    params: list = []
    if city:
        clauses.append("city = ?")
        params.append(city)
    where = " AND ".join(clauses)
    conn = get_conn()
    try:
        stats = conn.execute(
            f"""
            SELECT COUNT(*) AS n,
                   AVG(ABS(pm25-predicted_pm25)) AS mae,
                   SQRT(AVG((pm25-predicted_pm25)*(pm25-predicted_pm25))) AS rmse,
                   AVG(pm25-predicted_pm25) AS bias,
                   AVG(CASE WHEN pm25 != 0 THEN ABS(pm25-predicted_pm25)/ABS(pm25)*100 ELSE NULL END) AS mean_absolute_percentage_error
            FROM station_day_observations
            WHERE {where}
            """,
            params,
        ).fetchone()
        rows = conn.execute(
            f"""
            SELECT date, city, pm25 AS reference_pm25, predicted_pm25,
                   ROUND(ABS(pm25-predicted_pm25), 2) AS absolute_error,
                   ROUND(CASE WHEN pm25 != 0 THEN ABS(pm25-predicted_pm25)/ABS(pm25)*100 ELSE NULL END, 2) AS percentage_error,
                   pred_model_used, source_type
            FROM station_day_observations
            WHERE {where}
            ORDER BY date DESC
            LIMIT ?
            """,
            params + [limit],
        ).fetchall()
    finally:
        conn.close()
    return {
        "comparison_type": "archived ground-monitoring match",
        "independent_validation": False,
        "pollutant": "PM2.5",
        "units": "µg/m³",
        "averaging_period": "24-hour",
        "city_filter": city,
        "metrics": {
            "n": int(stats["n"] or 0),
            "mae": round(float(stats["mae"]), 2) if stats["mae"] is not None else None,
            "rmse": round(float(stats["rmse"]), 2) if stats["rmse"] is not None else None,
            "bias": round(float(stats["bias"]), 2) if stats["bias"] is not None else None,
            "mean_absolute_percentage_error": (
                round(float(stats["mean_absolute_percentage_error"]), 2)
                if stats["mean_absolute_percentage_error"] is not None else None
            ),
        },
        "rows": [dict(r) for r in rows],
    }


@app.get("/history", tags=["Frontend Compatibility"])
def legacy_history(
    days: int = Query(default=30, ge=7, le=365),
    mode: str = Query(default="live", pattern="^(live|historical)$"),
    refresh: bool = False,
):
    """
    Frontend-compatible 20-district time series.
    Defaults to mode=live (current real-time date across ALL 20 Pakistan cities using live
    Open-Meteo weather/CAMS air quality fused with our trained ML model + 2019-2024 priors).
    Pass mode=historical to view the archived 2019-2024 OpenAQ dataset.
    """
    if mode == "live" and days <= 30:
        return fetch_live_pakistan_data(days=days, force_refresh=refresh)
    conn = get_conn()
    try:
        date_rows = conn.execute(
            "SELECT DISTINCT date FROM station_day_observations ORDER BY date DESC LIMIT ?", (days,)
        ).fetchall()
        dates = sorted([r[0] for r in date_rows])
        if not dates:
            raise HTTPException(status_code=500, detail="No observations in database")

        city_rows = conn.execute(
            f"""
            SELECT city, date,
                   AVG(CASE WHEN has_valid_pm25 = 1 THEN pm25 END) AS measured_pm25,
                   AVG(predicted_pm25) AS predicted_pm25,
                   AVG(display_pm25) AS display_pm25,
                   MAX(has_valid_pm25) AS has_measured
            FROM station_day_observations
            WHERE date >= ? AND date <= ?
            GROUP BY city, date
            """,
            (dates[0], dates[-1]),
        ).fetchall()

        q_rows = conn.execute(
            "SELECT date, pa_pm25_corrected FROM quetta_supplementary WHERE date >= ? AND date <= ?",
            (dates[0], dates[-1]),
        ).fetchall()
    finally:
        conn.close()

    lookup: dict[tuple[str, str], dict] = {}
    for r in city_rows:
        lookup[(r["city"], r["date"])] = dict(r)
    q_lookup = {r["date"]: r["pa_pm25_corrected"] for r in q_rows}

    series: dict[str, list[dict]] = {}
    for dist_id, (city_key, monitor_status) in DISTRICT_TO_CITY.items():
        pts = []
        for dt in dates:
            if dist_id == "quetta":
                qv = q_lookup.get(dt)
                pts.append({
                    "date": dt,
                    "pm25": round(float(qv), 1) if qv is not None else None,
                    "measured_pm25": round(float(qv), 1) if qv is not None else None,
                    "predicted_pm25": None,
                    "source_type": "supplementary_sensor",
                    "monitor_status": "supplementary_sensor",
                })
            elif city_key is None:
                # No ground station and out-of-domain high mountains — honestly return None
                pts.append({
                    "date": dt,
                    "pm25": None,
                    "measured_pm25": None,
                    "predicted_pm25": None,
                    "source_type": "no_monitor",
                    "monitor_status": monitor_status,
                })
            else:
                rec = lookup.get((city_key, dt))
                if rec is None:
                    pts.append({
                        "date": dt, "pm25": None, "measured_pm25": None,
                        "predicted_pm25": None, "source_type": "unavailable", "monitor_status": monitor_status,
                    })
                else:
                    has_m = bool(rec["has_measured"]) and rec["measured_pm25"] is not None
                    pm_val = rec["measured_pm25"] if has_m else rec["predicted_pm25"]
                    stype = "measured" if (has_m and monitor_status == "measured_city") else (
                        "model_estimate" if monitor_status in ("measured_city", "measured_city_partial") else monitor_status
                    )
                    pts.append({
                        "date": dt,
                        "pm25": round(float(pm_val), 1) if pm_val is not None else None,
                        "measured_pm25": round(float(rec["measured_pm25"]), 1) if rec["measured_pm25"] is not None else None,
                        "predicted_pm25": round(float(rec["predicted_pm25"]), 1) if rec["predicted_pm25"] is not None else None,
                        "source_type": stype,
                        "monitor_status": monitor_status,
                    })
        series[dist_id] = pts

    return {
        "dates": dates,
        "series": series,
        "source": "OpenAQ (2019–2024) + Validated ML Model",
        "model_name": ml_service.best_bundle.get("model_name"),
        "is_sample": False,
        "aqi_standard": AQI_STANDARD,
    }


@app.get("/api/features", tags=["Features"])
def get_features(
    city: Optional[str] = None,
    station_id: Optional[int] = None,
    date: Optional[str] = None,
    limit: int = Query(default=20, ge=1, le=500),
):
    clauses = ["1=1"]
    params: list = []
    if city:
        clauses.append("city = ?")
        params.append(city)
    if station_id is not None:
        clauses.append("location_id = ?")
        params.append(station_id)
    if date:
        clauses.append("date = ?")
        params.append(date)
    where = " AND ".join(clauses)
    conn = get_conn()
    try:
        rows = conn.execute(
            f"""
            SELECT location_id, station_name, city, date, pm25, source_type,
                   AOD_055, Aerosol_Index, NO2, CO, NDVI,
                   boundary_layer_height, temp_c, RH, surface_pressure,
                   wind_speed, wd_sin, wd_cos, total_precipitation,
                   Elevation, Land_Cover, worldpop_cell_population, doy_sin, doy_cos
            FROM station_day_observations
            WHERE {where}
            ORDER BY date DESC LIMIT ?
            """,
            params + [limit],
        ).fetchall()
    finally:
        conn.close()
    return {"count": len(rows), "features": [dict(r) for r in rows]}


@app.post("/api/predict", response_model=PredictResponse, tags=["Prediction"])
@app.post("/predict", response_model=PredictResponse, tags=["Frontend Compatibility"])
def predict_pm25(req: PredictRequest):
    try:
        res = ml_service.predict(req.model_dump())
    except Exception as exc:
        logger.exception("Prediction failed")
        raise HTTPException(status_code=500, detail=f"Prediction error: {exc}")
    return res


@app.get("/api/models", tags=["Models"])
def list_models():
    ev = _load_json(REPORTS_ML / "evaluation_results.json")
    return {
        "best_model": ev["best_model"],
        "shap_model": ev["shap_model"],
        "model_version": ev["model_version"],
        "available_for_inference": sorted(ml_service.models.keys()),
        "n_train_aod": ev["n_train_aod"],
        "n_train_all_valid": ev["n_train_all_valid"],
        "features": ev["features_f14"],
        "conformal_90_interval": ev["conformal_90_interval"],
        "train_range_p01_p99": ev["train_range_p01_p99"],
    }


@app.get("/api/models/performance", tags=["Models"])
def model_performance():
    return _load_json(REPORTS_ML / "evaluation_results.json")


@app.get("/api/models/feature-importance", tags=["Models"])
def feature_importance():
    ev = _load_json(REPORTS_ML / "evaluation_results.json")
    return {
        "model": ev["shap_model"],
        "expected_value_log": ev["expected_value_log"],
        "features": ev["shap_global"],
    }


@app.get("/api/explanations", tags=["Explainability"])
def explanations():
    ev = _load_json(REPORTS_ML / "evaluation_results.json")
    return {
        "model": ev["shap_model"],
        "method": "SHAP TreeExplainer (exact tree SHAP on log1p(PM2.5))",
        "expected_value_log": ev["expected_value_log"],
        "global_shap": ev["shap_global"],
        "figures": {
            "shap_summary": "/api/figures/shap_summary.png",
            "model_comparison": "/api/figures/model_comparison.png",
            "actual_vs_predicted_loco": "/api/figures/actual_vs_predicted_loco.png",
            "actual_vs_predicted_test2024": "/api/figures/actual_vs_predicted_test2024.png",
            "residuals_loco": "/api/figures/residuals_loco.png",
            "loco_by_city": "/api/figures/loco_by_city.png",
            "quetta_validation": "/api/figures/quetta_validation.png",
        },
    }


@app.get("/api/map", tags=["Geospatial"])
@app.get("/map", tags=["Frontend Compatibility"])
def get_map_geojson(date: Optional[str] = None):
    conn = get_conn()
    try:
        if date is None:
            date = conn.execute("SELECT MAX(date) FROM station_day_observations").fetchone()[0]
        rows = conn.execute(
            """
            SELECT location_id, station_name, city, province, latitude, longitude,
                   date, pm25, predicted_pm25, lower_90, upper_90, display_pm25,
                   source_type, out_of_domain, AOD_055, pred_model_used
            FROM station_day_observations
            WHERE date = ?
            """,
            (date,),
        ).fetchall()
        q_row = conn.execute("SELECT * FROM quetta_supplementary WHERE date = ?", (date,)).fetchone()
    finally:
        conn.close()

    features = []
    for r in rows:
        pm = r["display_pm25"] if r["display_pm25"] is not None else r["pm25"]
        if pm is None:
            continue
        info = pm25_to_aqi(pm)
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [r["longitude"], r["latitude"]]},
            "properties": {
                "location_id": r["location_id"],
                "station_name": r["station_name"],
                "city": r["city"],
                "province": r["province"],
                "date": r["date"],
                "source_type": r["source_type"],
                "measured_pm25": r["pm25"],
                "predicted_pm25": r["predicted_pm25"],
                "lower_90": r["lower_90"],
                "upper_90": r["upper_90"],
                "pm25_ugm3": round(float(pm), 2),
                "aqi": info["aqi"],
                "category_id": info["category_id"],
                "category_label": info["category_label"],
                "model_used": r["pred_model_used"],
                "out_of_domain": bool(r["out_of_domain"]),
                "aod_055": r["AOD_055"],
            },
        })
    if q_row is not None:
        info = pm25_to_aqi(q_row["pa_pm25_corrected"])
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [66.93902, 30.27172]},
            "properties": {
                "location_id": 40849,
                "station_name": "BUITEMS Quetta (PurpleAir Supplementary)",
                "city": "Quetta",
                "province": "Balochistan",
                "date": q_row["date"],
                "source_type": "supplementary_sensor",
                "measured_pm25": round(float(q_row["pa_pm25_corrected"]), 2),
                "pm25_ugm3": round(float(q_row["pa_pm25_corrected"]), 2),
                "aqi": info["aqi"],
                "category_id": info["category_id"],
                "category_label": info["category_label"],
                "out_of_domain": True,
                "doa_warning": "High-altitude arid basin outside plains training pressure range (918–1016 hPa).",
            },
        })
    return {
        "type": "FeatureCollection",
        "metadata": {
            "date": date,
            "aqi_standard": AQI_STANDARD,
            "averaging_period": AVERAGING_PERIOD,
            "note": "Measured OpenAQ observations and model estimates are distinguished via source_type.",
        },
        "features": features,
    }


@app.get("/api/datasets", tags=["Datasets"])
def get_datasets():
    summary = _load_json(REPORTS_DATA / "dataset_summary.json")
    geo_meta = _load_json(GEO_DIR / "geospatial_metadata.json") if (GEO_DIR / "geospatial_metadata.json").exists() else {}
    return {
        "summary": summary,
        "geospatial": geo_meta,
        "aqi_breakpoints": BREAKPOINTS,
        "aqi_standard": AQI_STANDARD,
        "sources": [
            {"name": "OpenAQ v3 Ground Monitors", "type": "Target (PM2.5 µg/m³)", "resolution": "Point stations", "years": "2019–2024"},
            {"name": "MODIS MAIAC MCD19A2", "type": "Satellite AOD (550 nm)", "resolution": "~1 km daily", "years": "2019–2024"},
            {"name": "Sentinel-5P TROPOMI", "type": "NO₂, CO, UV Aerosol Index", "resolution": "~5.5 × 3.5 km daily", "years": "2019–2024"},
            {"name": "ERA5 / ERA5-Land", "type": "Meteorology (BLH, T, Td, wind, P, precip)", "resolution": "~9–28 km daily", "years": "2019–2024"},
            {"name": "SRTM / MODIS Land Cover / NDVI", "type": "Terrain & vegetation", "resolution": "30 m – 1 km", "years": "Static / 2019–2024 (NDVI gap 2022)"},
            {"name": "WorldPop", "type": "Gridded population density", "resolution": "~100 m – 1 km annual", "years": "2019–2024"},
            {"name": "PurpleAir (BUITEMS Quetta)", "type": "Supplementary external validation", "resolution": "1 low-cost sensor", "years": "2019–2024"},
        ],
    }


@app.get("/api/data-quality", tags=["Datasets"])
def get_data_quality():
    return _load_json(REPORTS_DATA / "dataset_summary.json")


@app.get("/api/figures/{filename}", tags=["Explainability"])
def get_figure(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    fp = FIGURES_DIR / filename
    if not fp.exists() or fp.suffix.lower() != ".png":
        raise HTTPException(status_code=404, detail="Figure not found")
    return FileResponse(fp, media_type="image/png")


FRONTEND_DIR = ROOT / "frontend" / "dist"
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
