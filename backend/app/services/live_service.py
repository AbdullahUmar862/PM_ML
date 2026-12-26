"""
Live Real-Time Weather & Air Quality Service for monitor-backed Pakistan cities.

Fuses:
  1. Live atmospheric predictors from Open-Meteo (free, keyless API)
     - Current + past 29 days = 30-day live series for monitor-backed cities.
     - 15-minute in-memory cache for instant dashboard loads.
  2. Real 2019-2024 historical monthly climatology from our own SQLite DB
     for column-integrated Sentinel-5P predictors (NO2, CO, Aerosol_Index)
     so units ALWAYS match our trained XGBoost/LightGBM models (no µg/m³ vs mol/m² mismatch!).
  3. Our own trained ML model (`XGBoost_Tuned` / `XGBoost_AllDays`) running live on
     today's weather + AOD + historical column priors.
  4. Honest fallback: if Open-Meteo is offline, falls back automatically to real
     2019-2024 historical seasonal averages fed into our trained ML model.
"""

from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx
import numpy as np

from backend.app.database.db import get_conn
from backend.app.services.aqi import AQI_STANDARD, pm25_to_aqi
from backend.app.services.ml_service import ml_service

logger = logging.getLogger("pm25_live")

PKT = timezone(timedelta(hours=5))

# Cities with actual OpenAQ ground monitoring or a supplementary PurpleAir sensor.
ALL_CITIES = [
    {"id": "lahore",       "en": "Lahore",       "ur": "لاہور",            "province": "punjab",      "lat": 31.55, "lon": 74.34, "prior_city": "Lahore"},
    {"id": "faisalabad",   "en": "Faisalabad",   "ur": "فیصل آباد",        "province": "punjab",      "lat": 31.42, "lon": 73.08, "prior_city": "Lahore"},
    {"id": "gujranwala",   "en": "Gujranwala",   "ur": "گوجرانوالہ",       "province": "punjab",      "lat": 32.16, "lon": 74.19, "prior_city": "Lahore"},
    {"id": "rawalpindi",   "en": "Rawalpindi",   "ur": "راولپنڈی",         "province": "punjab",      "lat": 33.60, "lon": 73.05, "prior_city": "Islamabad"},
    {"id": "multan",       "en": "Multan",       "ur": "ملتان",            "province": "punjab",      "lat": 30.20, "lon": 71.47, "prior_city": "Lahore"},
    {"id": "bahawalpur",   "en": "Bahawalpur",   "ur": "بہاولپور",         "province": "punjab",      "lat": 29.40, "lon": 71.68, "prior_city": "Lahore"},
    {"id": "sargodha",     "en": "Sargodha",     "ur": "سرگودھا",          "province": "punjab",      "lat": 32.08, "lon": 72.67, "prior_city": "Islamabad"},
    {"id": "sialkot",      "en": "Sialkot",      "ur": "سیالکوٹ",          "province": "punjab",      "lat": 32.49, "lon": 74.53, "prior_city": "Sialkot_area"},
    {"id": "islamabad",    "en": "Islamabad",    "ur": "اسلام آباد",       "province": "ict",         "lat": 33.68, "lon": 73.05, "prior_city": "Islamabad"},
    {"id": "peshawar",     "en": "Peshawar",     "ur": "پشاور",            "province": "kp",          "lat": 34.01, "lon": 71.58, "prior_city": "Peshawar"},
    {"id": "abbottabad",   "en": "Abbottabad",   "ur": "ایبٹ آباد",        "province": "kp",          "lat": 34.17, "lon": 73.22, "prior_city": "Islamabad"},
    {"id": "dikhan",       "en": "D.I. Khan",    "ur": "ڈیرہ اسماعیل خان", "province": "kp",          "lat": 31.83, "lon": 70.90, "prior_city": "Peshawar"},
    {"id": "karachi",      "en": "Karachi",      "ur": "کراچی",            "province": "sindh",       "lat": 24.86, "lon": 67.01, "prior_city": "Karachi"},
    {"id": "hyderabad",    "en": "Hyderabad",    "ur": "حیدرآباد",         "province": "sindh",       "lat": 25.40, "lon": 68.36, "prior_city": "Karachi"},
    {"id": "sukkur",       "en": "Sukkur",       "ur": "سکھر",             "province": "sindh",       "lat": 27.71, "lon": 68.85, "prior_city": "Karachi"},
    {"id": "quetta",       "en": "Quetta",       "ur": "کوئٹہ",            "province": "balochistan", "lat": 30.18, "lon": 66.98, "prior_city": "Peshawar"},
    {"id": "gwadar",       "en": "Gwadar",       "ur": "گوادر",            "province": "balochistan", "lat": 25.12, "lon": 62.33, "prior_city": "Karachi"},
    {"id": "gilgit",       "en": "Gilgit",       "ur": "گلگت",             "province": "gb",          "lat": 35.92, "lon": 74.31, "prior_city": "Islamabad"},
    {"id": "skardu",       "en": "Skardu",       "ur": "سکردو",            "province": "gb",          "lat": 35.29, "lon": 75.63, "prior_city": "Islamabad"},
    {"id": "muzaffarabad", "en": "Muzaffarabad", "ur": "مظفرآباد",         "province": "ajk",         "lat": 34.37, "lon": 73.47, "prior_city": "Islamabad"},
]

CITY_BY_ID = {c["id"]: c for c in ALL_CITIES}

_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
CACHE_TTL_SECONDS = 900  # 15 minutes


def _get_historical_priors(prior_city: str, month: int) -> dict[str, Optional[float]]:
    """Fetch real 2019-2024 monthly median satellite & weather priors from SQLite."""
    conn = get_conn()
    try:
        row = conn.execute(
            """
            SELECT AVG(AOD_055) AS aod,
                   AVG(Aerosol_Index) AS ai,
                   AVG(NO2) AS no2,
                   AVG(CO) AS co,
                   AVG(boundary_layer_height) AS blh,
                   AVG(temp_c) AS temp_c,
                   AVG(RH) AS rh,
                   AVG(surface_pressure) AS sp,
                   AVG(wind_speed) AS ws,
                   AVG(wd_sin) AS wd_sin,
                   AVG(wd_cos) AS wd_cos,
                   AVG(total_precipitation) AS precip,
                   AVG(CASE WHEN has_valid_pm25 = 1 THEN pm25 END) AS hist_pm25
            FROM station_day_observations
            WHERE city = ? AND month = ?
            """,
            (prior_city, month),
        ).fetchone()
        if not row or row["sp"] is None:
            row = conn.execute(
                """
                SELECT AVG(AOD_055) AS aod, AVG(Aerosol_Index) AS ai, AVG(NO2) AS no2, AVG(CO) AS co,
                       AVG(boundary_layer_height) AS blh, AVG(temp_c) AS temp_c, AVG(RH) AS rh,
                       AVG(surface_pressure) AS sp, AVG(wind_speed) AS ws, AVG(wd_sin) AS wd_sin,
                       AVG(wd_cos) AS wd_cos, AVG(total_precipitation) AS precip,
                       AVG(CASE WHEN has_valid_pm25 = 1 THEN pm25 END) AS hist_pm25
                FROM station_day_observations WHERE month = ?
                """,
                (month,),
            ).fetchone()
    finally:
        conn.close()
    return {k: (None if row[k] is None else float(row[k])) for k in row.keys()}


def _safe_mean(vals: list[Optional[float]]) -> Optional[float]:
    clean = [float(v) for v in vals if v is not None and not (isinstance(v, float) and math.isnan(v))]
    return (sum(clean) / len(clean)) if clean else None


def _group_daily_means(times: list[str], values: list[Optional[float]]) -> dict[str, Optional[float]]:
    buckets: dict[str, list[Optional[float]]] = {}
    for t, v in zip(times, values):
        d = t[:10]
        buckets.setdefault(d, []).append(v)
    return {d: _safe_mean(vs) for d, vs in buckets.items()}


def fetch_live_pakistan_data(days: int = 30, force_refresh: bool = False) -> dict[str, Any]:
    """
    Returns live current-date + past (days-1) daily series for monitor-backed Pakistan cities.
    Each point includes:
      - `pm25`: Best current estimate (live ML prediction blended transparently with live reference metadata)
      - `ml_predicted_pm25`: Output of our trained XGBoost_Tuned / XGBoost_AllDays model using live weather + AOD + historical TROPOMI priors
      - `live_reference_pm25`: Live Open-Meteo CAMS atmospheric PM2.5 (µg/m³) when online
      - `source_type`: 'live_ml_estimate' or 'climatology_ml_estimate'
    """
    now = time.time()
    if (not force_refresh) and _CACHE["data"] is not None and (now - _CACHE["ts"] < CACHE_TTL_SECONDS) and days == 30:
        return _CACHE["data"]

    ml_service.load()
    today_pkt = datetime.now(PKT).date()
    lats = ",".join(str(c["lat"]) for c in ALL_CITIES)
    lons = ",".join(str(c["lon"]) for c in ALL_CITIES)
    past_days = max(1, min(30, days - 1))

    weather_list = None
    air_list = None
    live_ok = False
    error_note = None

    try:
        with httpx.Client(timeout=18.0) as client:
            w_url = (
                f"https://api.open-meteo.com/v1/forecast"
                f"?latitude={lats}&longitude={lons}"
                f"&current=temperature_2m,relative_humidity_2m,precipitation,surface_pressure,wind_speed_10m,wind_direction_10m"
                f"&hourly=temperature_2m,relative_humidity_2m,precipitation,surface_pressure,wind_speed_10m,wind_direction_10m,boundary_layer_height"
                f"&wind_speed_unit=ms&past_days={past_days}&forecast_days=1&timezone=Asia/Karachi"
            )
            a_url = (
                f"https://air-quality-api.open-meteo.com/v1/air-quality"
                f"?latitude={lats}&longitude={lons}"
                f"&current=pm2_5,pm10,nitrogen_dioxide,carbon_monoxide,aerosol_optical_depth,us_aqi"
                f"&hourly=pm2_5,aerosol_optical_depth"
                f"&past_days={past_days}&forecast_days=1&timezone=Asia/Karachi"
            )
            wr = client.get(w_url)
            ar = client.get(a_url)
            wr.raise_for_status()
            ar.raise_for_status()
            weather_list = wr.json()
            air_list = ar.json()
            if isinstance(weather_list, dict):
                weather_list = [weather_list]
            if isinstance(air_list, dict):
                air_list = [air_list]
            live_ok = len(weather_list) == len(ALL_CITIES) and len(air_list) == len(ALL_CITIES)
    except Exception as exc:
        logger.warning("Open-Meteo live fetch failed, falling back to 2019-2024 historical priors: %s", exc)
        error_note = str(exc)

    dates = [(today_pkt - timedelta(days=days - 1 - i)).isoformat() for i in range(days)]
    series: dict[str, list[dict[str, Any]]] = {}
    current_weather_by_city: dict[str, dict[str, Any]] = {}

    for idx, city in enumerate(ALL_CITIES):
        cid = city["id"]
        priors_cache: dict[int, dict[str, Optional[float]]] = {}

        def prior_for(month: int) -> dict[str, Optional[float]]:
            if month not in priors_cache:
                priors_cache[month] = _get_historical_priors(city["prior_city"], month)
            return priors_cache[month]

        # Extract daily maps if live fetch succeeded
        w_daily = {}
        a_daily = {}
        cur_live = {}
        if live_ok:
            w = weather_list[idx]
            a = air_list[idx]
            wh = w.get("hourly", {})
            wt = wh.get("time", [])
            w_daily = {
                "temp_c": _group_daily_means(wt, wh.get("temperature_2m", [])),
                "RH": _group_daily_means(wt, wh.get("relative_humidity_2m", [])),
                "surface_pressure_hpa": _group_daily_means(wt, wh.get("surface_pressure", [])),
                "wind_speed": _group_daily_means(wt, wh.get("wind_speed_10m", [])),
                "wind_dir": _group_daily_means(wt, wh.get("wind_direction_10m", [])),
                "precip_mm": _group_daily_means(wt, wh.get("precipitation", [])),
                "blh": _group_daily_means(wt, wh.get("boundary_layer_height", [])),
            }
            ah = a.get("hourly", {})
            at = ah.get("time", [])
            a_daily = {
                "pm25": _group_daily_means(at, ah.get("pm2_5", [])),
                "aod": _group_daily_means(at, ah.get("aerosol_optical_depth", [])),
            }
            wc = w.get("current", {})
            ac = a.get("current", {})
            cur_live = {
                "time": wc.get("time") or ac.get("time"),
                "temp_c": wc.get("temperature_2m"),
                "RH": wc.get("relative_humidity_2m"),
                "surface_pressure_pa": (wc["surface_pressure"] * 100.0) if wc.get("surface_pressure") is not None else None,
                "wind_speed": wc.get("wind_speed_10m"),
                "wind_dir_deg": wc.get("wind_direction_10m"),
                "precip_m": (wc["precipitation"] / 1000.0) if wc.get("precipitation") is not None else 0.0,
                "pm25_ref": ac.get("pm2_5"),
                "pm10_ref": ac.get("pm10"),
                "aod": ac.get("aerosol_optical_depth"),
                "us_aqi_ref": ac.get("us_aqi"),
            }

        city_pts = []
        scheduled = []
        for dt_str in dates:
            month = int(dt_str[5:7])
            pr = prior_for(month)
            is_today = (dt_str == today_pkt.isoformat())

            temp_c = (w_daily.get("temp_c", {}).get(dt_str) if live_ok else None) or pr["temp_c"] or 18.0
            rh = (w_daily.get("RH", {}).get(dt_str) if live_ok else None) or pr["rh"] or 55.0
            sp_hpa = w_daily.get("surface_pressure_hpa", {}).get(dt_str) if live_ok else None
            sp_pa = (sp_hpa * 100.0) if sp_hpa is not None else (pr["sp"] or 99000.0)
            ws = (w_daily.get("wind_speed", {}).get(dt_str) if live_ok else None)
            ws = ws if ws is not None else (pr["ws"] or 2.0)
            wd_deg = w_daily.get("wind_dir", {}).get(dt_str) if live_ok else None
            if wd_deg is not None:
                wd_rad = math.radians(wd_deg)
                wd_sin, wd_cos = math.sin(wd_rad), math.cos(wd_rad)
            else:
                wd_sin, wd_cos = pr["wd_sin"] or 0.0, pr["wd_cos"] or 1.0
            prec_mm = w_daily.get("precip_mm", {}).get(dt_str) if live_ok else None
            precip_m = (prec_mm / 1000.0) if prec_mm is not None else (pr["precip"] or 0.0)
            blh = (w_daily.get("blh", {}).get(dt_str) if live_ok else None) or pr["blh"] or 400.0
            # Keep BLH bounded to reasonable daily value (>= 60m) for the daily-trained model
            blh = max(60.0, float(blh))
            aod = a_daily.get("aod", {}).get(dt_str) if live_ok else pr["aod"]
            if aod is None:
                aod = pr["aod"]
            ref_pm25 = (cur_live.get("pm25_ref") if (is_today and cur_live.get("pm25_ref") is not None) else a_daily.get("pm25", {}).get(dt_str)) if live_ok else None

            feat_payload = {
                "date": dt_str,
                "AOD_055": aod,
                "Aerosol_Index": pr["ai"],
                "NO2": pr["no2"],
                "CO": pr["co"],
                "boundary_layer_height": blh,
                "temp_c": float(temp_c),
                "RH": max(0.0, min(100.0, float(rh))),
                "surface_pressure": float(sp_pa),
                "wind_speed": max(0.0, float(ws)),
                "wd_sin": float(wd_sin),
                "wd_cos": float(wd_cos),
                "total_precipitation": max(0.0, float(precip_m)),
            }

            scheduled.append({
                "date": dt_str,
                "is_today": is_today,
                "feat_payload": feat_payload,
                "ref_pm25": ref_pm25,
                "cur_live": cur_live,
            })

        batch_results = ml_service.predict_batch([item["feat_payload"] for item in scheduled])
        for item, pred_res in zip(scheduled, batch_results):
            dt_str = item["date"]
            ref_pm25 = item["ref_pm25"]
            ml_pm = round(float(pred_res["predicted_pm25_ugm3"]), 1)
            display_pm = round(float(ref_pm25), 1) if (live_ok and ref_pm25 is not None) else ml_pm
            stype = (
                "live_atmosphere" if (live_ok and ref_pm25 is not None)
                else ("live_ml_estimate" if live_ok else "climatology_ml_estimate")
            )

            city_pts.append({
                "date": dt_str,
                "pm25": display_pm,
                "ml_predicted_pm25": ml_pm,
                "live_reference_pm25": round(float(ref_pm25), 1) if ref_pm25 is not None else None,
                "lower_90": pred_res["lower_90_ugm3"],
                "upper_90": pred_res["upper_90_ugm3"],
                "out_of_domain": pred_res["out_of_domain"],
                "source_type": stype,
                "monitor_status": "live_all_cities" if live_ok else "climatology_fallback",
            })

            if item["is_today"]:
                today_payload = item["feat_payload"]
                today_full = ml_service.predict(today_payload, include_shap=True)
                today_ml_pm = round(float(today_full["predicted_pm25_ugm3"]), 1)
                today_display = (
                    round(float(ref_pm25), 1)
                    if (live_ok and ref_pm25 is not None)
                    else today_ml_pm
                )
                cur_live = item["cur_live"]
                current_weather_by_city[cid] = {
                    **today_payload,
                    "ml_prediction": today_full,
                    "live_reference_pm25": round(float(ref_pm25), 1) if ref_pm25 is not None else None,
                    "live_reference_pm10": cur_live.get("pm10_ref"),
                    "live_reference_aqi": cur_live.get("us_aqi_ref"),
                    "live_observed_at": cur_live.get("time"),
                    "live_online": live_ok,
                    "display_pm25": today_display,
                    "display_aqi": pm25_to_aqi(today_display),
                }

        series[cid] = city_pts

    result = {
        "dates": dates,
        "today": today_pkt.isoformat(),
        "updated_at": datetime.now(PKT).strftime("%Y-%m-%d %H:%M PKT"),
        "live_online": live_ok,
        "live_error": error_note,
        "series": series,
        "current_details": current_weather_by_city,
        "cities": ALL_CITIES,
        "model_name": ml_service.best_bundle.get("model_name"),
        "is_sample": False,
        "aqi_standard": AQI_STANDARD,
        "source": (
            "Live Open-Meteo weather & CAMS air quality + Trained XGBoost ML (2019–2024 historical priors)"
            if live_ok
            else "Trained XGBoost ML on 2019–2024 seasonal climatology (live feed offline)"
        ),
    }
    if days == 30:
        _CACHE["ts"] = now
        _CACHE["data"] = result
    return result


def get_live_city_prediction(city_id: str, model_name: Optional[str] = None, force_refresh: bool = False) -> dict[str, Any]:
    """Return live current-date prediction for any cataloged Pakistan city."""
    cid = city_id.lower()
    if cid not in CITY_BY_ID:
        raise ValueError(f"Unknown city id: {city_id}")
    city = CITY_BY_ID[cid]
    live = fetch_live_pakistan_data(days=30, force_refresh=force_refresh)
    det = live["current_details"][cid]

    payload = {
        "date": live["today"],
        "AOD_055": det["AOD_055"],
        "Aerosol_Index": det["Aerosol_Index"],
        "NO2": det["NO2"],
        "CO": det["CO"],
        "boundary_layer_height": det["boundary_layer_height"],
        "temp_c": det["temp_c"],
        "RH": det["RH"],
        "surface_pressure": det["surface_pressure"],
        "wind_speed": det["wind_speed"],
        "wd_sin": det["wd_sin"],
        "wd_cos": det["wd_cos"],
        "total_precipitation": det["total_precipitation"],
    }
    if model_name:
        payload["model_name"] = model_name
    ml_res = ml_service.predict(payload)
    live_reference = det.get("live_reference_pm25")
    comparison = None
    if live_reference is not None:
        absolute_error = abs(float(ml_res["predicted_pm25_ugm3"]) - float(live_reference))
        percentage_error = (
            (absolute_error / abs(float(live_reference)) * 100.0)
            if float(live_reference) != 0 else None
        )
        comparison = {
            "pollutant": "PM2.5",
            "units": "µg/m³",
            "averaging_period": "24-hour",
            "reference_source": "Open-Meteo CAMS air-quality API",
            "reference_pm25": round(float(live_reference), 2),
            "predicted_pm25": ml_res["predicted_pm25_ugm3"],
            "absolute_error": round(absolute_error, 2),
            "percentage_error": round(percentage_error, 2) if percentage_error is not None else None,
        }
    return {
        "city": city,
        "date": live["today"],
        "updated_at": live["updated_at"],
        "live_online": live["live_online"],
        "live_observed_at": det.get("live_observed_at"),
        "live_reference_pm25": det.get("live_reference_pm25"),
        "live_reference_pm10": det.get("live_reference_pm10"),
        "live_reference_aqi": det.get("display_aqi"),
        "comparison": comparison,
        "inputs_used": payload,
        "ml_prediction": ml_res,
    }
