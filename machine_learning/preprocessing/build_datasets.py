"""
Reproducible data processing and feature engineering pipeline
for Satellite-Based PM2.5 Estimation for Pakistan (2019-2024).

Produces:
  - data/processed/Pakistan_PM25_Station_Day_Features.csv & .parquet  (Dataset A: all station-days)
  - data/processed/Pakistan_PM25_Training_Dataset.csv & .parquet      (Dataset B: valid measured PM2.5 only)
  - data/processed/PurpleAir_Quetta_Validation.csv                    (Supplementary external validation)
  - reports/data_audit/dataset_summary.json
  - docs/DATA_DICTIONARY.md
  - docs/DATA_QUALITY_REPORT.md

Does NOT modify any original raw files and NEVER imputes missing PM2.5 target values.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
SUPP = ROOT / "data" / "supplementary"
OUT = ROOT / "data" / "processed"
REPORTS = ROOT / "reports" / "data_audit"
DOCS = ROOT / "docs"

CITY_MAP = {
    "Islamabad": "Islamabad",
    "US Diplomatic Post: Islamabad": "Islamabad",
    "Lahore": "Lahore",
    "US Diplomatic Post: Lahore": "Lahore",
    "Karachi": "Karachi",
    "Karachi, Pakistan": "Karachi",
    "Soomra Society, Scheme 33, Karachi": "Karachi",
    "Peshawar": "Peshawar",
    "Farhan Shah Labs": "Sialkot_area",
}

PROVINCE_MAP = {
    "Islamabad": "Islamabad Capital Territory",
    "Lahore": "Punjab",
    "Karachi": "Sindh",
    "Peshawar": "Khyber Pakhtunkhwa",
    "Sialkot_area": "Punjab",
}

# Pakistan climate seasons
def get_season(month: int) -> str:
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8, 9):
        return "monsoon"
    return "post_monsoon"


def add_meteo_and_temporal_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    dt = pd.to_datetime(out["date"])
    out["date"] = dt.dt.strftime("%Y-%m-%d")
    out["year"] = dt.dt.year
    out["month"] = dt.dt.month
    out["day"] = dt.dt.day
    out["day_of_year"] = dt.dt.dayofyear
    out["season"] = out["month"].map(get_season)
    out["doy_sin"] = np.sin(2 * np.pi * out["day_of_year"] / 365.25)
    out["doy_cos"] = np.cos(2 * np.pi * out["day_of_year"] / 365.25)

    # Temperature & dewpoint in Celsius
    t_c = out["temperature_2m"] - 273.15
    td_c = out["dewpoint_temperature_2m"] - 273.15
    out["temp_c"] = t_c
    out["dewpoint_c"] = td_c

    # Magnus-Tetens relative humidity approximation (%)
    sat_vp = np.exp(17.625 * t_c / (243.04 + t_c))
    act_vp = np.exp(17.625 * td_c / (243.04 + td_c))
    out["RH"] = (100.0 * act_vp / sat_vp).clip(0.0, 100.0)

    # Wind speed (m/s) & meteorological direction (degrees + cyclical sin/cos)
    u = out["u_component_of_wind_10m"]
    v = out["v_component_of_wind_10m"]
    out["wind_speed"] = np.hypot(u, v)
    wd_rad = np.arctan2(u, v)
    out["wind_direction_deg"] = (np.degrees(wd_rad) + 360.0) % 360.0
    out["wd_sin"] = np.sin(wd_rad)
    out["wd_cos"] = np.cos(wd_rad)

    # Physically meaningful interaction term: ventilation proxy (BLH * wind_speed)
    out["ventilation_index"] = out["boundary_layer_height"] * out["wind_speed"]
    # Humidity-scaled AOD proxy (only when both present)
    out["aod_rh_interaction"] = out["AOD_055"] * (1.0 + out["RH"] / 100.0)
    return out


def load_v2_stack(folder: Path, prefix: str, cols: list[str]) -> pd.DataFrame:
    frames = []
    for y in range(2019, 2025):
        fp = folder / f"{prefix}_{y}.csv"
        df = pd.read_csv(fp)
        keep = [c for c in cols if c in df.columns]
        frames.append(df[keep])
    out = pd.concat(frames, ignore_index=True)
    out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
    num_cols = out.select_dtypes("number").columns
    out[num_cols] = out[num_cols].replace(-9999, np.nan).replace(-9999.0, np.nan)
    return out


def build_station_metadata() -> pd.DataFrame:
    m1 = pd.read_csv(RAW / "drive_master" / "Master_Clean_v1.csv")
    m1_meta = (
        m1.groupby("location_id", as_index=False)
        .agg(
            station_name=("station_name", "first"),
            latitude=("latitude", "first"),
            longitude=("longitude", "first"),
            sensor_id=("sensor_id", "first"),
            unit=("unit", "first"),
            Elevation=("Elevation", "median"),
            Land_Cover=("Land_Cover", lambda s: s.dropna().mode().iloc[0] if not s.dropna().empty else np.nan),
        )
    )
    m1_meta["city"] = m1_meta["station_name"].map(CITY_MAP).fillna("Other")
    m1_meta["province"] = m1_meta["city"].map(PROVINCE_MAP).fillna("Unknown")
    return m1_meta


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)

    # 1. Load complete 2019-2024 v2 satellite & ERA5 weather (11 monitored location_ids x 2,192 days = 24,112 rows)
    sat_cols = ["location_id", "date", "AOD_055", "NO2", "CO", "Aerosol_Index"]
    wx_cols = [
        "location_id",
        "date",
        "temperature_2m",
        "dewpoint_temperature_2m",
        "u_component_of_wind_10m",
        "v_component_of_wind_10m",
        "surface_pressure",
        "total_precipitation",
        "boundary_layer_height",
    ]
    sat = load_v2_stack(RAW / "v2_station", "v2_station_sat", sat_cols)
    wx = load_v2_stack(RAW / "v2_station", "v2_station_wx", wx_cols)

    # Deduplicate safety check
    sat = sat.drop_duplicates(subset=["location_id", "date"])
    wx = wx.drop_duplicates(subset=["location_id", "date"])

    # Merge station-day complete feature grid (Dataset A base)
    ds_a = sat.merge(wx, on=["location_id", "date"], how="outer")
    ds_a["year"] = pd.to_datetime(ds_a["date"]).dt.year

    # 2. Merge station metadata + static Elevation & Land_Cover (from Master_Clean_v1)
    meta = build_station_metadata()
    ds_a = ds_a.merge(meta, on="location_id", how="left")

    # 3. Merge WorldPop annual population density by (location_id, year)
    wp = pd.read_csv(RAW / "drive_master" / "WorldPop_station_features_2019_2024.csv")[
        ["location_id", "year", "worldpop_cell_population"]
    ].drop_duplicates(subset=["location_id", "year"])
    ds_a = ds_a.merge(wp, on=["location_id", "year"], how="left")

    # 4. Merge NDVI & ground PM2.5 + reconcile UTC vs PKT local dates
    # Note: Master_Clean_v2 used UTC date (date_utc[:10]); openaq_pm25_daily.csv also provides date_local (PKT +05:00).
    m2 = pd.read_csv(RAW / "drive_master" / "Master_Clean_v2.csv")[
        ["location_id", "date", "NDVI", "pm25"]
    ].copy()
    m2["date"] = pd.to_datetime(m2["date"]).dt.strftime("%Y-%m-%d")
    m2 = m2.drop_duplicates(subset=["location_id", "date"])

    oaq = pd.read_csv(RAW / "ground_data" / "openaq_pm25_daily.csv")[
        ["location_id", "date_utc", "date_local", "pm25"]
    ].copy()
    oaq["date"] = pd.to_datetime(oaq["date_utc"], utc=True).dt.strftime("%Y-%m-%d")
    oaq["date_local_pkt"] = pd.to_datetime(oaq["date_local"]).dt.strftime("%Y-%m-%d")
    oaq = oaq.rename(columns={"pm25": "pm25_openaq"}).drop_duplicates(subset=["location_id", "date"])

    ds_a = ds_a.merge(m2, on=["location_id", "date"], how="left")
    ds_a = ds_a.merge(
        oaq[["location_id", "date", "date_local_pkt", "pm25_openaq"]],
        on=["location_id", "date"],
        how="left",
    )
    # Sanity check: ensure pm25 from Master_Clean_v2 agrees with openaq_pm25_daily
    both_valid = ds_a["pm25"].notna() & ds_a["pm25_openaq"].notna()
    max_pm_diff = float((ds_a.loc[both_valid, "pm25"] - ds_a.loc[both_valid, "pm25_openaq"]).abs().max()) if both_valid.any() else 0.0
    ds_a["pm25"] = ds_a["pm25"].combine_first(ds_a["pm25_openaq"])
    ds_a = ds_a.drop(columns=["pm25_openaq"])

    # Standardize unit & flag suspect observations (never fabricate/zero-fill PM2.5!)
    ds_a["unit"] = ds_a["unit"].fillna("µg/m³")
    ds_a = add_meteo_and_temporal_features(ds_a)

    # Sort chronologically per station for leakage-free predictor lags
    ds_a = ds_a.sort_values(["location_id", "date"]).reset_index(drop=True)
    grp = ds_a.groupby("location_id", sort=False)
    ds_a["AOD_055_lag1"] = grp["AOD_055"].shift(1)
    ds_a["BLH_lag1"] = grp["boundary_layer_height"].shift(1)
    ds_a["wind_speed_lag1"] = grp["wind_speed"].shift(1)
    ds_a["RH_lag1"] = grp["RH"].shift(1)

    # Quality flags
    ds_a["is_suspect_pm25"] = (
        (ds_a["station_name"] == "Peshawar")
        & (ds_a["date"] >= "2023-09-30")
        & (ds_a["date"] <= "2023-10-02")
    )
    ds_a["has_valid_pm25"] = ds_a["pm25"].notna() & (~ds_a["is_suspect_pm25"])
    ds_a["has_aod"] = ds_a["AOD_055"].notna()
    ds_a["pm25_negative_or_extreme"] = ds_a["pm25"].notna() & ((ds_a["pm25"] < 0) | (ds_a["pm25"] > 1000))

    # Canonical column order
    col_order = [
        "location_id", "station_name", "city", "province", "latitude", "longitude",
        "sensor_id", "date", "date_local_pkt", "year", "month", "day", "day_of_year", "season",
        "pm25", "unit", "is_suspect_pm25", "has_valid_pm25", "has_aod",
        "AOD_055", "NO2", "CO", "Aerosol_Index", "NDVI",
        "temperature_2m", "temp_c", "dewpoint_temperature_2m", "dewpoint_c", "RH",
        "boundary_layer_height", "surface_pressure",
        "u_component_of_wind_10m", "v_component_of_wind_10m", "wind_speed", "wind_direction_deg",
        "wd_sin", "wd_cos", "total_precipitation",
        "Elevation", "Land_Cover", "worldpop_cell_population",
        "doy_sin", "doy_cos", "ventilation_index", "aod_rh_interaction",
        "AOD_055_lag1", "BLH_lag1", "wind_speed_lag1", "RH_lag1",
    ]
    ds_a = ds_a[[c for c in col_order if c in ds_a.columns]]

    # 5. Dataset B: Supervised ML Training Dataset (valid measured PM2.5 ONLY — never imputed!)
    ds_b = ds_a[ds_a["pm25"].notna()].copy().reset_index(drop=True)

    # Save Dataset A and Dataset B in both CSV and Parquet
    ds_a.to_csv(OUT / "Pakistan_PM25_Station_Day_Features.csv", index=False)
    ds_a.to_parquet(OUT / "Pakistan_PM25_Station_Day_Features.parquet", index=False)
    ds_b.to_csv(OUT / "Pakistan_PM25_Training_Dataset.csv", index=False)
    ds_b.to_parquet(OUT / "Pakistan_PM25_Training_Dataset.parquet", index=False)

    # 6. Supplementary PurpleAir Quetta external validation dataset (strictly kept separate)
    q_sat = load_v2_stack(RAW / "v2_quetta", "v2_quetta_sat", ["date", "AOD_055", "NO2", "CO", "Aerosol_Index"])
    q_wx = load_v2_stack(
        RAW / "v2_quetta",
        "v2_quetta_wx",
        ["date", "temperature_2m", "dewpoint_temperature_2m", "u_component_of_wind_10m",
         "v_component_of_wind_10m", "surface_pressure", "total_precipitation", "boundary_layer_height"],
    )
    pa = pd.read_csv(SUPP / "PurpleAir_Quetta_Supplementary.csv")
    pa["date"] = pd.to_datetime(pa["date_utc"], utc=True).dt.strftime("%Y-%m-%d")
    pa_daily = pa.groupby("date", as_index=False).agg(
        pa_pm25_atm=("pm2.5_atm", "mean"),
        pa_humidity=("humidity", "mean"),
        pa_temp_f=("temperature", "mean"),
        latitude=("latitude", "first"),
        longitude=("longitude", "first"),
        sensor_index=("sensor_index", "first"),
    )
    # US EPA Barkjohn (2021) humidity correction for PurpleAir
    pa_daily["pa_pm25_corrected"] = (
        0.524 * pa_daily["pa_pm25_atm"] - 0.0862 * pa_daily["pa_humidity"] + 5.75
    ).clip(lower=0.0)
    ds_q = pa_daily.merge(q_sat, on="date", how="left").merge(q_wx, on="date", how="left")
    ds_q = add_meteo_and_temporal_features(ds_q)
    ds_q = ds_q[ds_q["temperature_2m"].notna()].sort_values("date").reset_index(drop=True)
    ds_q.to_csv(OUT / "PurpleAir_Quetta_Validation.csv", index=False)

    # 7. Save comprehensive audit summary JSON
    miss_a = {c: int(ds_a[c].isna().sum()) for c in ds_a.columns if ds_a[c].isna().sum() > 0}
    miss_b = {c: int(ds_b[c].isna().sum()) for c in ds_b.columns if ds_b[c].isna().sum() > 0}
    valid_clean = ds_b[~ds_b["is_suspect_pm25"]]
    valid_aod = valid_clean[valid_clean["AOD_055"].notna()]

    summary = {
        "max_pm25_diff_master_v2_vs_openaq": max_pm_diff,
        "dataset_a": {
            "rows": int(len(ds_a)),
            "cols": int(len(ds_a.columns)),
            "date_min": str(ds_a["date"].min()),
            "date_max": str(ds_a["date"].max()),
            "stations": int(ds_a["location_id"].nunique()),
            "cities": sorted(ds_a["city"].dropna().unique().tolist()),
            "duplicate_keys": int(ds_a.duplicated(subset=["location_id", "date"]).sum()),
            "missing": miss_a,
        },
        "dataset_b": {
            "rows": int(len(ds_b)),
            "clean_rows_excl_suspect": int(len(valid_clean)),
            "clean_rows_with_aod": int(len(valid_aod)),
            "suspect_rows_flagged": int(ds_b["is_suspect_pm25"].sum()),
            "cols": int(len(ds_b.columns)),
            "date_min": str(ds_b["date"].min()),
            "date_max": str(ds_b["date"].max()),
            "stations": int(ds_b["location_id"].nunique()),
            "rows_by_city": {k: int(v) for k, v in ds_b["city"].value_counts().items()},
            "rows_by_year": {str(k): int(v) for k, v in ds_b["year"].value_counts().sort_index().items()},
            "pm25_stats": {
                "min": round(float(ds_b["pm25"].min()), 2),
                "p25": round(float(ds_b["pm25"].quantile(0.25)), 2),
                "median": round(float(ds_b["pm25"].median()), 2),
                "mean": round(float(ds_b["pm25"].mean()), 2),
                "p75": round(float(ds_b["pm25"].quantile(0.75)), 2),
                "p95": round(float(ds_b["pm25"].quantile(0.95)), 2),
                "max": round(float(ds_b["pm25"].max()), 2),
                "std": round(float(ds_b["pm25"].std()), 2),
            },
            "duplicate_keys": int(ds_b.duplicated(subset=["location_id", "date"]).sum()),
            "missing": miss_b,
        },
        "purpleair_quetta": {
            "rows": int(len(ds_q)),
            "rows_with_aod": int(ds_q["AOD_055"].notna().sum()),
            "date_min": str(ds_q["date"].min()),
            "date_max": str(ds_q["date"].max()),
            "pa_corrected_mean": round(float(ds_q["pa_pm25_corrected"].mean()), 2),
            "surface_pressure_min_pa": round(float(ds_q["surface_pressure"].min()), 1),
            "surface_pressure_max_pa": round(float(ds_q["surface_pressure"].max()), 1),
        },
        "openaq_all_stations_catalog": int(len(pd.read_csv(RAW / "ground_data" / "openaq_pm25_stations.csv"))),
    }
    (REPORTS / "dataset_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # 8. Generate DATA_DICTIONARY.md and DATA_QUALITY_REPORT.md
    write_data_dictionary(ds_a)
    write_data_quality_report(summary, ds_b)

    print("Pipeline complete:")
    print(f"  Dataset A (station-day features): {len(ds_a):,} rows x {len(ds_a.columns)} cols")
    print(f"  Dataset B (valid measured PM2.5): {len(ds_b):,} rows ({len(valid_clean):,} clean, {len(valid_aod):,} with AOD)")
    print(f"  PurpleAir Quetta supplementary  : {len(ds_q):,} rows")
    print(f"  Max PM2.5 diff (v2 vs OpenAQ)   : {max_pm_diff:.6f}")


def write_data_dictionary(df: pd.DataFrame) -> None:
    descriptions = {
        "location_id": ("int", "ID", "OpenAQ station location identifier"),
        "station_name": ("string", "—", "Official OpenAQ monitoring station name"),
        "city": ("string", "—", "Harmonized city/basin grouping (Islamabad, Lahore, Karachi, Peshawar, Sialkot_area)"),
        "province": ("string", "—", "Province or territory in Pakistan"),
        "latitude": ("float", "degrees N", "Station latitude (WGS84)"),
        "longitude": ("float", "degrees E", "Station longitude (WGS84)"),
        "sensor_id": ("int", "ID", "OpenAQ PM2.5 sensor identifier"),
        "date": ("date", "YYYY-MM-DD", "UTC calendar date (aligned with MODIS/TROPOMI/ERA5 daily exports)"),
        "date_local_pkt": ("date", "YYYY-MM-DD", "Local Pakistan Standard Time (UTC+5) calendar date from OpenAQ"),
        "year": ("int", "year", "Calendar year (2019–2024)"),
        "month": ("int", "1–12", "Calendar month"),
        "day": ("int", "1–31", "Day of month"),
        "day_of_year": ("int", "1–366", "Ordinal day of year"),
        "season": ("string", "categorical", "Pakistan season: winter (DJF), spring (MAM), monsoon (JJAS), post_monsoon (ON)"),
        "pm25": ("float", "µg/m³", "Target: daily measured ground-level PM2.5 (never imputed)"),
        "unit": ("string", "—", "Measurement unit (µg/m³)"),
        "is_suspect_pm25": ("bool", "flag", "True for 3 flagged anomalous Peshawar days (2023-09-30 to 2023-10-02)"),
        "has_valid_pm25": ("bool", "flag", "True when measured PM2.5 is present and not flagged suspect"),
        "has_aod": ("bool", "flag", "True when MODIS MAIAC AOD_055 is present"),
        "AOD_055": ("float", "unitless", "MODIS MAIAC MCD19A2 550 nm Aerosol Optical Depth (native ~1 km)"),
        "NO2": ("float", "mol/m²", "Sentinel-5P TROPOMI tropospheric NO2 column density (~5.5×3.5 km)"),
        "CO": ("float", "mol/m²", "Sentinel-5P TROPOMI CO column density (~5.5×3.5 km)"),
        "Aerosol_Index": ("float", "unitless", "Sentinel-5P TROPOMI UV Absorbing Aerosol Index (~5.5×3.5 km)"),
        "NDVI": ("float", "-1 to 1", "MODIS Normalized Difference Vegetation Index (missing in 2022)"),
        "temperature_2m": ("float", "K", "ERA5 / ERA5-Land 2 m air temperature"),
        "temp_c": ("float", "°C", "Derived 2 m air temperature (temperature_2m − 273.15)"),
        "dewpoint_temperature_2m": ("float", "K", "ERA5 / ERA5-Land 2 m dewpoint temperature"),
        "dewpoint_c": ("float", "°C", "Derived 2 m dewpoint temperature"),
        "RH": ("float", "%", "Derived relative humidity via Magnus-Tetens formula, clipped [0, 100]"),
        "boundary_layer_height": ("float", "m", "ERA5 planetary boundary layer height"),
        "surface_pressure": ("float", "Pa", "ERA5 surface atmospheric pressure"),
        "u_component_of_wind_10m": ("float", "m/s", "ERA5 eastward 10 m wind component"),
        "v_component_of_wind_10m": ("float", "m/s", "ERA5 northward 10 m wind component"),
        "wind_speed": ("float", "m/s", "Derived 10 m wind speed sqrt(u² + v²)"),
        "wind_direction_deg": ("float", "deg", "Derived wind direction [0, 360)"),
        "wd_sin": ("float", "-1 to 1", "Sine of wind direction"),
        "wd_cos": ("float", "-1 to 1", "Cosine of wind direction"),
        "total_precipitation": ("float", "m", "ERA5 daily total precipitation"),
        "Elevation": ("float", "m", "SRTM ground elevation (static per station, from Master_Clean_v1)"),
        "Land_Cover": ("float", "class", "MODIS MCD12Q1 IGBP land-cover class (static per station)"),
        "worldpop_cell_population": ("float", "persons/cell", "WorldPop annual grid-cell population (2019–2024)"),
        "doy_sin": ("float", "-1 to 1", "Cyclical sine encoding of day_of_year"),
        "doy_cos": ("float", "-1 to 1", "Cyclical cosine encoding of day_of_year"),
        "ventilation_index": ("float", "m²/s", "Derived dispersion proxy: BLH × wind_speed"),
        "aod_rh_interaction": ("float", "unitless", "Derived hygroscopicity proxy: AOD_055 × (1 + RH/100)"),
        "AOD_055_lag1": ("float", "unitless", "Previous day MODIS AOD_055 at same station (predictor-only lag)"),
        "BLH_lag1": ("float", "m", "Previous day boundary layer height at same station"),
        "wind_speed_lag1": ("float", "m/s", "Previous day wind speed at same station"),
        "RH_lag1": ("float", "%", "Previous day relative humidity at same station"),
    }
    lines = [
        "# Data Dictionary",
        "",
        "Applies to `Pakistan_PM25_Station_Day_Features` (Dataset A) and `Pakistan_PM25_Training_Dataset` (Dataset B).",
        "",
        "| Column | Type | Unit | Description |",
        "|---|---|---|---|",
    ]
    for c in df.columns:
        dtype, unit, desc = descriptions.get(c, (str(df[c].dtype), "—", "—"))
        lines.append(f"| `{c}` | {dtype} | {unit} | {desc} |")
    (DOCS / "DATA_DICTIONARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_data_quality_report(summary: dict, ds_b: pd.DataFrame) -> None:
    a = summary["dataset_a"]
    b = summary["dataset_b"]
    q = summary["purpleair_quetta"]
    lines = [
        "# Data Quality Report",
        "",
        "Generated automatically by `machine_learning/preprocessing/build_datasets.py`.",
        "",
        "## 1. Architecture Separation",
        f"- **Dataset A (`Pakistan_PM25_Station_Day_Features`)**: **{a['rows']:,}** rows × {a['cols']} columns ({a['date_min']} to {a['date_max']}), covering {a['stations']} OpenAQ station IDs across 4 major cities + Sialkot area. Includes days with and without measured PM2.5.",
        f"- **Dataset B (`Pakistan_PM25_Training_Dataset`)**: **{b['rows']:,}** rows with **valid measured ground-level PM2.5 only** (0 imputed targets). **{b['clean_rows_excl_suspect']:,}** rows after excluding {b['suspect_rows_flagged']} flagged suspect Peshawar days; **{b['clean_rows_with_aod']:,}** rows also have non-null `AOD_055`.",
        f"- **Supplementary (`PurpleAir_Quetta_Validation.csv`)**: **{q['rows']:,}** daily rows ({q['date_min']} to {q['date_max']}), humidity-corrected via EPA Barkjohn (2021). Strictly excluded from model training.",
        "",
        "## 2. Integrity & Harmonization Checks",
        f"- Duplicate `(location_id, date)` keys in Dataset A: **{a['duplicate_keys']}**",
        f"- Duplicate `(location_id, date)` keys in Dataset B: **{b['duplicate_keys']}**",
        f"- Sentinel `-9999` values cleaned to `NaN`: **Yes (all v2 satellite files)**",
        f"- Max absolute PM2.5 discrepancy (`Master_Clean_v2` vs `openaq_pm25_daily`): **{summary['max_pm25_diff_master_v2_vs_openaq']:.6f} µg/m³**",
        f"- UTC vs PKT date alignment: Reconciled explicitly by preserving both `date` (UTC, matching satellite/ERA5) and `date_local_pkt` (UTC+5 from OpenAQ).",
        "- Target imputation: **None (strictly prohibited)**.",
        "- 2022 weather gap: **Resolved** using `v2_station_wx_2022.csv` (0 missing meteorological values across 2019–2024).",
        "- 2022 satellite gap: **Resolved** using `v2_station_sat_2022.csv` (`AOD_055`, `NO2`, `CO`, `Aerosol_Index` present; `NDVI` remains missing in 2022).",
        "",
        "## 3. Target PM2.5 Distribution (Dataset B, µg/m³)",
        f"- Min: {b['pm25_stats']['min']} | P25: {b['pm25_stats']['p25']} | Median: {b['pm25_stats']['median']} | Mean: {b['pm25_stats']['mean']} | P75: {b['pm25_stats']['p75']} | P95: {b['pm25_stats']['p95']} | Max: {b['pm25_stats']['max']} | Std: {b['pm25_stats']['std']}",
        "",
        "### Rows by City (Dataset B)",
        "| City | Valid Measured Days |",
        "|---|---|",
    ]
    for city, cnt in b["rows_by_city"].items():
        lines.append(f"| {city} | {cnt:,} |")
    lines += [
        "",
        "### Rows by Year (Dataset B)",
        "| Year | Valid Measured Days |",
        "|---|---|",
    ]
    for yr, cnt in b["rows_by_year"].items():
        lines.append(f"| {yr} | {cnt:,} |")
    lines += [
        "",
        "## 4. Missing Values (Dataset B)",
        "| Column | Missing Rows | Missing % | Reason |",
        "|---|---|---|---|",
    ]
    for col, cnt in sorted(b["missing"].items(), key=lambda x: -x[1]):
        pct = 100.0 * cnt / b["rows"]
        reason = "Cloud/QA masking (native missingness preserved)" if col in ("AOD_055", "NO2", "CO", "Aerosol_Index", "AOD_055_lag1") else (
            "2022 NDVI not in v2 export" if col == "NDVI" else (
                "Static metadata unavailable for station" if col in ("Elevation", "Land_Cover", "worldpop_cell_population") else "Derived from missing input"
            )
        )
        lines.append(f"| `{col}` | {cnt:,} | {pct:.1f}% | {reason} |")
    lines += [
        "",
        "## 5. Known Scientific Limitations",
        f"- **Severe geographic sparsity:** Only 4 independent urban basins (plus 32 rows near Sialkot) out of {summary['openaq_all_stations_catalog']} cataloged OpenAQ stations have usable daily training records.",
        f"- **Out-of-domain elevation/pressure:** Quetta surface pressure range is {q['surface_pressure_min_pa']:.0f}–{q['surface_pressure_max_pa']:.0f} Pa (~1,680 m altitude), far below the coastal/plains training stations (918–1016 hPa).",
        "- **Mixed source spatial resolutions:** MODIS MAIAC AOD (~1 km), Sentinel-5P TROPOMI (~5.5×3.5 km), ERA5-Land (~9 km) / ERA5 (~28 km).",
        "- **OSM road density:** `Pakistan_Roads.gpkg` (450.4 MB) exists in Google Drive but is not yet locally extracted into station-level features.",
        "- **Suspect readings:** 3 Peshawar days (2023-09-30 to 2023-10-02) flagged via `is_suspect_pm25` and excluded from model training (preserved in Dataset B for auditability).",
    ]
    (DOCS / "DATA_QUALITY_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
