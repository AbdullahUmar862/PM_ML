# Testing Report

## 1. Automated Verification Summary

| Suite | Command | Result | Details |
|---|---|---|---|
| Data Pipeline & Feature Engineering | `python machine_learning/preprocessing/build_datasets.py` | **PASSED** (15s) | Dataset A: `24,112 × 49`; Dataset B: `8,310` valid PM2.5 (`8,307` clean, `4,781` w/ AOD); PurpleAir Quetta: `987`; max diff vs OpenAQ: `0.000000 µg/m³` |
| ML Training, Validation & SHAP | `python -u machine_learning/training/train_and_evaluate.py` | **PASSED** (15m 32s) | Trained & evaluated 7 models across 6 CV schemes + F20 ablation (`n=8,307`) + Quetta external validation + SHAP + 7 PNG figures |
| Geospatial Export & SQLite Seed | `generate_geospatial.py` + `db.py` | **PASSED** | `24,112` station-days enriched with predictions, `12` GeoJSON features (11 stations + Quetta supplementary), SQLite seeded (`pm25.db`) |
| Backend + Data + ML + Security Tests | `python -m pytest tests/test_pipeline_and_api.py -v` | **PASSED — 8/8** (16.50s) | Verified integrity, zero target imputation, US EPA May 2024 AQI breakpoints, `/health`, `/api/stations`, `/api/pm25`, `/history`, `/api/predict` (all 5 models + cloud-gap fallback + Quetta DoA warning + SHAP), `/api/map`, `/api/datasets`, `/api/figures`, path traversal rejection |
| Frontend Production Build | `npm run build` (inside `frontend/`) | **PASSED** (10.12s) | `1,773` modules transformed, 0 errors; bundles `Atkinson Hyperlegible Next`, `OpenDyslexic`, `Noto Nastaliq Urdu` |

## 2. Detailed pytest Results
```text
tests/test_pipeline_and_api.py::test_dataset_a_and_b_integrity PASSED    [ 12%]
tests/test_pipeline_and_api.py::test_epa_2024_aqi_conversion PASSED      [ 25%]
tests/test_pipeline_and_api.py::test_ml_evaluation_artifacts_exist_and_honest PASSED [ 37%]
tests/test_pipeline_and_api.py::test_health PASSED                       [ 50%]
tests/test_pipeline_and_api.py::test_stations_and_detail PASSED          [ 62%]
tests/test_pipeline_and_api.py::test_pm25_and_history_endpoints PASSED   [ 75%]
tests/test_pipeline_and_api.py::test_predict_and_shap_and_doa PASSED     [ 87%]
tests/test_pipeline_and_api.py::test_models_map_datasets_figures PASSED  [100%]
============================= 8 passed in 16.50s ==============================
```

## 3. Not Run / Remaining Manual Checks
- **Prior axe-core baseline (from supplied frontend README):** 120 audits, 0 violations on the original 5 routes. Re-running Playwright + `axe-core` against the 3 newly added routes (`#/predict`, `#/models`, `#/datasets`) is recommended once Playwright Chromium is available.
- **Human usability & accessibility tests:** SUS test with 10–15 participants (target ≥ 70), NVDA/TalkBack screen reader testing, Urdu voice playback verification, and native Urdu / clinical health-advice review remain team tasks.
- **Visual browser check:** Live browser rendering of Leaflet tiles and interactive forms can be inspected locally by starting the backend and frontend servers below.
