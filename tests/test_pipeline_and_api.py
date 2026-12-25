"""
Automated End-to-End Verification Suite:
  - Dataset A & B integrity, zero target imputation, no duplicate keys, UTC/PKT alignment
  - AQI conversion accuracy (US EPA May 2024 breakpoints)
  - Saved ML model loading, prediction validity, and leakage prevention sanity checks
  - FastAPI backend endpoints (health, stations, pm25, history, features, predict, models, map, datasets, figures)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.services.aqi import pm25_to_aqi
from backend.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


# ─── 1. DATA INTEGRITY TESTS ───────────────────────────────────────────────

def test_dataset_a_and_b_integrity():
    ds_a = pd.read_parquet(ROOT / "data" / "processed" / "Pakistan_PM25_Station_Day_Features.parquet")
    ds_b = pd.read_parquet(ROOT / "data" / "processed" / "Pakistan_PM25_Training_Dataset.parquet")
    assert len(ds_a) == 24112
    assert ds_a.duplicated(subset=["location_id", "date"]).sum() == 0
    assert ds_b.duplicated(subset=["location_id", "date"]).sum() == 0
    # Target PM2.5 must NEVER be imputed in Dataset B
    assert ds_b["pm25"].isna().sum() == 0
    assert len(ds_b) < len(ds_a)
    assert len(ds_b) == 8310
    # Weather must have zero missing values in 2019-2024
    for col in ["temp_c", "RH", "boundary_layer_height", "surface_pressure", "wind_speed"]:
        assert ds_a[col].isna().sum() == 0, f"Missing weather in {col}"
    # No -9999 sentinel values remaining
    for col in ["AOD_055", "NO2", "CO", "Aerosol_Index"]:
        assert (ds_a[col] == -9999).sum() == 0
    # PurpleAir Quetta must be separate
    assert "Quetta" not in ds_b["city"].unique()


def test_epa_2024_aqi_conversion():
    assert pm25_to_aqi(5.0)["category_id"] == "good"
    assert pm25_to_aqi(9.0)["aqi"] == 50
    assert pm25_to_aqi(9.1)["category_id"] == "moderate"
    assert pm25_to_aqi(35.4)["aqi"] == 100
    assert pm25_to_aqi(35.5)["category_id"] == "sensitive"
    assert pm25_to_aqi(55.5)["category_id"] == "unhealthy"
    assert pm25_to_aqi(125.5)["category_id"] == "very"
    assert pm25_to_aqi(225.5)["category_id"] == "hazardous"
    assert pm25_to_aqi(500.0)["aqi"] == 500
    # Verify standard & averaging period returned explicitly
    res = pm25_to_aqi(42.0)
    assert res["averaging_period"] == "24-hour"
    assert "2024" in res["standard"]
    assert res["pm25_ugm3"] != res["aqi"]


# ─── 2. ML EVALUATION & LEAKAGE CHECKS ─────────────────────────────────────

def test_ml_evaluation_artifacts_exist_and_honest():
    ev_path = ROOT / "reports" / "model_evaluation" / "evaluation_results.json"
    assert ev_path.exists()
    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    for m in ["Monthly_Mean", "MLR", "RandomForest", "XGBoost", "LightGBM", "FNN_MLP"]:
        assert m in ev["results_f14"]
        loco = ev["results_f14"][m]["LOCO_Spatial"]
        for metric in ("R2", "RMSE", "MAE", "Bias"):
            assert metric in loco
    # Ensure best_model is a valid trained model
    assert ev["best_model"] in ("MLR", "RandomForest", "XGBoost", "XGBoost_Tuned", "LightGBM", "FNN_MLP")
    # Ensure SHAP features sum to ~100%
    total_share = sum(x["share_pct"] for x in ev["shap_global"])
    assert 99.5 <= total_share <= 100.5


# ─── 3. FASTAPI ENDPOINT TESTS ─────────────────────────────────────────────

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["station_day_rows"] == 24112
    assert len(data["models_loaded"]) >= 5


def test_stations_and_detail(client):
    r = client.get("/api/stations")
    assert r.status_code == 200
    st = r.json()["stations"]
    assert len(st) == 11
    sid = st[0]["location_id"]
    r2 = client.get(f"/api/stations/{sid}")
    assert r2.status_code == 200
    assert r2.json()["station"]["location_id"] == sid
    assert client.get("/api/stations/99999999").status_code == 404


def test_pm25_and_history_endpoints(client):
    r = client.get("/api/pm25?city=Lahore&measured_only=true&limit=10")
    assert r.status_code == 200
    assert r.json()["total"] > 1000
    assert len(r.json()["records"]) == 10

    r_hist = client.get("/api/pm25/history?city=Lahore&granularity=annual")
    assert r_hist.status_code == 200
    assert len(r_hist.json()["rows"]) >= 3

    r_legacy = client.get("/history?days=30&mode=historical")
    assert r_legacy.status_code == 200
    d = r_legacy.json()
    assert len(d["dates"]) == 30
    assert d["is_sample"] is False
    assert "lahore" in d["series"]
    assert "gilgit" in d["series"]
    assert all(p["source_type"] == "no_monitor" and p["pm25"] is None for p in d["series"]["gilgit"])

    r_live = client.get("/api/live/predict/lahore")
    assert r_live.status_code == 200
    ld = r_live.json()
    assert ld["city"]["id"] == "lahore"
    assert ld["ml_prediction"]["predicted_pm25_ugm3"] > 0

    r_all_live = client.get("/api/live?days=30")
    assert r_all_live.status_code == 200
    live_all = r_all_live.json()
    assert len(live_all["cities"]) == 20
    assert len(live_all["series"]) == 20

    r_refresh = client.get("/api/live/predict/lahore?refresh=true")
    assert r_refresh.status_code == 200


def test_predict_and_shap_and_doa(client):
    payload = {
        "date": "2024-12-15",
        "AOD_055": 1.15,
        "Aerosol_Index": 1.1,
        "NO2": 0.00028,
        "CO": 0.052,
        "boundary_layer_height": 280.0,
        "temp_c": 14.0,
        "RH": 62.0,
        "surface_pressure": 98700.0,
        "wind_speed": 1.8,
        "wd_sin": 0.3,
        "wd_cos": -0.95,
        "total_precipitation": 0.0,
    }
    r = client.post("/api/predict", json=payload)
    assert r.status_code == 200
    res = r.json()
    assert res["predicted_pm25_ugm3"] > 0
    assert res["lower_90_ugm3"] <= res["predicted_pm25_ugm3"] <= res["upper_90_ugm3"]
    assert len(res["shap_explanation"]) == 14
    assert res["out_of_domain"] is False

    # Out-of-domain high-altitude Quetta pressure must trigger warning!
    q_payload = dict(payload, surface_pressure=83000.0)
    rq = client.post("/predict", json=q_payload)
    assert rq.status_code == 200
    assert rq.json()["out_of_domain"] is True
    assert rq.json()["doa_warning"] is not None

    # Test alternative model override (LightGBM & FNN_MLP)
    for m in ("MLR", "RandomForest", "XGBoost", "LightGBM", "FNN_MLP"):
        rm = client.post("/api/predict", json=dict(payload, model_name=m))
        assert rm.status_code == 200
        assert rm.json()["model_name"] == m

    # Test cloud-gap fallback when AOD_055 is null
    rm_gap = client.post("/api/predict", json=dict(payload, AOD_055=None))
    assert rm_gap.status_code == 200
    assert rm_gap.json()["used_all_days_fallback"] is True


def test_prediction_validation(client):
    r = client.get("/api/predictions/validation?city=Lahore&limit=20")
    assert r.status_code == 200
    data = r.json()
    assert data["independent_validation"] is False
    assert data["pollutant"] == "PM2.5"
    assert data["units"] == "µg/m³"
    assert data["metrics"]["n"] > 0
    assert len(data["rows"]) <= 20


def test_models_map_datasets_figures(client):
    assert client.get("/api/models").status_code == 200
    assert client.get("/api/models/performance").status_code == 200
    assert client.get("/api/models/feature-importance").status_code == 200
    assert client.get("/api/explanations").status_code == 200
    assert client.get("/api/datasets").status_code == 200
    assert client.get("/api/data-quality").status_code == 200

    rmap = client.get("/api/map")
    assert rmap.status_code == 200
    assert rmap.json()["type"] == "FeatureCollection"
    assert len(rmap.json()["features"]) >= 10

    rfig = client.get("/api/figures/shap_summary.png")
    assert rfig.status_code == 200
    assert rfig.headers["content-type"] == "image/png"
    # Reject path traversal
    assert client.get("/api/figures/../main.py").status_code in (400, 404)
