# Model Evaluation Report

**Primary Dataset:** `Pakistan_PM25_Training_Dataset.parquet` (`n = 4,781` clean rows with non-null `AOD_055`, 14 dynamic features; 3 suspect Peshawar rows excluded).  
**Target Transformation:** `log1p(pm25)` → `expm1` inverse transform (predictions clipped ≥ 0 µg/m³).  
**Best Model Selected (strictest spatial criterion — Leave-One-City-Out CV):** **`XGBoost_Tuned`** (`R² = 0.3971`, `RMSE = 55.46 µg/m³`, `MAE = 36.09 µg/m³`, `Bias = -4.39 µg/m³`).

---

## 1. Primary 14-Feature Model Comparison (`n = 4,781`)

| Model | LOCO R² (Strict Spatial) | LOCO RMSE | LOCO MAE | LOCO Bias | LOSO R² (Proposal Spatial) | Val 2023 R² | Test 2024 R² | Test 2024 RMSE | Rolling FWD R² | Random 10-Fold R²* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Monthly Mean (Baseline) | 0.068 | 68.95 | 47.41 | +0.89 | 0.163 | 0.359 | 0.314 | 66.13 | 0.279 | 0.305 |
| MLR | -0.085 | 74.40 | 53.87 | +12.40 | 0.369 | 0.566 | 0.544 | 53.91 | 0.494 | 0.520 |
| Random Forest | 0.209 | 63.53 | 42.59 | -1.30 | 0.492 | 0.796 | 0.713 | 42.76 | 0.666 | 0.729 |
| XGBoost (default) | 0.384 | 56.08 | 36.50 | -5.47 | 0.524 | 0.797 | 0.709 | 43.09 | 0.664 | 0.723 |
| **XGBoost_Tuned** ★ | **0.397** | **55.46** | **36.09** | **-4.39** | **0.528** | **0.797** | **0.705** | **43.36** | **0.658** | **0.726** |
| LightGBM | 0.359 | 57.18 | 37.55 | -4.10 | 0.524 | 0.786 | **0.717** | **42.51** | 0.664 | 0.728 |
| FNN (PyTorch MLP) | -0.972 | 100.29 | 67.84 | +30.21 | 0.413 | 0.628 | -0.149 | 85.59 | 0.127 | 0.576 |

*\*Random 10-fold CV shares stations and adjacent dates across train/test folds and therefore overstates unseen-location generalization.*

### Comparison Against Approved Proposal Targets
| Proposal Check | Target | Best Achieved | Status |
|---|---|---|---|
| 10-fold random CV R² | ≥ 0.80 | 0.729 (RF) / 0.758 (LightGBM, F20 `n=8,307`) | **Below target** (honestly reported) |
| Leave-station-out spatial CV R² | ≥ 0.65 | 0.529 (`XGBoost_Tuned`) | **Below target** (honestly reported) |
| Leave-city-out spatial CV R² (stricter) | — | 0.397 (`XGBoost_Tuned`) | Key honest limitation |
| Temporal Validation 2023 R² | — | **0.797** (`XGBoost_Tuned`) | Strong temporal skill |
| Independent Temporal Test 2024 R² | — | **0.717** (`LightGBM`) / **0.705** (`XGBoost_Tuned`) | Strong temporal skill |

---

## 2. Extended Ablation Suite (`F20`, All Clean Valid PM2.5 Rows including Cloud-Gap Days, `n = 8,307`)
Adding `Elevation`, `Land_Cover`, `worldpop_cell_population`, `ventilation_index`, `AOD_055_lag1`, and `BLH_lag1` with native NaN handling for cloud-covered days:

| Model | LOCO R² | LOCO RMSE | Test 2024 R² | Random 10-Fold R² |
|---|---:|---:|---:|---:|
| LightGBM | **0.377** | **56.3** | **0.745** | **0.758** |
| XGBoost | 0.357 | 57.2 | 0.736 | 0.755 |
| Random Forest | 0.290 | 60.1 | 0.720 | 0.755 |
| FNN (PyTorch MLP) | -3.682 | 154.3 | 0.206 | 0.628 |

*Finding:* Including cloud-gap days boosts temporal 2024 and random 10-fold accuracy (~+0.03 R²), while Leave-One-City-Out R² does **not** improve because static city-level covariates (`Elevation`, `worldpop`) let trees memorize the 4 training cities rather than generalize across new ones.

---

## 3. Leave-One-City-Out Breakdown (`XGBoost_Tuned`)

| Held-Out City | n | R² | RMSE (µg/m³) | MAE (µg/m³) | Bias (µg/m³) | Spearman ρ |
|---|---:|---:|---:|---:|---:|---:|
| Peshawar | 1,239 | **+0.454** | 44.41 | 29.29 | -21.84 | 0.770 |
| Islamabad | 1,506 | +0.370 | **29.94** | **22.89** | +19.62 | **0.819** |
| Lahore | 1,180 | +0.328 | 78.77 | 54.30 | -46.35 | 0.791 |
| Karachi | 832 | **-0.763** | 64.99 | 44.30 | +37.65 | 0.639 |

*Key insight:* Rank correlation (`Spearman ρ` = 0.64–0.82) is solid across every city, meaning the model captures *day-to-day temporal variations* well, while level bias occurs when extrapolating between coastal Karachi, clean Islamabad, and heavily polluted Lahore with only 3 training cities per fold.

---

## 4. Conformal 90% Prediction Interval
- Half-width in `log1p` space: **`0.8585`** (multiplicative interval **`×/÷ 2.36`**)
- Empirical unseen-city coverage:
  - Islamabad: **94.0%**
  - Lahore: **87.5%**
  - Karachi: **76.7%**
  - Peshawar: **96.4%**

---

## 5. External Validation: PurpleAir Quetta (EPA Barkjohn Humidity-Corrected, `n = 987`)
Strictly excluded from training. Surface pressure (~830 hPa at ~1,680 m) lies well outside the plains training domain (918–1016 hPa).

| Model | R² | RMSE (µg/m³) | MAE (µg/m³) | Bias (µg/m³) | Spearman ρ |
|---|---:|---:|---:|---:|---:|
| MLR | -0.432 | 24.18 | 15.61 | +8.06 | 0.248 |
| LightGBM | -2.454 | 37.54 | 26.67 | +21.88 | 0.132 |
| XGBoost_Tuned | -3.586 | 43.26 | 30.36 | +26.70 | 0.159 |
| XGBoost | -3.790 | 44.21 | 31.63 | +27.50 | 0.128 |
| Random Forest | -3.919 | 44.81 | 33.13 | +29.70 | 0.181 |
| FNN_MLP | -10.068 | 67.21 | 50.64 | +47.59 | 0.212 |

*Takeaway:* All models exhibit poor daily skill and positive bias in high-altitude Quetta, reinforcing why our API & frontend enforce **Domain-of-Applicability warnings** when surface pressure exits 918–1016 hPa.

## 6. Generated Figures
- [model_comparison.png](file:///e:/semester%205%20compter%20science/PM_ML/reports/figures/model_comparison.png)
- [actual_vs_predicted_loco.png](file:///e:/semester%205%20compter%20science/PM_ML/reports/figures/actual_vs_predicted_loco.png)
- [actual_vs_predicted_test2024.png](file:///e:/semester%205%20compter%20science/PM_ML/reports/figures/actual_vs_predicted_test2024.png)
- [residuals_loco.png](file:///e:/semester%205%20compter%20science/PM_ML/reports/figures/residuals_loco.png)
- [loco_by_city.png](file:///e:/semester%205%20compter%20science/PM_ML/reports/figures/loco_by_city.png)
- [quetta_validation.png](file:///e:/semester%205%20compter%20science/PM_ML/reports/figures/quetta_validation.png)
