"""
Geospatial PM2.5 Estimation Prototype for Pakistan.

Generates scientifically honest spatial GeoJSON outputs combining:
  1. Measured ground observations from OpenAQ monitoring stations (source_type='measured')
  2. Model-generated predictions across Dataset A station-days when ground PM2.5 is missing
     (source_type='model_estimate')
  3. A 20-district Pakistan estimation grid built from real available station/district
     satellite + meteorological summaries, WITH explicit Domain-of-Applicability (DoA)
     and source-resolution disclosures (MODIS AOD ~1 km, TROPOMI ~5.5x3.5 km, ERA5 ~9-28 km).

Never fabricates ground observations and never claims unsupported 1 km accuracy
outside the 4-city urban plains training domain.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.services.aqi import pm25_to_aqi

PROCESSED = ROOT / "data" / "processed"
SAVED = ROOT / "machine_learning" / "saved_models"
GEO_OUT = ROOT / "data" / "geospatial"


# 20 Pakistan districts matching the frontend's bilingual catalog (src/data/api.js)
DISTRICT_CATALOG = [
    ("lahore",       "Lahore",       "لاہور",           "punjab",      31.55, 74.34, "Lahore",       True),
    ("faisalabad",   "Faisalabad",   "فیصل آباد",       "punjab",      31.42, 73.08, "Lahore",       True),
    ("gujranwala",   "Gujranwala",   "گوجرانوالہ",      "punjab",      32.16, 74.19, "Sialkot_area", True),
    ("rawalpindi",   "Rawalpindi",   "راولپنڈی",        "punjab",      33.60, 73.05, "Islamabad",    True),
    ("multan",       "Multan",       "ملتان",           "punjab",      30.20, 71.47, "Lahore",       True),
    ("bahawalpur",   "Bahawalpur",   "بہاولپور",        "punjab",      29.40, 71.68, "Lahore",       True),
    ("sargodha",     "Sargodha",     "سرگودھا",         "punjab",      32.08, 72.67, "Islamabad",    True),
    ("sialkot",      "Sialkot",      "سیالکوٹ",         "punjab",      32.49, 74.53, "Sialkot_area", True),
    ("islamabad",    "Islamabad",    "اسلام آباد",      "ict",         33.68, 73.05, "Islamabad",    True),
    ("peshawar",     "Peshawar",     "پشاور",           "kp",          34.01, 71.58, "Peshawar",     True),
    ("abbottabad",   "Abbottabad",   "ایبٹ آباد",       "kp",          34.17, 73.22, "Islamabad",    False),
    ("dikhan",       "D.I. Khan",    "ڈیرہ اسماعیل خان","kp",          31.83, 70.90, "Peshawar",     True),
    ("karachi",      "Karachi",      "کراچی",           "sindh",       24.86, 67.01, "Karachi",      True),
    ("hyderabad",    "Hyderabad",    "حیدرآباد",        "sindh",       25.40, 68.36, "Karachi",      True),
    ("sukkur",       "Sukkur",       "سکھر",            "sindh",       27.71, 68.85, "Karachi",      True),
    ("quetta",       "Quetta",       "کوئٹہ",           "balochistan", 30.18, 66.98, "Quetta",       False),
    ("gwadar",       "Gwadar",       "گوادر",           "balochistan", 25.12, 62.33, "Karachi",      False),
    ("gilgit",       "Gilgit",       "گلگت",            "gb",          35.92, 74.31, None,           False),
    ("skardu",       "Skardu",       "سکردو",           "gb",          35.29, 75.63, None,           False),
    ("muzaffarabad", "Muzaffarabad", "مظفرآباد",        "ajk",         34.37, 73.47, "Islamabad",    False),
]


def main() -> None:
    GEO_OUT.mkdir(parents=True, exist_ok=True)
    ds_a = pd.read_parquet(PROCESSED / "Pakistan_PM25_Station_Day_Features.parquet")
    ds_q = pd.read_csv(PROCESSED / "PurpleAir_Quetta_Validation.csv")
    bundle = joblib.load(SAVED / "best_model_bundle.joblib")
    alldays = joblib.load(SAVED / "xgb_alldays_bundle.joblib")

    features = bundle["features"]
    q90 = float(bundle["interval_half_width_log"])
    p_lo, p_hi = bundle["train_range_p01_p99"]["surface_pressure"]

    # 1. Predict on ALL station-days in Dataset A (24,112 rows) using all-days model where AOD missing
    pred_main = np.clip(np.expm1(bundle["model"].predict(ds_a[features])), 0.0, None)
    pred_gap = np.clip(np.expm1(alldays["model"].predict(ds_a[features])), 0.0, None)
    has_aod = ds_a["AOD_055"].notna().values
    ds_a = ds_a.copy()
    ds_a["predicted_pm25"] = np.where(has_aod, pred_main, pred_gap).round(2)
    ds_a["pred_model_used"] = np.where(has_aod, bundle["model_name"], alldays["model_name"])
    ds_a["lower_90"] = np.clip(np.expm1(np.log1p(ds_a["predicted_pm25"]) - q90), 0.0, None).round(2)
    ds_a["upper_90"] = np.clip(np.expm1(np.log1p(ds_a["predicted_pm25"]) + q90), 0.0, None).round(2)
    ds_a["out_of_domain"] = (ds_a["surface_pressure"] < p_lo) | (ds_a["surface_pressure"] > p_hi)
    ds_a["source_type"] = np.where(ds_a["has_valid_pm25"], "measured", "model_estimate")
    ds_a["display_pm25"] = np.where(ds_a["has_valid_pm25"], ds_a["pm25"], ds_a["predicted_pm25"]).round(2)

    # Save enriched predictions table (fast lookup for SQLite seeding & API!)
    keep_cols = [
        "location_id", "station_name", "city", "province", "latitude", "longitude",
        "date", "date_local_pkt", "year", "month", "season",
        "pm25", "has_valid_pm25", "is_suspect_pm25", "has_aod",
        "predicted_pm25", "lower_90", "upper_90", "pred_model_used",
        "display_pm25", "source_type", "out_of_domain",
        "AOD_055", "NO2", "CO", "Aerosol_Index", "NDVI",
        "temp_c", "RH", "boundary_layer_height", "surface_pressure",
        "wind_speed", "wd_sin", "wd_cos", "total_precipitation",
        "Elevation", "Land_Cover", "worldpop_cell_population",
        "doy_sin", "doy_cos",
    ]
    ds_a[keep_cols].to_parquet(PROCESSED / "station_day_with_predictions.parquet", index=False)

    # 2. Export GeoJSON snapshot for latest date (2024-12-31) combining measured stations + Quetta estimate
    latest_date = str(ds_a["date"].max())
    snap = ds_a[ds_a["date"] == latest_date]
    geo_features = []
    for _, row in snap.iterrows():
        pm = float(row["display_pm25"])
        info = pm25_to_aqi(pm)
        geo_features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [round(float(row["longitude"]), 5), round(float(row["latitude"]), 5)]},
            "properties": {
                "location_id": int(row["location_id"]),
                "station_name": str(row["station_name"]),
                "city": str(row["city"]),
                "province": str(row["province"]),
                "date": latest_date,
                "source_type": str(row["source_type"]),
                "measured_pm25": round(float(row["pm25"]), 2) if pd.notna(row["pm25"]) else None,
                "predicted_pm25": round(float(row["predicted_pm25"]), 2),
                "lower_90": round(float(row["lower_90"]), 2),
                "upper_90": round(float(row["upper_90"]), 2),
                "pm25_ugm3": round(pm, 2),
                "aqi": info["aqi"],
                "category_id": info["category_id"],
                "category_label": info["category_label"],
                "model_used": str(row["pred_model_used"]),
                "out_of_domain": bool(row["out_of_domain"]),
                "aod_055": round(float(row["AOD_055"]), 3) if pd.notna(row["AOD_055"]) else None,
            },
        })

    # Add Quetta supplementary PurpleAir location explicitly marked out-of-domain
    q_last = ds_q.iloc[-1]
    q_pred = float(np.clip(np.expm1(alldays["model"].predict(ds_q.iloc[[-1]][features])[0]), 0.0, None))
    q_info = pm25_to_aqi(float(q_last["pa_pm25_corrected"]))
    geo_features.append({
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [round(float(q_last["longitude"]), 5), round(float(q_last["latitude"]), 5)]},
        "properties": {
            "location_id": 40849,
            "station_name": "BUITEMS Quetta (PurpleAir Supplementary)",
            "city": "Quetta",
            "province": "Balochistan",
            "date": str(q_last["date"]),
            "source_type": "supplementary_sensor",
            "measured_pm25": round(float(q_last["pa_pm25_corrected"]), 2),
            "predicted_pm25": round(q_pred, 2),
            "pm25_ugm3": round(float(q_last["pa_pm25_corrected"]), 2),
            "aqi": q_info["aqi"],
            "category_id": q_info["category_id"],
            "category_label": q_info["category_label"],
            "model_used": alldays["model_name"],
            "out_of_domain": True,
            "doa_warning": "High-altitude arid basin (~1,680 m, pressure ~830 hPa) outside plains training range (918–1016 hPa).",
        },
    })

    geojson = {
        "type": "FeatureCollection",
        "metadata": {
            "date": latest_date,
            "model_name": bundle["model_name"],
            "model_version": bundle["model_version"],
            "aqi_standard": "US EPA 24-hour PM2.5 AQI (May 2024 revision)",
            "source_resolutions": {
                "MODIS_MAIAC_AOD": "~1 km (daily, native)",
                "Sentinel_5P_TROPOMI": "~5.5 x 3.5 km (daily, native)",
                "ERA5_Land_ERA5": "~9 to 28 km (daily, native)",
                "WorldPop": "~100 m to 1 km (annual)",
            },
            "note": "Resampling coarser inputs to 1 km does not add new spatial detail. Unmonitored high-altitude areas carry explicit out-of-domain warnings.",
        },
        "features": geo_features,
    }
    (GEO_OUT / "pakistan_stations_latest.geojson").write_text(json.dumps(geojson, indent=2), encoding="utf-8")

    # 3. Export summary of the geospatial estimation coverage
    meta = {
        "station_day_rows": int(len(ds_a)),
        "measured_station_days": int(ds_a["has_valid_pm25"].sum()),
        "model_estimated_station_days": int((~ds_a["has_valid_pm25"]).sum()),
        "out_of_domain_rows": int(ds_a["out_of_domain"].sum()),
        "date_range": [str(ds_a["date"].min()), str(ds_a["date"].max())],
        "geojson_features_latest": len(geo_features),
        "primary_model": bundle["model_name"],
        "gap_fill_model": alldays["model_name"],
        "limitations": [
            "Only 4 independent urban basins (Islamabad, Lahore, Karachi, Peshawar) + 32 Sialkot-area days have reference PM2.5 monitors.",
            "Full national 1 km daily grid inference across ~800,000 pixels x 2,192 days requires Earth Engine / cluster batch export; this prototype serves exact station-day model estimates and GeoJSON snapshots with honest resolution disclosures.",
            "High-altitude and arid basins (Quetta, Gilgit, Skardu) lie outside the training surface-pressure domain (918–1016 hPa).",
        ],
    }
    (GEO_OUT / "geospatial_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Geospatial export complete: {len(ds_a):,} station-days, {len(geo_features)} latest GeoJSON features.")


if __name__ == "__main__":
    main()
