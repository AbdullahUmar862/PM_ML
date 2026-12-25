# Code & Application Inventory

Audited existing codebases from Google Drive and the supplied frontend ZIP (`pm25-dashboard-v2-source.zip`).

## 1. Existing ML & Data Scripts (Google Drive)

| File | Location | Purpose | Status / Reuse Decision |
|---|---|---|---|
| `ml_setup.py` | [ml_setup.py](file:///e:/semester%205%20compter%20science/PM_ML/machine_learning/existing_from_drive/ml_setup.py) | Shared feature engineering (`add_features`), MLR/RF/XGBoost model builders, LOCO/forward/naive 10-fold splits, Quetta PurpleAir loader | **Reuse core logic & preserve original.** Extend with LightGBM, FNN, static features, proposal 2019–22/23/24 split, LOSO split, MBE metric. |
| `PM25_Pakistan_Reproducible_Notebook.ipynb` | [PM25_Pakistan_Reproducible_Notebook.ipynb](file:///e:/semester%205%20compter%20science/PM_ML/notebooks/PM25_Pakistan_Reproducible_Notebook.ipynb) | Clean Colab reproduction notebook (load `Master_Clean_v2.csv`, train XGBoost on `log1p(pm25)`, LOCO/FWD/naive CV, SHAP shares, conformal 90% interval `q=0.8351`) | **Preserve original.** Reproduce locally & extend with LightGBM + FNN. |
| `Untitled0.ipynb` | [Untitled0.ipynb](file:///e:/semester%205%20compter%20science/PM_ML/notebooks/Untitled0.ipynb) | Exploratory 69-cell Colab notebook covering GEE exports, OpenAQ API fetching, WorldPop, OSM download, PurpleAir, Optuna XGBoost tuning, pressure anomaly tests | **Preserve original as historical data-collection provenance.** Do NOT re-run GEE/API recollection. |

## 2. Existing Backend Code
- **None found** in Google Drive or the workspace. Expected contract documented in [frontend/README.md](file:///e:/semester%205%20compter%20science/PM_ML/frontend/README.md):
  - `GET /history?days=30` returning `{ dates: [...], series: { [districtId]: [{date, pm25}, ...] } }`
  - Planned `/map` and `/predict` endpoints
  - CORS enabled for frontend origin

## 3. Existing Frontend Code (`pm25-dashboard-v2-source.zip` → `frontend/`)
- **Stack:** React 18.3.1, Vite 5.4.21, Leaflet 1.9.4, Chart.js 4.6.3, lucide-react, topojson-client, world-atlas, axe-core, Fontsource (`Atkinson Hyperlegible Next`, `Noto Nastaliq Urdu`, `OpenDyslexic`).
- **Structure:**
  - `src/App.jsx`: Hash-routed shell (`#/home`, `#/map`, `#/trends`, `#/data`, `#/about`), skip links, focus management, sample banner (`IS_SAMPLE`).
  - `src/settings.jsx`: Persistent `localStorage` accessibility context (`lang`, `scale`, `theme`, `palette`, `dyslexia`, `reduceMotion`, `tableView`, `persona`), ARIA live region.
  - `src/data/aqi.js`: US EPA 24-hour PM2.5 AQI (May 2024 revision) with color-blind-safe viridis-style palette + EPA standard palette + distinct SVG shapes (WCAG 1.4.1).
  - `src/data/api.js`: Currently returns **SAMPLE** data unless `VITE_API_URL` is configured. 20 Pakistan districts defined.
  - `src/i18n/strings.js`: Full bilingual English (`en`) and Urdu (`ur`) strings with `fill()` interpolation.
  - `src/components/`: `Toolbar.jsx` (Alt+Shift+A, TTS, text size 87.5%–200%, themes, switches), `MapView.jsx` (Leaflet + Natural Earth outline + IDW canvas stand-in), `Chart.jsx` (Chart.js wrapper respecting theme/RTL/scale/motion), `Common.jsx` (`Shape`, `CategoryTag`, `Legend`, `DataTable`), `Sky.jsx` (decorative skyline).
  - `src/pages/`: `Home.jsx`, `MapPage.jsx`, `Trends.jsx`, `Data.jsx`, `About.jsx`.
  - `tests/a11y.py`: Automated axe-core Playwright audit script (last documented run: 120 audits, 0 violations).
- **Reuse Decision:** Preserve 100% of the existing frontend design, CSS theme tokens, typography, accessibility toolbar, RTL support, and existing pages. Add `Predict`, `Models`, and `Datasets` pages, upgrade `MapPage`/`Trends`/`Home`/`Data`/`About`, and wire all views to real FastAPI endpoints.
