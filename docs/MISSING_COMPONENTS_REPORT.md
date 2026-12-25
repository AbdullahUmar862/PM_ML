# Missing Components Report

Gap analysis comparing the approved RCET UET Lahore Project Proposal against audited Google Drive assets and `pm25-dashboard-v2-source.zip`.

| Component | Priority | Current State | Work Needed |
|---|---|---|---|
| **Dataset A & B reproducible builder** | High | Only `Master_Clean_v2.csv` (9,162 rows) exists; `v2_station_sat/wx` (24,112 rows) not unified; static features (`Elevation`, `Land_Cover`, `worldpop_cell_population`) dropped | Build `machine_learning/preprocessing/build_datasets.py` producing Dataset A (24,112 station-days), Dataset B (valid PM2.5 = 8,310 rows), `DATA_DICTIONARY.md`, and `DATA_QUALITY_REPORT.md`. Keep PurpleAir separate. |
| **LightGBM Regressor** | High | Missing | Train & evaluate with all CV schemes + tuned params + save bundle. |
| **Feed-Forward Neural Network** | High | Missing | Train PyTorch MLP (`StandardScaler` + `SimpleImputer` inside split to prevent leakage) with early stopping & save bundle. |
| **Proposal-exact validation splits** | High | Missing 2019–22 / 2023 / 2024 split and `location_id` leave-station-out | Add both alongside existing leave-city-out, rolling forward-in-time, and 10-fold random CV. Report R², RMSE, MAE, Bias (MBE). |
| **Training dataset scope comparison** | Medium | Existing notebook restricted to rows with non-null `AOD_055` (`n=4,781`), dropping 3,529 valid PM2.5 days | Evaluate BOTH `AOD-present` (`n=4,781`, apples-to-apples with existing Drive XGBoost!) AND `all valid PM2.5` (`n≈8,307`, native NaN handling for XGB/LGBM + imputation for MLR/RF/FNN) and compare honestly! |
| **SHAP Explainability & Plots** | High | Only normalized mean |SHAP| text printed in notebook | Compute global + local SHAP values, generate summary/residual/actual-vs-predicted figures, serve per-prediction SHAP via API. |
| **Geospatial Estimation Pipeline** | High | Only synthetic frontend IDW canvas | Build model-driven Pakistan spatial grid prototype (GeoJSON + CSV export + DoA pressure/elevation warnings + explicit resolution disclosure). |
| **FastAPI Backend + Database** | High | Completely missing | Implement FastAPI service (`backend/`), SQLite database seeded from Dataset A/B + stations + models + metrics, PostgreSQL/PostGIS schema SQL (`schema_postgis.sql`), CORS, logging, validation, `/api/*` + proposal `/history`, `/predict`, `/map` routes. |
| **Frontend Integration & New Pages** | High | Existing 5-page React dashboard runs on SAMPLE data | Connect to live FastAPI backend; remove `IS_SAMPLE` fallback banner when live; add **Predict**, **Models**, and **Datasets** pages; upgrade **Map** (measured vs estimated layers + popups), **Trends** (daily/monthly/annual + station comparison), and **About** (real results + limitations). Maintain full English/Urdu RTL & WCAG 2.1 AA! |
| **Automated Test Suite** | High | Only `frontend/tests/a11y.py` | Add pytest suite covering data integrity, ML loading/leakage/prediction, FastAPI endpoints, AQI conversion; verify Vite production build. |
| **Full Documentation Set (15 files)** | Medium | Only frontend README | Generate all 15 requested markdown documents grounded in verified outputs. |
| **OSM Road Density Features** | Low / Deferred | `Pakistan_Roads.gpkg` (450.4 MB) sits on Drive; not downloaded locally | Document clearly as Drive-available raw asset not yet integrated into station feature table (no fake values inserted). |
| **Human SUS Test & Native Urdu Review** | Manual (Team) | Planned in proposal (10–15 participants, target ≥ 70) | Provide complete SUS protocol & checklist in `HCI_ACCESSIBILITY_REPORT.md` — cannot be fabricated. |
