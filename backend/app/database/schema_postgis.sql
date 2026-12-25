-- PostgreSQL + PostGIS Production Schema
-- Satellite-Based PM2.5 Air Pollution Estimation for Pakistan
-- Note: Local development runs SQLite (backend/app/database/pm25.db) with matching logical entities.

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS monitoring_stations (
    location_id       INTEGER PRIMARY KEY,
    station_name      TEXT NOT NULL,
    city              TEXT NOT NULL,
    province          TEXT NOT NULL,
    latitude          DOUBLE PRECISION NOT NULL,
    longitude         DOUBLE PRECISION NOT NULL,
    elevation_m       DOUBLE PRECISION,
    land_cover_class  DOUBLE PRECISION,
    geom              GEOGRAPHY(POINT, 4326) GENERATED ALWAYS AS (
        ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
    ) STORED
);

CREATE INDEX IF NOT EXISTS idx_stations_geom ON monitoring_stations USING GIST (geom);

CREATE TABLE IF NOT EXISTS station_day_observations (
    id                      BIGSERIAL PRIMARY KEY,
    location_id             INTEGER NOT NULL REFERENCES monitoring_stations(location_id),
    date_utc                DATE NOT NULL,
    date_local_pkt          DATE,
    year                    INTEGER NOT NULL,
    month                   INTEGER NOT NULL,
    season                  TEXT,
    pm25_ugm3               DOUBLE PRECISION,  -- NULL when unmeasured; NEVER imputed
    is_suspect_pm25         BOOLEAN DEFAULT FALSE,
    aod_055                 DOUBLE PRECISION,
    no2                     DOUBLE PRECISION,
    co                      DOUBLE PRECISION,
    aerosol_index           DOUBLE PRECISION,
    ndvi                    DOUBLE PRECISION,
    temp_c                  DOUBLE PRECISION,
    rh_pct                  DOUBLE PRECISION,
    boundary_layer_height   DOUBLE PRECISION,
    surface_pressure_pa     DOUBLE PRECISION,
    wind_speed_ms           DOUBLE PRECISION,
    wd_sin                  DOUBLE PRECISION,
    wd_cos                  DOUBLE PRECISION,
    total_precipitation_m   DOUBLE PRECISION,
    worldpop_cell_pop       DOUBLE PRECISION,
    UNIQUE (location_id, date_utc)
);

CREATE INDEX IF NOT EXISTS idx_obs_date ON station_day_observations (date_utc);
CREATE INDEX IF NOT EXISTS idx_obs_loc_date ON station_day_observations (location_id, date_utc);

CREATE TABLE IF NOT EXISTS pm25_predictions (
    id                   BIGSERIAL PRIMARY KEY,
    date_utc             DATE NOT NULL,
    city                 TEXT,
    latitude             DOUBLE PRECISION NOT NULL,
    longitude            DOUBLE PRECISION NOT NULL,
    source_type          TEXT NOT NULL DEFAULT 'model_estimate', -- 'model_estimate' vs 'measured'
    model_name           TEXT NOT NULL,
    model_version        TEXT NOT NULL,
    predicted_pm25_ugm3  DOUBLE PRECISION NOT NULL,
    lower_90_ugm3        DOUBLE PRECISION,
    upper_90_ugm3        DOUBLE PRECISION,
    aqi_us_epa_2024      INTEGER NOT NULL,
    aqi_category         TEXT NOT NULL,
    out_of_domain        BOOLEAN DEFAULT FALSE,
    doa_warning          TEXT,
    created_at           TIMESTAMPTZ DEFAULT NOW(),
    geom                 GEOGRAPHY(POINT, 4326) GENERATED ALWAYS AS (
        ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
    ) STORED
);

CREATE INDEX IF NOT EXISTS idx_pred_geom ON pm25_predictions USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_pred_date ON pm25_predictions (date_utc);

CREATE TABLE IF NOT EXISTS model_registry (
    model_name     TEXT PRIMARY KEY,
    model_version  TEXT NOT NULL,
    target_tf      TEXT NOT NULL,
    n_train        INTEGER NOT NULL,
    is_best        BOOLEAN DEFAULT FALSE,
    metrics_json   JSONB NOT NULL,
    trained_at     TIMESTAMPTZ DEFAULT NOW()
);
