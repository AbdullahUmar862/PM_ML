# System Architecture

**Satellite-Based PM2.5 Air Pollution Estimation for Pakistan Using Machine Learning**

## High-Level Architecture

```mermaid
flowchart LR
    subgraph Sources["Existing Data Sources (Google Drive)"]
        OAQ["OpenAQ Ground PM2.5<br/>(2019–2024)"]
        SAT["MODIS MAIAC AOD (1 km)<br/>Sentinel-5P TROPOMI"]
        ERA["ERA5 / ERA5-Land<br/>Meteorology"]
        STATIC["SRTM Elevation, Land Cover<br/>WorldPop Population"]
        PA["PurpleAir Quetta<br/>(Supplementary)"]
    end

    subgraph Pipeline["Reproducible ML Pipeline"]
        PREP["build_datasets.py<br/>Dataset A (24,112) & Dataset B (8,310)"]
        TRAIN["train_and_evaluate.py<br/>MLR, RF, XGBoost, LightGBM, PyTorch FNN"]
        SHAP["SHAP TreeExplainer<br/>Conformal 90% Interval"]
        GEO["generate_geospatial.py<br/>Station-Day Predictions & GeoJSON"]
    end

    subgraph Storage["Persistence Layer"]
        DB["SQLite (Dev)<br/>PostgreSQL + PostGIS Schema (Prod)"]
        MODELS["Joblib + Native XGB + PyTorch<br/>Model Bundles"]
        FILES["Parquet / CSV / GeoJSON / PNG"]
    end

    subgraph Backend["FastAPI Service (backend/main.py)"]
        API["REST API (/api/*, /history, /predict, /map)<br/>US EPA 2024 AQI + DoA Checks"]
    end

    subgraph Frontend["Accessible React 18 Dashboard"]
        UI["Vite + React + Leaflet + Chart.js<br/>English / Urdu RTL + WCAG 2.1 AA Toolbar"]
    end

    Sources --> PREP --> TRAIN --> SHAP --> MODELS
    PREP --> GEO --> FILES
    TRAIN --> FILES
    FILES --> DB
    DB --> API
    MODELS --> API
    FILES --> API
    API <--> UI
```

## Component Responsibilities

1. **Data Pipeline (`machine_learning/preprocessing/build_datasets.py`)**
   - Strictly read-only on raw Drive copies.
   - Separates **Dataset A** (all 24,112 station-days) from **Dataset B** (8,310 valid measured PM2.5 observations).
   - Never imputes missing target PM2.5 values.
   - Preserves both UTC (`date`) and PKT (`date_local_pkt`) calendar dates.
2. **ML Training & Evaluation (`machine_learning/training/train_and_evaluate.py`)**
   - Compares Monthly Mean baseline, MLR, Random Forest, XGBoost, XGBoost (Optuna-tuned), LightGBM, and PyTorch Feed-Forward Neural Network.
   - Prevents data leakage by fitting imputers and scalers inside every CV fold.
   - Evaluates Leave-One-City-Out Spatial CV, Leave-One-Station-Out Spatial CV, Proposal Temporal Holdout (2019–2022 train / 2023 val / 2024 test), Rolling Forward-in-Time CV, and 10-Fold Random CV.
3. **Geospatial Pipeline (`machine_learning/evaluation/generate_geospatial.py`)**
   - Produces station-day predictions across Dataset A using primary AOD model + cloud-gap all-days XGBoost fallback.
   - Exports `pakistan_stations_latest.geojson` with explicit `source_type` (`measured` vs `model_estimate` vs `supplementary_sensor`) and Domain-of-Applicability (`out_of_domain`) flags.
4. **Database (`backend/app/database/`)**
   - Local development: SQLite (`pm25.db`), auto-seeded idempotently at FastAPI startup.
   - Production target: PostgreSQL + PostGIS (`schema_postgis.sql`) with `GEOGRAPHY(POINT, 4326)` columns and GIST spatial indexes.
5. **Backend (`backend/main.py`)**
   - FastAPI 2.0 serving RESTful `/api/*` endpoints plus proposal-compatible `/history`, `/predict`, and `/map`.
   - Implements US EPA May 2024 24-hour PM2.5-to-AQI conversion with explicit standard & averaging-period metadata.
6. **Frontend (`frontend/`)**
   - Preserves the supplied React 18 + Vite + Leaflet + Chart.js dashboard (`pm25-dashboard-v2-source.zip`) with all 8 views: Today, Map, History, Districts, Predict, Models, Data, Help.
   - Maintains WCAG 2.1 AA compliance, persistent Accessibility Toolbar, English/Urdu RTL layout, and color-blind-safe charts.
