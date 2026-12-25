---
title: Pakistan PM2.5 Estimation
emoji: 🌫️
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
---

# Satellite-Based PM2.5 Air Pollution Estimation for Pakistan Using Machine Learning

**Final Year Project — Department of Computer Science, Rachna College of Engineering and Technology (A Constituent College of UET Lahore)**  
**Team:** Umar Farooq (2024-CS-412), Abdullah Umar (2024-CS-496)  
**Supervisor:** Dr. Natasha Nigar

An end-to-end, reproducible, accessible research platform fusing MODIS MAIAC AOD, Sentinel-5P TROPOMI trace gases, ERA5/ERA5-Land meteorology, SRTM/MODIS land covariates, WorldPop population density, and OpenAQ ground PM2.5 observations (2019–2024) for Pakistan.

---

## Key Features & Verified Outcomes

- **Reuses existing Google Drive datasets & notebooks** (zero unnecessary recollection; originals preserved untouched in Drive).
- **Clean two-dataset architecture:**
  - **Dataset A:** `Pakistan_PM25_Station_Day_Features.{csv,parquet}` — **24,112** station-days × 49 cols (11 OpenAQ station IDs × 2,192 days, 2019–2024).
  - **Dataset B:** `Pakistan_PM25_Training_Dataset.{csv,parquet}` — **8,310** valid measured PM2.5 observations (**8,307** clean, **4,781** with non-null `AOD_055`). Target PM2.5 is **never imputed**.
  - **Supplementary:** `PurpleAir_Quetta_Validation.csv` — **987** EPA Barkjohn humidity-corrected days (kept strictly outside training).
- **All 5 proposal ML algorithms + Monthly Mean baseline trained & honestly evaluated:**
  - Best model by strictest spatial criterion (Leave-One-City-Out CV): **`XGBoost_Tuned`** (`LOCO R² = 0.397`, `RMSE = 55.5 µg/m³`; `LOSO R² = 0.528`; `Temporal Val 2023 R² = 0.797`; `Independent Test 2024 R² = 0.705`; `Random 10-Fold R² = 0.726`).
  - **`LightGBM`** achieved **`Test 2024 R² = 0.717`** (`F14`, `n=4,781`) and **`Test 2024 R² = 0.745` / `Rand 10-Fold R² = 0.758`** (`F20`, `n=8,307`).
  - **Conformal 90% prediction interval** (`×/÷ 2.36`), **Domain-of-Applicability warnings** (flags high-altitude pressure like Quetta ~830 hPa), and **live per-prediction SHAP explanations**.
- **FastAPI Backend + SQLite (Dev) + PostgreSQL/PostGIS Schema (Prod)** serving real observations, predictions, SHAP, GeoJSON map layers, diagnostic figures, and US EPA **May 2024** 24-hour PM2.5 AQI conversions.
- **Accessible Bilingual React 18 Dashboard** built directly on top of `pm25-dashboard-v2-source.zip` (8 views: **Today, Map, History, Districts, Predict, Models, Data, Help**) with English/Urdu RTL, Light/Dark/High Contrast themes, colour-blind-safe palette + SVG shapes, OpenDyslexic font, text-to-speech, keyboard shortcuts (`Alt+Shift+A`), table view toggle, and 5 user personas.

---

## Project Structure

```text
PM_ML/
├── backend/
│   ├── main.py                      # FastAPI service (/api/* + /history, /predict, /map)
│   ├── requirements.txt
│   └── app/
│       ├── database/                # db.py (SQLite seeder) + schema_postgis.sql
│       ├── schemas/models.py        # Pydantic v2 validation schemas
│       └── services/                # aqi.py (US EPA 2024) + ml_service.py (inference + SHAP)
├── frontend/                        # Upgraded React 18 + Vite + Leaflet + Chart.js dashboard
├── data/
│   ├── raw/                         # Working copies from Google Drive (never mutated)
│   ├── processed/                   # Dataset A, Dataset B, Quetta validation, predictions
│   ├── supplementary/               # PurpleAir Quetta source CSVs
│   └── geospatial/                  # pakistan_stations_latest.geojson + metadata
├── machine_learning/
│   ├── existing_from_drive/         # Original ml_setup.py, params, baseline CSVs
│   ├── preprocessing/               # build_datasets.py
│   ├── training/                    # train_and_evaluate.py
│   ├── evaluation/                  # generate_geospatial.py
│   └── saved_models/                # Joblib, native XGBoost JSON, PyTorch FNN bundles
├── notebooks/                       # Original Colab notebooks preserved
├── reports/
│   ├── data_audit/                  # initial_csv_audit.json, dataset_summary.json
│   ├── model_evaluation/            # evaluation_results.json, model_comparison_f14.csv
│   └── figures/                     # 7 matplotlib & SHAP PNG diagnostic plots
├── tests/                           # test_pipeline_and_api.py (pytest: 8/8 passing)
└── docs/                            # Complete 14-document engineering & research suite
```

---

## How to Run Locally

### 1. Backend (FastAPI)
```powershell
pip install -r backend/requirements.txt
# Optional: rebuild datasets, models, geospatial GeoJSON, and SQLite DB from scratch
python machine_learning/preprocessing/build_datasets.py
python machine_learning/training/train_and_evaluate.py
python machine_learning/evaluation/generate_geospatial.py
python backend/app/database/db.py

# Start API server (http://127.0.0.1:8000 | Swagger: http://127.0.0.1:8000/docs)
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend (React + Vite)
`frontend/.env` is preconfigured with `VITE_API_URL=http://127.0.0.1:8000`.
```powershell
cd frontend
npm install
npm run dev       # http://localhost:5173
# Production build: npm run build
```

### 3. Run Automated Tests
```powershell
python -m pytest tests/test_pipeline_and_api.py -v
```

## Deploy the Frontend on Vercel

The repository includes [`vercel.json`](vercel.json) for a Vite deployment:

1. Import `AbdullahUmar862/PM_ML` into Vercel.
2. Leave **Root Directory** at the repository root.
3. Vercel will run `npm --prefix frontend install` and `npm --prefix frontend run build`.
4. Set `VITE_API_URL` in Vercel project environment variables to the public HTTPS URL of the FastAPI backend.
5. Redeploy the project.

---

## Documentation Index
1. [PROJECT_REQUIREMENTS.md](docs/PROJECT_REQUIREMENTS.md)
2. [DATA_INVENTORY.md](docs/DATA_INVENTORY.md)
3. [DATA_QUALITY_REPORT.md](docs/DATA_QUALITY_REPORT.md)
4. [DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md)
5. [DATA_PROCESSING_METHODOLOGY.md](docs/DATA_PROCESSING_METHODOLOGY.md)
6. [MODEL_INVENTORY.md](docs/MODEL_INVENTORY.md)
7. [MODEL_EVALUATION_REPORT.md](docs/MODEL_EVALUATION_REPORT.md)
8. [SHAP_EXPLAINABILITY_REPORT.md](docs/SHAP_EXPLAINABILITY_REPORT.md)
9. [CODE_INVENTORY.md](docs/CODE_INVENTORY.md)
10. [MISSING_COMPONENTS_REPORT.md](docs/MISSING_COMPONENTS_REPORT.md)
11. [SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md)
12. [API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md)
13. [HCI_ACCESSIBILITY_REPORT.md](docs/HCI_ACCESSIBILITY_REPORT.md)
14. [TESTING_REPORT.md](docs/TESTING_REPORT.md)

---

## Known Scientific Limitations
1. **Sparse reference stations:** Training data covers only **4 independent urban basins** (Islamabad, Lahore, Karachi, Peshawar) plus 32 Sialkot-area days. Unseen-city R² (`0.397`) and leave-station-out R² (`0.528`) remain below the proposal's aspirational target (`0.65`).
2. **Mixed native resolutions:** Only MODIS MAIAC AOD is natively ~1 km; Sentinel-5P TROPOMI (~5.5×3.5 km) and ERA5 (~9–28 km) are coarser. Resampling does not create new spatial detail.
3. **Out-of-domain elevation/pressure:** High-altitude arid basins (Quetta, Gilgit, Skardu) lie outside the training pressure domain (918–1016 hPa). The API displays explicit DoA warnings and the UI omits unmonitored northern districts rather than fabricating readings.
4. **OSM Roads (`Pakistan_Roads.gpkg`, 450.4 MB):** Preserved in Google Drive; not yet extracted into station-level road density features locally.
5. **Human HCI evaluation:** SUS testing (10–15 participants, target ≥ 70), NVDA/TalkBack testing, and native Urdu review remain manual team tasks.
