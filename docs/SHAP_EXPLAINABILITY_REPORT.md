# SHAP Explainability Report

**Explained Model:** `XGBoost_Tuned` (`n = 4,781`, target = `log1p(PM2.5)`)  
**Method:** Exact `shap.TreeExplainer`  
**Summary Plot:** [shap_summary.png](file:///e:/semester%205%20compter%20science/PM_ML/reports/figures/shap_summary.png)

## Global Feature Attribution

| Rank | Feature | Mean \|SHAP\| (`log1p`) | Share (%) | Mean SHAP (signed) | Physical Interpretation |
|---:|---|---:|---:|---:|---|
| 1 | `doy_cos` | 0.31560 | **30.04%** | +0.00775 | Dominant Pakistan winter smog seasonality (Nov–Jan peaks vs summer lows) |
| 2 | `surface_pressure` | 0.20688 | **19.69%** | -0.00463 | Acts as a combined synoptic-pressure & basin-elevation proxy — also explains out-of-domain failure in high-altitude Quetta! |
| 3 | `total_precipitation` | 0.07818 | 7.44% | +0.00169 | Wet scavenging removes airborne particulates |
| 4 | `boundary_layer_height` | 0.07802 | 7.43% | -0.00934 | Shallow winter BLH traps pollutants near ground level |
| 5 | `AOD_055` | 0.06643 | 6.32% | +0.00392 | Satellite column aerosol optical depth (positive driver of surface PM2.5) |
| 6 | `wind_speed` | 0.05766 | 5.49% | +0.00302 | Horizontal dispersion vs stagnant air episodes |
| 7 | `NO2` | 0.05561 | 5.29% | +0.00569 | Combustion/traffic/industrial emission tracer |
| 8 | `RH` | 0.04411 | 4.20% | -0.00186 | Hygroscopic growth & seasonal humidity modulation |
| 9 | `doy_sin` | 0.03395 | 3.23% | -0.00643 | Secondary seasonal phase encoding |
| 10 | `temp_c` | 0.02497 | 2.38% | -0.00116 | Thermal mixing & winter inversion indicator |
| 11 | `CO` | 0.02462 | 2.34% | -0.00314 | Biomass burning & incomplete combustion tracer |
| 12 | `Aerosol_Index` | 0.02429 | 2.31% | +0.00087 | Absorbing dust/smoke aerosol indicator |
| 13 | `wd_sin` | 0.02070 | 1.97% | +0.00155 | Wind direction east–west transport component |
| 14 | `wd_cos` | 0.01971 | 1.88% | +0.00175 | Wind direction north–south transport component |

## Per-Prediction Explanations in the Application
The FastAPI endpoint `POST /api/predict` runs `shap.TreeExplainer` live on every incoming request, returning ranked `shap_value_log` contributions displayed on the interactive **Predict** page as both a horizontal Chart.js bar chart and an accessible HTML table (WCAG 1.3.1).

## Key Scientific Insight
`surface_pressure` accounts for **19.69%** of total SHAP attribution — nearly 3× higher than `AOD_055` (6.32%). Because Pakistan has only 4 independent plains/foothill training cities, tree models partially use `surface_pressure` to identify *which city* an observation belongs to. This explains both why Leave-One-City-Out R² (0.397) is lower than Temporal Test 2024 R² (0.705) and why out-of-domain high-altitude locations like Quetta exhibit substantial prediction bias.
