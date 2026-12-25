# API Documentation

Base URL (local development): `http://127.0.0.1:8000`  
Interactive OpenAPI Docs (Swagger UI): `http://127.0.0.1:8000/docs`

## Endpoints Summary

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | System status, DB counts, loaded ML models, best model, AQI standard |
| `GET` | `/api/stations` | All 11 OpenAQ monitoring stations with valid observation counts & metadata |
| `GET` | `/api/stations/{station_id}` | Station metadata + latest 30 days of observations/estimates |
| `GET` | `/api/pm25` | Paginated daily PM2.5 observations/estimates (filters: `city`, `station_id`, `start_date`, `end_date`, `measured_only`, `limit`, `offset`) |
| `GET` | `/api/pm25/history` | Aggregated trends (`granularity=daily\|monthly\|annual`, `city`, `include_estimates`) |
| `GET` | `/history?days=30` | Legacy frontend-compatible 20-district time series (`source_type` distinguishes measured vs model estimate vs no monitor) |
| `GET` | `/api/features` | Real station-day satellite + meteorological predictor rows (used to auto-fill Predict form) |
| `POST` | `/api/predict` (alias `/predict`) | Live ML prediction with conformal 90% interval, US EPA 2024 AQI, DoA warning, cloud-gap fallback & per-prediction SHAP |
| `GET` | `/api/models` | Available inference models, feature list, conformal interval multiplier, p01–p99 ranges |
| `GET` | `/api/models/performance` | Full evaluation JSON across all 7 models, 6 CV schemes, F20 ablation, and Quetta external validation |
| `GET` | `/api/models/feature-importance` | Global SHAP feature importance (`mean_abs_shap`, `share_pct`, `mean_shap`) |
| `GET` | `/api/explanations` | SHAP methodology + figure endpoints |
| `GET` | `/api/map` (alias `/map`) | GeoJSON `FeatureCollection` for a given `date` (defaults to latest) |
| `GET` | `/api/datasets` | Dataset A/B summary, native source resolutions, US EPA breakpoints |
| `GET` | `/api/data-quality` | Full data quality audit JSON |
| `GET` | `/api/figures/{filename}` | Diagnostic matplotlib / SHAP PNG plots (protected against path traversal) |

## Example: `POST /api/predict`

**Request Body:**
```json
{
  "date": "2024-12-15",
  "AOD_055": 1.15,
  "Aerosol_Index": 1.05,
  "NO2": 0.00028,
  "CO": 0.052,
  "boundary_layer_height": 290,
  "temp_c": 14.5,
  "RH": 61,
  "surface_pressure": 98700,
  "wind_speed": 1.9,
  "wd_sin": 0.25,
  "wd_cos": -0.96,
  "total_precipitation": 0
}
```

Optional overrides:
- `model_name`: `MLR`, `RandomForest`, `XGBoost`, `XGBoost_Tuned`, `LightGBM`, or `FNN_MLP`
- `AOD_055: null`: Automatically routes to `XGBoost_AllDays` cloud-gap fallback model and sets `used_all_days_fallback: true`.

**Response Fields:**
- `predicted_pm25_ugm3`: Raw predicted concentration in µg/m³
- `lower_90_ugm3`, `upper_90_ugm3`: Conformal 90% prediction interval bounds
- `aqi`, `category_id`, `category_label`: US EPA 24-hour PM2.5 AQI (May 2024 revision)
- `averaging_period`, `standard`, `who_24h_ratio`: Explicit reporting metadata
- `out_of_domain`, `out_of_domain_features`, `doa_warning`: Domain-of-applicability check (triggers for high-altitude pressure like Quetta ~830 hPa!)
- `shap_explanation`: Ranked per-feature contributions in `log1p(PM2.5)` space
