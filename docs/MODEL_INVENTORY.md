# Model Inventory & Baseline Audit

## 1. Existing Saved Models (Google Drive)

| Artifact | Path | Model Type | Dataset | Features | Target Transform | Status |
|---|---|---|---|---|---|---|
| `final_xgb_v1.json` | [final_xgb_v1.json](file:///e:/semester%205%20compter%20science/PM_ML/machine_learning/saved_models/existing_drive/final_xgb_v1.json) | XGBoost Regressor (`n_estimators=400, lr=0.05, max_depth=5, subsample=0.8, colsample_bytree=0.8, reg_lambda=5`) | `Master_Clean_v2.csv` (`n=4,781`, valid PM2.5 + AOD, 3 suspect Peshawar days removed) | 14 features (no NDVI) | `log1p(pm25)` → `expm1` | Preserved; to be verified with XGBoost loader |
| `final_xgb_rebuilt.json` | [final_xgb_rebuilt.json](file:///e:/semester%205%20compter%20science/PM_ML/machine_learning/saved_models/existing_drive/final_xgb_rebuilt.json) | XGBoost Regressor (same architecture, rebuilt in reproducible notebook) | `Master_Clean_v2.csv` (`n=4,781`) | 14 features (no NDVI) | `log1p(pm25)` → `expm1` | Preserved |
| `final_model_meta_v1.json` | [final_model_meta_v1.json](file:///e:/semester%205%20compter%20science/PM_ML/machine_learning/existing_from_drive/final_model_meta_v1.json) | Metadata (features, `p01`–`p99` training range, conformal 90% half-width `0.8351` in log space) | — | 14 features | `log1p` | Reused for DoA & uncertainty checks |
| `best_xgb_params_v1.json` | [best_xgb_params_v1.json](file:///e:/semester%205%20compter%20science/PM_ML/machine_learning/existing_from_drive/best_xgb_params_v1.json) | Optuna-tuned XGBoost hyperparameters | — | 14 features | `log1p` | Available for tuned comparison |

## 2. Existing Recorded Metrics (`results_table.csv` — Verified from Drive)

| Model | Leave-One-City-Out RMSE | LOCO MAE | LOCO R² | LOCO Bias | Forward-in-Time RMSE | FWD MAE | FWD R² | FWD Bias | Random 10-Fold R² (leaky) |
|---|---|---|---|---|---|---|---|---|---|
| Monthly mean | 69.0 | 47.4 | 0.07 | 0.9 | 62.6 | 40.1 | 0.28 | 0.0 | — |
| MLR | 74.4 | 53.9 | -0.08 | 12.4 | 52.5 | 29.7 | 0.49 | -7.3 | — |
| Random Forest | 63.8 | 42.8 | 0.20 | -1.0 | 42.7 | 23.3 | 0.66 | -4.5 | — |
| XGBoost | 55.0 | 35.8 | 0.41 | -5.3 | 42.9 | 23.5 | 0.66 | -3.1 | 0.73 (RMSE 37.7) |

## 3. Existing Pressure / Domain-of-Applicability Test (`pressure_test_v1.csv`)
| Variant | City R² | City RMSE | Year R² | Year RMSE | Quetta RMSE | Quetta Bias | Quetta Spearman |
|---|---|---|---|---|---|---|---|
| V0 current features | 0.41 | 55.0 | 0.66 | 42.9 | 47.8 | 11.2 | 0.13 |
| V1 pressure anomaly | 0.19 | 64.1 | 0.64 | 44.3 | 61.7 | 33.9 | 0.21 |
| V2 no pressure | 0.22 | 63.3 | 0.63 | 44.8 | 59.4 | 32.0 | 0.21 |

## 4. Missing Models (Required by Proposal)
- **LightGBM Regressor** — not yet trained or saved.
- **Feed-Forward Neural Network (PyTorch MLP)** — not yet trained or saved.
- **Unified joblib-serializable deployment bundle** — preprocessing pipeline + feature order + model version + evaluation metadata + SHAP explainer metadata.
- **Proposal-exact validation splits** — train 2019–2022 / validate 2023 / test 2024 **and** leave-station-out (`location_id`) spatial CV (alongside existing leave-city-out CV).
- **Full evaluation figures** — model comparison bar charts, actual vs predicted scatter plots, residual plots, feature importance, SHAP summary beeswarm, and Quetta external validation plots.
