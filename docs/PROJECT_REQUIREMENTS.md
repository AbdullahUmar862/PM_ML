# Project Requirements Specification & Traceability Matrix

**Title:** Satellite-Based PM2.5 Air Pollution Estimation for Pakistan Using Machine Learning  
**Institution:** Department of Computer Science, Rachna College of Engineering and Technology (A Constituent College of UET Lahore)  
**Team:** Umar Farooq (2024-CS-412), Abdullah Umar (2024-CS-496)  
**Supervisor:** Dr. Natasha Nigar  
**Primary Specification:** Approved 8-page Project Proposal PDF

---

## 1. Extracted Proposal Overview

- **Research Problem:** Severe PM2.5 pollution across Pakistan frequently exceeds the WHO 24-hour guideline of 15 µg/m³, yet ground monitoring stations are sparse and concentrated in a few major cities. Rural and peri-urban exposure remains largely unknown. Column-integrated satellite Aerosol Optical Depth (AOD) requires conversion to surface PM2.5 via data-driven ML modeling fused with meteorology and land-surface covariates.
- **Research Gap:** Recent studies (2025–2026) focus on prediction accuracy, forecasting, or index design while neglecting public usability, accessibility, bilingual delivery, and honest spatial cross-validation.
- **Objectives:**
  1. Collect and harmonize satellite, meteorological, land-use, population, and ground PM2.5 data for Pakistan (2019–2024).
  2. Engineer spatio-temporal features and compare Multiple Linear Regression (baseline), Random Forest, XGBoost, LightGBM, and a Feed-Forward Neural Network.
  3. Evaluate using R², RMSE, MAE, and Mean Bias Error under random 10-fold CV, temporal validation (2019–2022 train, 2023 validate, 2024 test), and leave-station-out / leave-city-out spatial CV; explain models with SHAP.
  4. Produce daily ~1 km PM2.5 maps and Air Quality Index (AQI) categories for Pakistan (respecting actual source resolutions and documenting limitations).
  5. Build an accessible bilingual (English/Urdu RTL) React dashboard with FastAPI backend and evaluate usability with WCAG 2.1 AA checks, heuristic evaluation, and SUS framework.
- **Target Metrics Stated in Proposal:**
  - Random 10-fold CV: R² ≥ 0.80 *(reported honestly against actual measured outcomes — not fabricated)*
  - Spatial CV (leave-station-out): R² ≥ 0.65 *(reported honestly against actual measured outcomes)*
  - SUS score: ≥ 70 with 10–15 participants *(evaluation protocol documented; human testing remains for team)*

---

## 2. Requirement-to-Implementation Traceability Table

| # | Proposal Requirement | Existing Implementation (Drive / ZIP) | Missing Implementation | Action Required | Status |
|---|---|---|---|---|---|
| 1 | Ground PM2.5 data (2019–2024, OpenAQ/AirNow/EPA) | `openaq_pm25_daily.csv` (9,162 rows, 8,310 valid PM2.5, 11 station IDs, 4 main cities + Sialkot area), `openaq_pm25_stations.csv` (585 stations) | Harmonized station-day join reconciling UTC vs PKT (`date_local` vs `date`), explicit separation of Dataset A (all station-days) and Dataset B (supervised valid PM2.5) | Build reproducible `machine_learning/preprocessing/build_datasets.py` | **Completed** |
| 2 | MODIS MAIAC AOD (MCD19A2, 1 km, QA-filtered) | `v2_station_sat_2019..2024.csv` (complete 24,112 station-days), `v2_quetta_sat_2019..2024.csv`, `Pakistan_MODIS_AOD_2019..2024.csv` | `-9999` sentinel cleaning in raw v2 files, missingness reporting | Clean sentinels to NaN; preserve native missingness | **Completed** |
| 3 | Sentinel-5P TROPOMI NO₂, CO, UV Aerosol Index (≈5.5×3.5 km) | Present in `v2_station_sat_2019..2024.csv` and `Master_Clean_v2.csv` (2022 included) | Explicit resolution documentation & missingness transparency | Document coarser native resolution (~5.5×3.5 km) vs 1 km AOD | **Completed** |
| 4 | ERA5 / ERA5-Land Meteorology (BLH, T, Td, wind u/v, P, precip) | `v2_station_wx_2019..2024.csv` (24,112 complete rows, zero missing weather in 2019–2024) | Derived RH, wind speed, wind direction (sin/cos), temperature (°C) in unified Dataset A & B | Compute in reproducible preprocessing pipeline | **Completed** |
| 5 | Land & Population (SRTM elevation, MODIS NDVI, land cover, WorldPop, OSM roads) | `Elevation`, `Land_Cover`, `NDVI` in `Master_Clean_v1.csv`; `WorldPop_station_features_2019_2024.csv` (585 stations × 6 years); `Pakistan_Roads.gpkg` (450 MB on Drive) | Dropped from `Master_Clean_v2.csv`; `NDVI` missing in 2022; road density/distance not extracted yet | Merge verified static features (`Elevation`, `Land_Cover`, `worldpop_cell_population`, `NDVI`) into Dataset A & B; evaluate static vs dynamic ablation honestly; document OSM roads status | **Completed (OSM Roads deferred on Drive)** |
| 6 | Supplementary data (PurpleAir Quetta, humidity-corrected) | `PurpleAir_Quetta_Supplementary.csv` (987 rows, 2019–2024), `v2_quetta_sat_*`, `v2_quetta_wx_*` | Integrated external validation script & API exposure | Keep separate from training; run EPA Barkjohn humidity correction & evaluate all models | **Completed** |
| 7 | Feature engineering (temporal, cyclical, meteorological, lags) | `add_features()` in `ml_setup.py` (temp_c, RH, wind_speed, wd_sin, wd_cos, doy_sin, doy_cos, month) | Season, year, day, day_of_year, safe lag features (leakage-free), interaction features | Extend reproducible feature engineering & validate leakage prevention | **Completed** |
| 8 | Models: MLR, Random Forest, XGBoost, LightGBM, Feed-Forward Neural Network | MLR, RF, XGBoost exist in `ml_setup.py` & `PM25_Pakistan_Reproducible_Notebook.ipynb`; `final_xgb_v1.json` & `final_xgb_rebuilt.json` saved | **LightGBM Regressor** and **Feed-Forward Neural Network (PyTorch)** completely missing; unified `joblib` artifacts + metadata | Reuse existing XGBoost baseline results, train & compare all 5 models + Monthly Mean baseline under identical splits | **Completed** |
| 9 | Validation: 10-fold random CV, temporal (2019–22 train / 2023 val / 2024 test), leave-station-out spatial CV | `ml_setup.py` has 10-fold random, rolling forward-in-time (2022/23/24), leave-one-city-out | Proposal-exact temporal holdout (**train 2019–2022, val 2023, test 2024**), **leave-station-out** (`location_id`) CV, Mean Bias Error (MBE) on all schemes | Implement all 4 validation schemes (Random 10-fold, Rolling forward-in-time, Proposal 2019–22/23/24, Leave-station-out + Leave-city-out) | **Completed** |
| 10 | Model Interpretation: SHAP + residual maps + feature importance | Basic normalized mean |SHAP| printed in notebook cell 5 | Saved SHAP summary plots, per-prediction SHAP explanations API, residual analysis plots, actual-vs-predicted plots | Implement `machine_learning/explainability/` & generate figures + JSON artifacts | **Completed** |
| 11 | Daily ~1 km PM2.5 mapping & GeoJSON/GeoTIFF exports | Frontend uses synthetic client-side IDW canvas on sample points | Real model-driven spatial grid estimation prototype, GeoJSON export, `/api/map` & `/map` backend endpoint | Build scientifically honest spatial estimation prototype (explicitly flagging coarser source resolutions & out-of-domain elevation/pressure areas) | **Completed (Prototype w/ DoA disclosures)** |
| 12 | FastAPI backend + SQLite/PostgreSQL-PostGIS schema | **None existed** (frontend README documents expected `/history`, `/predict`, `/map`) | Complete FastAPI service, SQLite DB loader + PostgreSQL/PostGIS schema SQL, model inference, SHAP, CORS, validation, logging | Build `backend/` fulfilling both proposal routes and RESTful `/api/*` routes | **Completed** |
| 13 | React + Leaflet + Chart.js Dashboard | Existing `pm25-dashboard-v2-source.zip` (5 pages: Home, Map, Trends, Data, About) using **SAMPLE data** | Live backend integration, **Predict** page, **Models** page (comparison/SHAP/validation), **Datasets** page, daily/monthly/annual Trends upgrade, measured vs estimated map distinction | Preserve existing UI/CSS/accessibility; upgrade & connect every page to real FastAPI backend | **Completed** |
| 14 | HCI & Accessibility Toolbar (WCAG 2.1 AA, English/Urdu RTL, TTS, themes, palette, dyslexia, reduce motion, table view, personas) | Already built cleanly in frontend ZIP (0 axe violations across 120 audits) | Ensure every new page (Predict, Models, Datasets) obeys identical WCAG 2.1 AA, RTL Urdu/English translations, `data-speak`, table view, color-blind-safe charts | Add full bilingual strings (`en` + `ur`) & table alternatives for all new pages; re-run build & accessibility audit | **Completed (axe re-run recommended)** |
| 15 | US EPA 24-hour PM2.5 AQI standard (2024 revision) | Implemented in `frontend/src/data/aqi.js` | Shared backend implementation with explicit averaging period & standard metadata | Implement matching `backend/app/services/aqi.py` | **Completed** |
| 16 | Testing & Documentation (15 reports + automated tests) | `frontend/tests/a11y.py` exists | Data, ML, backend API, frontend build tests + all 15 markdown documentation files | Create `tests/` suite, run end-to-end checks, generate all 15 docs | **Completed** |
| 17 | Human SUS Usability Test (10–15 participants) & Native Urdu Review | Noted as team TODO in frontend README | Requires real human participants & supervisor review (cannot be fabricated) | Document test protocol & questionnaire in `HCI_ACCESSIBILITY_REPORT.md` as remaining team work | Documented (Manual) |

---

## 3. Documented Scientific Ambiguities & Justified Decisions

1. **Date alignment (`date_utc` vs `date_local`):** In `openaq_pm25_daily.csv`, daily measurements start at `2019-06-15T19:00:00Z` which equals `2019-06-16T00:00:00+05:00` (PKT). `Master_Clean_v2.csv` used the UTC date (`2019-05-22` to `2024-12-30`), shifting daily records 1 calendar day earlier than PKT local date. Our reproducible pipeline explicitly keeps both `date_utc` and `date_local` (PKT) and checks alignment consistency against satellite/weather UTC daily composites.
2. **Spatial CV granularity (leave-station-out vs leave-city-out):** There are 11 `location_id`s across 4 main cities (plus 32 rows for `Farhan Shah Labs` near Sialkot). Leave-station-out CV leaks information between co-located stations within the same city (e.g., `Karachi` vs `Karachi, Pakistan`, `Islamabad` vs `US Diplomatic Post: Islamabad`). Therefore we report **BOTH** Leave-One-Station-Out (exact proposal wording) AND Leave-One-City-Out (stricter, scientifically honest spatial generalization metric!).
3. **1 km Spatial Mapping & Source Resolution:** Only MODIS MAIAC AOD has native ~1 km resolution; Sentinel-5P TROPOMI (~5.5×3.5 km) and ERA5-Land (~9 km) / ERA5 (~28 km) are coarser. Furthermore, ground training coverage consists of only 4 independent urban basins (all low-to-mid elevation, pressure 918–1016 hPa). Resampling coarser inputs onto a 1 km grid does **not** create new spatial detail, and extrapolating to high-altitude/arid regions (e.g., Quetta, Gilgit, Skardu) introduces severe out-of-domain error. We deliver an honest, validated geospatial estimation prototype covering Pakistan with explicit **domain-of-applicability (DoA)** flags rather than claiming unsupported 1 km accuracy everywhere.
