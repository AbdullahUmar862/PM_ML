"""
SQLite development database setup & idempotent seeding from processed datasets.
Matches the logical schema of backend/app/database/schema_postgis.sql.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DB_PATH = ROOT / "backend" / "app" / "database" / "pm25.db"
PROCESSED = ROOT / "data" / "processed"
REPORTS_DATA = ROOT / "reports" / "data_audit"
REPORTS_ML = ROOT / "reports" / "model_evaluation"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_and_seed_db(force: bool = False) -> dict:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if force and DB_PATH.exists():
        DB_PATH.unlink()

    conn = get_conn()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS monitoring_stations (
            location_id INTEGER PRIMARY KEY,
            station_name TEXT NOT NULL,
            city TEXT NOT NULL,
            province TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            elevation_m REAL,
            land_cover_class REAL,
            total_days INTEGER DEFAULT 0,
            valid_pm25_days INTEGER DEFAULT 0,
            date_min TEXT,
            date_max TEXT,
            mean_pm25 REAL
        );

        CREATE TABLE IF NOT EXISTS station_day_observations (
            location_id INTEGER NOT NULL,
            station_name TEXT NOT NULL,
            city TEXT NOT NULL,
            province TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            date TEXT NOT NULL,
            date_local_pkt TEXT,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            season TEXT,
            pm25 REAL,
            has_valid_pm25 INTEGER NOT NULL,
            is_suspect_pm25 INTEGER NOT NULL,
            has_aod INTEGER NOT NULL,
            predicted_pm25 REAL,
            lower_90 REAL,
            upper_90 REAL,
            pred_model_used TEXT,
            display_pm25 REAL,
            source_type TEXT NOT NULL,
            out_of_domain INTEGER NOT NULL DEFAULT 0,
            AOD_055 REAL,
            NO2 REAL,
            CO REAL,
            Aerosol_Index REAL,
            NDVI REAL,
            temp_c REAL,
            RH REAL,
            boundary_layer_height REAL,
            surface_pressure REAL,
            wind_speed REAL,
            wd_sin REAL,
            wd_cos REAL,
            total_precipitation REAL,
            Elevation REAL,
            Land_Cover REAL,
            worldpop_cell_population REAL,
            doy_sin REAL,
            doy_cos REAL,
            PRIMARY KEY (location_id, date)
        );

        CREATE INDEX IF NOT EXISTS idx_obs_date ON station_day_observations(date);
        CREATE INDEX IF NOT EXISTS idx_obs_city_date ON station_day_observations(city, date);
        CREATE INDEX IF NOT EXISTS idx_obs_year_month ON station_day_observations(year, month);

        CREATE TABLE IF NOT EXISTS quetta_supplementary (
            date TEXT PRIMARY KEY,
            pa_pm25_atm REAL,
            pa_humidity REAL,
            pa_pm25_corrected REAL,
            AOD_055 REAL,
            NO2 REAL,
            CO REAL,
            Aerosol_Index REAL,
            temp_c REAL,
            RH REAL,
            boundary_layer_height REAL,
            surface_pressure REAL,
            wind_speed REAL
        );
        """
    )

    existing = cur.execute("SELECT COUNT(*) FROM station_day_observations").fetchone()[0]
    if existing > 0 and not force:
        st_count = cur.execute("SELECT COUNT(*) FROM monitoring_stations").fetchone()[0]
        conn.close()
        return {"seeded": False, "observations": existing, "stations": st_count}

    parquet_path = PROCESSED / "station_day_with_predictions.parquet"
    if not parquet_path.exists():
        parquet_path = PROCESSED / "Pakistan_PM25_Station_Day_Features.parquet"
    df = pd.read_parquet(parquet_path)

    # Ensure prediction columns exist even if seeded before geospatial export
    for col, default in [
        ("predicted_pm25", None), ("lower_90", None), ("upper_90", None),
        ("pred_model_used", None), ("display_pm25", None), ("source_type", "measured"),
        ("out_of_domain", 0),
    ]:
        if col not in df.columns:
            df[col] = default

    df["has_valid_pm25"] = df["has_valid_pm25"].astype(int)
    df["is_suspect_pm25"] = df["is_suspect_pm25"].astype(int)
    df["has_aod"] = df["has_aod"].astype(int)
    df["out_of_domain"] = df["out_of_domain"].fillna(0).astype(int)

    cols = [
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
    df_ins = df[cols].copy()
    cur.execute("DELETE FROM station_day_observations")
    df_ins.to_sql("station_day_observations", conn, if_exists="append", index=False)

    # Build monitoring_stations summary table
    st_rows = []
    for loc_id, grp in df.groupby("location_id"):
        valid = grp[grp["has_valid_pm25"] == 1]["pm25"].dropna()
        st_rows.append((
            int(loc_id),
            str(grp["station_name"].iloc[0]),
            str(grp["city"].iloc[0]),
            str(grp["province"].iloc[0]),
            float(grp["latitude"].iloc[0]),
            float(grp["longitude"].iloc[0]),
            None if pd.isna(grp["Elevation"].iloc[0]) else float(grp["Elevation"].iloc[0]),
            None if pd.isna(grp["Land_Cover"].iloc[0]) else float(grp["Land_Cover"].iloc[0]),
            int(len(grp)),
            int(len(valid)),
            str(grp["date"].min()),
            str(grp["date"].max()),
            None if valid.empty else round(float(valid.mean()), 2),
        ))
    cur.execute("DELETE FROM monitoring_stations")
    cur.executemany(
        """
        INSERT INTO monitoring_stations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        st_rows,
    )

    # Seed supplementary Quetta PurpleAir table
    qp = PROCESSED / "PurpleAir_Quetta_Validation.csv"
    if qp.exists():
        qdf = pd.read_csv(qp)
        qcols = [
            "date", "pa_pm25_atm", "pa_humidity", "pa_pm25_corrected",
            "AOD_055", "NO2", "CO", "Aerosol_Index",
            "temp_c", "RH", "boundary_layer_height", "surface_pressure", "wind_speed",
        ]
        cur.execute("DELETE FROM quetta_supplementary")
        qdf[[c for c in qcols if c in qdf.columns]].to_sql("quetta_supplementary", conn, if_exists="append", index=False)

    conn.commit()
    conn.close()
    return {"seeded": True, "observations": len(df_ins), "stations": len(st_rows)}


if __name__ == "__main__":
    res = init_and_seed_db(force=True)
    print("SQLite DB seeded:", json.dumps(res))
