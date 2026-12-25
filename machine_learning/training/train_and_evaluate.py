"""
Complete ML Training, Validation, Comparison, and SHAP Explainability Pipeline
for Satellite-Based PM2.5 Air Pollution Estimation for Pakistan.

Reuses existing Drive XGBoost baseline (final_xgb_v1.json, best_xgb_params_v1.json, ml_setup.py)
and completes missing proposal requirements:
  - LightGBM Regressor
  - Feed-Forward Neural Network (PyTorch MLP)
  - Proposal temporal split: Train 2019-2022, Validate 2023, Test 2024
  - Leave-One-Station-Out (location_id) spatial CV
  - Leave-One-City-Out spatial CV (strictest unbiased check)
  - Rolling forward-in-time CV (2022, 2023, 2024)
  - 10-fold random CV (marked as autocorrelated comparison)
  - Full metrics: R2, RMSE, MAE, Mean Bias Error (MBE), Spearman rho
  - External PurpleAir Quetta validation (strictly out of training)
  - Conformal 90% prediction interval coverage
  - SHAP explainability + publication-ready matplotlib figures
  - Deployment-ready model bundles + evaluation_results.json
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

import joblib
import lightgbm as lgb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
import torch
import torch.nn as nn
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
EXISTING = ROOT / "machine_learning" / "existing_from_drive"
EXISTING_MODELS = ROOT / "machine_learning" / "saved_models" / "existing_drive"
SAVED = ROOT / "machine_learning" / "saved_models"
REPORTS = ROOT / "reports" / "model_evaluation"
FIGURES = ROOT / "reports" / "figures"

SEED = 42
np.random.seed(SEED)
torch.manual_seed(SEED)

# Core 14 dynamic features (identical to existing Drive ml_setup.py / final_xgb_v1.json)
F14 = [
    "AOD_055", "Aerosol_Index", "NO2", "CO",
    "boundary_layer_height", "temp_c", "RH", "surface_pressure",
    "wind_speed", "wd_sin", "wd_cos", "total_precipitation",
    "doy_sin", "doy_cos",
]

# Extended feature set (static land/pop + physical interactions + predictor-only lags)
F20 = F14 + [
    "Elevation", "Land_Cover", "worldpop_cell_population",
    "ventilation_index", "AOD_055_lag1", "BLH_lag1",
]

MAIN_CITIES = ["Islamabad", "Lahore", "Karachi", "Peshawar"]

XGB_DEFAULT = dict(
    n_estimators=400, learning_rate=0.05, max_depth=5,
    subsample=0.8, colsample_bytree=0.8, reg_lambda=5,
    random_state=SEED, n_jobs=-1,
)

LGBM_DEFAULT = dict(
    n_estimators=400, learning_rate=0.05, num_leaves=31, max_depth=6,
    min_child_samples=25, subsample=0.8, colsample_bytree=0.8,
    reg_lambda=5.0, random_state=SEED, n_jobs=-1, verbose=-1,
)


class PM25MLP(nn.Module):
    def __init__(self, in_dim: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, 64),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Dropout(0.10),
            nn.Linear(32, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


class TorchMLPWrapper:
    """Scikit-learn compatible wrapper for PyTorch Feed-Forward Neural Network."""

    def __init__(self, epochs: int = 80, batch_size: int = 64, lr: float = 1e-3, seed: int = SEED):
        self.epochs = epochs
        self.batch_size = batch_size
        self.lr = lr
        self.seed = seed
        self.imputer = SimpleImputer(strategy="median")
        self.scaler = StandardScaler()
        self.model: PM25MLP | None = None
        self.in_dim = 0

    def fit(self, X: pd.DataFrame | np.ndarray, y: pd.Series | np.ndarray) -> "TorchMLPWrapper":
        torch.manual_seed(self.seed)
        np.random.seed(self.seed)
        Xn = self.scaler.fit_transform(self.imputer.fit_transform(np.asarray(X, dtype=np.float32)))
        yn = np.asarray(y, dtype=np.float32)
        self.in_dim = Xn.shape[1]

        # Internal 12% chronological/random validation split for early stopping
        rng = np.random.default_rng(self.seed)
        perm = rng.permutation(len(Xn))
        n_val = max(32, int(0.12 * len(Xn)))
        va_idx, tr_idx = perm[:n_val], perm[n_val:]

        X_tr = torch.tensor(Xn[tr_idx], dtype=torch.float32)
        y_tr = torch.tensor(yn[tr_idx], dtype=torch.float32)
        X_va = torch.tensor(Xn[va_idx], dtype=torch.float32)
        y_va = torch.tensor(yn[va_idx], dtype=torch.float32)

        model = PM25MLP(self.in_dim)
        opt = torch.optim.AdamW(model.parameters(), lr=self.lr, weight_decay=1e-3)
        loss_fn = nn.MSELoss()

        best_loss = float("inf")
        best_state = None
        patience = 8
        wait = 0

        for _ in range(self.epochs):
            model.train()
            order = torch.randperm(len(X_tr))
            for i in range(0, len(X_tr), self.batch_size):
                b = order[i : i + self.batch_size]
                opt.zero_grad()
                pred = model(X_tr[b])
                loss = loss_fn(pred, y_tr[b])
                loss.backward()
                opt.step()
            model.eval()
            with torch.no_grad():
                va_loss = float(loss_fn(model(X_va), y_va).item())
            if va_loss < best_loss - 1e-4:
                best_loss = va_loss
                best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}
                wait = 0
            else:
                wait += 1
                if wait >= patience:
                    break

        if best_state is not None:
            model.load_state_dict(best_state)
        self.model = model
        self.model.eval()
        return self

    def predict(self, X: pd.DataFrame | np.ndarray) -> np.ndarray:
        assert self.model is not None
        Xn = self.scaler.transform(self.imputer.transform(np.asarray(X, dtype=np.float32)))
        with torch.no_grad():
            out = self.model(torch.tensor(Xn, dtype=torch.float32)).numpy()
        return out


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mae = float(mean_absolute_error(y_true, y_pred))
    r2 = float(r2_score(y_true, y_pred)) if len(y_true) > 1 and np.var(y_true) > 0 else float("nan")
    bias = float(np.mean(y_pred - y_true))  # MBE = pred - actual
    sp = float(spearmanr(y_true, y_pred).statistic) if len(y_true) > 2 else float("nan")
    return {
        "n": int(len(y_true)),
        "R2": round(r2, 4),
        "RMSE": round(rmse, 2),
        "MAE": round(mae, 2),
        "Bias": round(bias, 2),
        "Spearman": round(sp, 4) if not np.isnan(sp) else None,
    }


def make_model(name: str, xgb_tuned: dict | None = None):
    if name == "MLR":
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LinearRegression())
    if name == "RandomForest":
        return make_pipeline(
            SimpleImputer(strategy="median"),
            RandomForestRegressor(n_estimators=250, min_samples_leaf=5, random_state=SEED, n_jobs=4),
        )
    if name == "XGBoost":
        return XGBRegressor(**XGB_DEFAULT)
    if name == "XGBoost_Tuned":
        params = dict(xgb_tuned or XGB_DEFAULT)
        params.update(random_state=SEED, n_jobs=-1)
        return XGBRegressor(**params)
    if name == "LightGBM":
        return lgb.LGBMRegressor(**LGBM_DEFAULT)
    if name == "FNN_MLP":
        return TorchMLPWrapper(epochs=45, batch_size=128, lr=2e-3, seed=SEED)
    raise ValueError(f"Unknown model: {name}")


def build_splits(df: pd.DataFrame) -> dict[str, list[tuple[str, np.ndarray, np.ndarray]]]:
    idx = np.arange(len(df))
    city = df["city"].values
    loc = df["location_id"].values
    yr = df["year"].values

    loco = [(c, idx[city != c], idx[city == c]) for c in MAIN_CITIES if (city == c).sum() > 0]
    loso = [(str(l), idx[loc != l], idx[loc == l]) for l in sorted(df["location_id"].unique()) if (loc == l).sum() >= 20]
    fwd = [(f"test_{ty}", idx[yr < ty], idx[(yr == ty) & np.isin(city, MAIN_CITIES)]) for ty in (2022, 2023, 2024)]
    rand10 = [(f"fold_{i+1}", a, b) for i, (a, b) in enumerate(KFold(10, shuffle=True, random_state=SEED).split(idx))]

    # Exact proposal split: Train 2019-2022, Val 2023, Test 2024
    tr_19_22 = idx[yr <= 2022]
    va_2023 = idx[(yr == 2023) & np.isin(city, MAIN_CITIES)]
    te_2024 = idx[(yr == 2024) & np.isin(city, MAIN_CITIES)]

    return {
        "LOCO_Spatial": loco,
        "LOSO_Spatial": loso,
        "Forward_Time": fwd,
        "Random_10Fold": rand10,
        "Proposal_Val2023": [("val_2023", tr_19_22, va_2023)],
        "Proposal_Test2024": [("test_2024", idx[yr <= 2023], te_2024)],
    }


def evaluate_model(df: pd.DataFrame, cols: list[str], model_name: str, splits: list, xgb_tuned: dict | None = None):
    yl = np.log1p(df["pm25"].clip(lower=0.0)).values
    y_raw = df["pm25"].values
    oof_pred = np.full(len(df), np.nan)
    ys, ps, folds = [], [], []

    for fname, tr, te in splits:
        if len(tr) == 0 or len(te) == 0:
            continue
        if model_name == "Monthly_Mean":
            mm = df.iloc[tr].groupby("month")["pm25"].mean()
            p = df.iloc[te]["month"].map(mm).fillna(df.iloc[tr]["pm25"].mean()).values
        else:
            mdl = make_model(model_name, xgb_tuned=xgb_tuned)
            mdl.fit(df.iloc[tr][cols], yl[tr])
            p = np.expm1(np.clip(mdl.predict(df.iloc[te][cols]), -10, 10))
        p = np.clip(p, 0.0, None)
        oof_pred[te] = p
        yt = y_raw[te]
        m = compute_metrics(yt, p)
        m["fold"] = fname
        folds.append(m)
        ys.append(yt)
        ps.append(p)

    overall = compute_metrics(np.concatenate(ys), np.concatenate(ps))
    overall["R2_fold_mean"] = round(float(np.nanmean([f["R2"] for f in folds])), 4)
    return overall, folds, oof_pred


def plot_model_comparison(results_f14: dict, path: Path) -> None:
    models = ["Monthly_Mean", "MLR", "RandomForest", "XGBoost", "LightGBM", "FNN_MLP"]
    labels = ["Monthly\nMean", "MLR", "Random\nForest", "XGBoost", "LightGBM", "FNN\n(MLP)"]
    schemes = [
        ("LOCO_Spatial", "Leave-One-City-Out\n(Strict Spatial)", "#2a788e"),
        ("LOSO_Spatial", "Leave-One-Station-Out\n(Proposal Spatial)", "#22a884"),
        ("Proposal_Test2024", "Temporal Test 2024\n(2019–23 Train)", "#414487"),
        ("Random_10Fold", "10-Fold Random\n(Autocorrelated)", "#b8a035"),
    ]
    x = np.arange(len(models))
    width = 0.2
    fig, ax = plt.subplots(figsize=(11, 5.4), dpi=150)
    for i, (sk, sl, color) in enumerate(schemes):
        vals = [max(-0.5, results_f14[m][sk]["R2"]) for m in models]
        bars = ax.bar(x + (i - 1.5) * width, vals, width, label=sl, color=color, edgecolor="#111", linewidth=0.5)
        for b, v_raw in zip(bars, [results_f14[m][sk]["R2"] for m in models]):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.015, f"{v_raw:.2f}",
                    ha="center", va="bottom", fontsize=7, rotation=0)
    ax.axhline(0.65, color="#414487", linestyle="--", linewidth=1, alpha=0.65, label="Proposal Spatial Target (0.65)")
    ax.axhline(0.80, color="#b83227", linestyle=":", linewidth=1.2, alpha=0.75, label="Proposal Random Target (0.80)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("R² Score (clipped at -0.5 for display)")
    ax.set_ylim(-0.55, 1.0)
    ax.set_title("Model Performance Comparison Across Validation Schemes (n=4,781, 14 Features)")
    ax.legend(ncol=3, fontsize=7.5, loc="lower center", bbox_to_anchor=(0.5, -0.25))
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_actual_vs_pred(y_true: np.ndarray, y_pred: np.ndarray, title: str, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 5.8), dpi=150)
    mask = ~np.isnan(y_pred)
    yt, yp = y_true[mask], y_pred[mask]
    m = compute_metrics(yt, yp)
    ax.scatter(yt, yp, s=10, alpha=0.35, color="#2a788e", edgecolors="none")
    lim = float(max(np.percentile(yt, 99.5), np.percentile(yp, 99.5), 250))
    ax.plot([0, lim], [0, lim], "r--", linewidth=1.5, label="1:1 line")
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    ax.set_xlabel("Actual Measured PM2.5 (µg/m³)")
    ax.set_ylabel("Predicted PM2.5 (µg/m³)")
    ax.set_title(f"{title}\nR²={m['R2']:.3f} | RMSE={m['RMSE']:.1f} | MAE={m['MAE']:.1f} | Bias={m['Bias']:+.1f} µg/m³")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_residuals(y_true: np.ndarray, y_pred: np.ndarray, title: str, path: Path) -> None:
    mask = ~np.isnan(y_pred)
    res = y_pred[mask] - y_true[mask]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.4), dpi=150)
    axes[0].scatter(y_true[mask], res, s=9, alpha=0.3, color="#414487")
    axes[0].axhline(0, color="red", linestyle="--", linewidth=1.2)
    axes[0].set_xlabel("Actual PM2.5 (µg/m³)")
    axes[0].set_ylabel("Residual (Pred − Actual, µg/m³)")
    axes[0].set_title(f"{title}: Residuals vs Actual")
    axes[0].grid(alpha=0.25)

    clipped = np.clip(res, -250, 250)
    axes[1].hist(clipped, bins=50, color="#22a884", edgecolor="#111", linewidth=0.4, alpha=0.85)
    axes[1].axvline(0, color="red", linestyle="--", linewidth=1.2)
    axes[1].axvline(float(np.mean(res)), color="black", linestyle=":", linewidth=1.2, label=f"Mean Bias: {np.mean(res):+.1f}")
    axes[1].set_xlabel("Residual (Pred − Actual, clipped ±250 µg/m³)")
    axes[1].set_ylabel("Count")
    axes[1].set_title("Residual Distribution")
    axes[1].legend()
    axes[1].grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_loco_by_city(folds_by_model: dict, path: Path) -> None:
    cities = MAIN_CITIES
    models = ["MLR", "RandomForest", "XGBoost", "LightGBM", "FNN_MLP"]
    colors = ["#94a3b8", "#7ad151", "#2a788e", "#22a884", "#414487"]
    x = np.arange(len(cities))
    w = 0.16
    fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=150)
    for i, (m, c) in enumerate(zip(models, colors)):
        fmap = {f["fold"]: f["R2"] for f in folds_by_model[m]}
        vals = [max(-0.8, fmap.get(city, 0)) for city in cities]
        ax.bar(x + (i - 2) * w, vals, w, label=m, color=c, edgecolor="#111", linewidth=0.4)
    ax.axhline(0, color="#111", linewidth=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels(cities)
    ax.set_ylabel("Unseen-City R² (clipped at -0.8)")
    ax.set_title("Leave-One-City-Out Spatial CV R² by Held-Out City")
    ax.legend(ncol=5, fontsize=8, loc="lower center", bbox_to_anchor=(0.5, -0.22))
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    SAVED.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)

    # 1. Load clean Dataset B
    ds_b = pd.read_parquet(PROCESSED / "Pakistan_PM25_Training_Dataset.parquet")
    df_all_valid = ds_b[~ds_b["is_suspect_pm25"]].copy().reset_index(drop=True)
    df_aod = df_all_valid[df_all_valid["AOD_055"].notna()].copy().reset_index(drop=True)
    print(f"Loaded Dataset B: {len(ds_b)} total, {len(df_all_valid)} clean valid PM2.5, {len(df_aod)} clean w/ AOD_055", flush=True)

    xgb_tuned = json.loads((EXISTING / "best_xgb_params_v1.json").read_text(encoding="utf-8"))

    # 2. Verify existing Drive XGBoost model loads cleanly
    existing_xgb = XGBRegressor()
    existing_xgb.load_model(str(EXISTING_MODELS / "final_xgb_v1.json"))
    ex_pred = np.clip(np.expm1(existing_xgb.predict(df_aod[F14])), 0, None)
    existing_check = compute_metrics(df_aod["pm25"].values, ex_pred)
    print(f"Verified existing Drive final_xgb_v1.json (in-sample check): {existing_check}")

    # 3. Primary Evaluation Suite: F14 on AOD-present rows (n=4,781 — exact match to Drive baseline)
    splits_aod = build_splits(df_aod)
    model_names = ["Monthly_Mean", "MLR", "RandomForest", "XGBoost", "XGBoost_Tuned", "LightGBM", "FNN_MLP"]
    results_f14 = {}
    folds_loco = {}
    oof_loco = {}
    oof_test2024 = {}

    for mname in model_names:
        results_f14[mname] = {}
        for sname, sp in splits_aod.items():
            overall, folds, oof = evaluate_model(df_aod, F14, mname, sp, xgb_tuned=xgb_tuned)
            results_f14[mname][sname] = overall
            if sname == "LOCO_Spatial":
                folds_loco[mname] = folds
                oof_loco[mname] = oof
            if sname == "Proposal_Test2024":
                oof_test2024[mname] = oof
        loco = results_f14[mname]["LOCO_Spatial"]
        loso = results_f14[mname]["LOSO_Spatial"]
        t24 = results_f14[mname]["Proposal_Test2024"]
        r10 = results_f14[mname]["Random_10Fold"]
        print(f"  [F14 n={len(df_aod)}] {mname:14s} | LOCO R2={loco['R2']:+.3f} RMSE={loco['RMSE']:5.1f} | "
              f"LOSO R2={loso['R2']:+.3f} | Test24 R2={t24['R2']:+.3f} | Rand10 R2={r10['R2']:+.3f}", flush=True)

    # 4. Extended Evaluation Suite: ALL clean valid PM2.5 rows (n=8,307) with F14 + F20 (ablation check)
    splits_all = build_splits(df_all_valid)
    results_all_f20 = {}
    for mname in ["XGBoost", "LightGBM", "RandomForest", "FNN_MLP"]:
        results_all_f20[mname] = {}
        for sname in ["LOCO_Spatial", "LOSO_Spatial", "Proposal_Val2023", "Proposal_Test2024", "Random_10Fold"]:
            overall, _, _ = evaluate_model(df_all_valid, F20, mname, splits_all[sname], xgb_tuned=xgb_tuned)
            results_all_f20[mname][sname] = overall
        loco = results_all_f20[mname]["LOCO_Spatial"]
        t24 = results_all_f20[mname]["Proposal_Test2024"]
        r10 = results_all_f20[mname]["Random_10Fold"]
        print(f"  [F20 n={len(df_all_valid)}] {mname:14s} | LOCO R2={loco['R2']:+.3f} RMSE={loco['RMSE']:5.1f} | "
              f"Test24 R2={t24['R2']:+.3f} | Rand10 R2={r10['R2']:+.3f}", flush=True)

    # 5. Select best model based on strict Leave-One-City-Out Spatial CV R2 (tie-break RMSE)
    candidates = ["MLR", "RandomForest", "XGBoost", "XGBoost_Tuned", "LightGBM", "FNN_MLP"]
    best_name = max(candidates, key=lambda m: (results_f14[m]["LOCO_Spatial"]["R2"], -results_f14[m]["LOCO_Spatial"]["RMSE"]))
    print(f"\nBest model by Leave-One-City-Out Spatial CV: {best_name} (R2={results_f14[best_name]['LOCO_Spatial']['R2']:.4f})")

    # 6. Train final deployable models on full clean F14 dataset (log1p target)
    ylog = np.log1p(df_aod["pm25"].clip(lower=0.0)).values
    final_models = {}
    for mname in candidates:
        mdl = make_model(mname, xgb_tuned=xgb_tuned)
        mdl.fit(df_aod[F14], ylog)
        final_models[mname] = mdl

    # Compute conformal 90% interval half-width in log1p space from LOCO residuals of best model
    mask_city = df_aod["city"].isin(MAIN_CITIES).values & ~np.isnan(oof_loco[best_name])
    abs_log_err = np.abs(np.log1p(df_aod.loc[mask_city, "pm25"].values) - np.log1p(oof_loco[best_name][mask_city]))
    q90 = float(np.quantile(abs_log_err, 0.90))
    cov_by_city = {}
    for c in MAIN_CITIES:
        mc = (df_aod["city"].values == c) & ~np.isnan(oof_loco[best_name])
        lo = np.log1p(oof_loco[best_name][mc]) - q90
        hi = np.log1p(oof_loco[best_name][mc]) + q90
        actual = np.log1p(df_aod.loc[mc, "pm25"].values)
        cov_by_city[c] = round(float(np.mean((actual >= lo) & (actual <= hi))), 3)

    # Feature training range (p01-p99) for Domain-of-Applicability (DoA) check
    p01_p99 = {
        f: [round(float(df_aod[f].quantile(0.01)), 6), round(float(df_aod[f].quantile(0.99)), 6)]
        for f in F14
    }

    # 7. Save all models & unified deployment bundle
    joblib.dump(final_models["MLR"], SAVED / "mlr_model.joblib")
    joblib.dump(final_models["RandomForest"], SAVED / "rf_model.joblib")
    joblib.dump(final_models["XGBoost"], SAVED / "xgb_model.joblib")
    joblib.dump(final_models["XGBoost_Tuned"], SAVED / "xgb_tuned_model.joblib")
    joblib.dump(final_models["LightGBM"], SAVED / "lgbm_model.joblib")
    torch.save({
        "state_dict": final_models["FNN_MLP"].model.state_dict(),
        "in_dim": final_models["FNN_MLP"].in_dim,
        "imputer": final_models["FNN_MLP"].imputer,
        "scaler": final_models["FNN_MLP"].scaler,
    }, SAVED / "fnn_mlp.pt")

    # Save native XGBoost JSON too
    final_models["XGBoost"].save_model(str(SAVED / "xgb_model.json"))
    # Save best model bundle (for FastAPI inference)
    best_bundle = {
        "model_name": best_name,
        "model_version": "2.0.0",
        "features": F14,
        "target_transform": "log1p",
        "n_train": int(len(df_aod)),
        "train_cities": MAIN_CITIES + ["Sialkot_area"],
        "interval_half_width_log": round(q90, 4),
        "interval_coverage_by_city": cov_by_city,
        "train_range_p01_p99": p01_p99,
        "metrics_loco": results_f14[best_name]["LOCO_Spatial"],
        "metrics_loso": results_f14[best_name]["LOSO_Spatial"],
        "metrics_test_2024": results_f14[best_name]["Proposal_Test2024"],
        "metrics_random_10fold": results_f14[best_name]["Random_10Fold"],
        "model": final_models[best_name],
    }
    joblib.dump(best_bundle, SAVED / "best_model_bundle.joblib")

    # Also save an all-days LightGBM/XGBoost model (handles missing AOD natively!) for satellite-gap days
    all_days_xgb = XGBRegressor(**XGB_DEFAULT)
    all_days_xgb.fit(df_all_valid[F14], np.log1p(df_all_valid["pm25"].clip(lower=0.0)).values)
    joblib.dump({
        "model_name": "XGBoost_AllDays",
        "features": F14,
        "n_train": int(len(df_all_valid)),
        "target_transform": "log1p",
        "model": all_days_xgb,
    }, SAVED / "xgb_alldays_bundle.joblib")

    # 8. External validation on PurpleAir Quetta (EPA Barkjohn humidity-corrected, out-of-domain high altitude!)
    ds_q = pd.read_csv(PROCESSED / "PurpleAir_Quetta_Validation.csv")
    quetta_eval = {}
    for mname in candidates:
        qp = np.clip(np.expm1(final_models[mname].predict(ds_q[F14])), 0.0, None)
        quetta_eval[mname] = compute_metrics(ds_q["pa_pm25_corrected"].values, qp)
    print(f"Quetta PurpleAir external check ({best_name}): {quetta_eval[best_name]}")

    # 9. SHAP Explainability (on best tree model + XGBoost for direct TreeExplainer compatibility)
    tree_name = best_name if best_name in ("XGBoost", "XGBoost_Tuned", "LightGBM", "RandomForest") else "XGBoost"
    tree_model = final_models[tree_name]
    explainer = shap.TreeExplainer(tree_model)
    X_sample = df_aod[F14]
    sv = explainer.shap_values(X_sample)
    mean_abs = np.abs(sv).mean(axis=0)
    total_abs = float(mean_abs.sum())
    shap_summary = sorted(
        [
            {
                "feature": f,
                "mean_abs_shap": round(float(mean_abs[i]), 5),
                "share_pct": round(100.0 * float(mean_abs[i]) / total_abs, 2),
                "mean_shap": round(float(sv[:, i].mean()), 5),
            }
            for i, f in enumerate(F14)
        ],
        key=lambda x: -x["mean_abs_shap"],
    )
    # Save SHAP beeswarm summary plot
    plt.figure(figsize=(8.8, 5.8), dpi=150)
    shap.summary_plot(sv, X_sample, show=False, max_display=14)
    plt.title(f"SHAP Summary Plot ({tree_name}, n={len(X_sample)}, log1p PM2.5)")
    plt.tight_layout()
    plt.savefig(FIGURES / "shap_summary.png", bbox_inches="tight")
    plt.close()

    # 10. Generate diagnostic figures
    plot_model_comparison(results_f14, FIGURES / "model_comparison.png")
    plot_actual_vs_pred(df_aod["pm25"].values, oof_loco[best_name],
                        f"{best_name} — Leave-One-City-Out Spatial CV", FIGURES / "actual_vs_predicted_loco.png")
    plot_actual_vs_pred(df_aod["pm25"].values, oof_test2024[best_name],
                        f"{best_name} — Independent Temporal Test 2024", FIGURES / "actual_vs_predicted_test2024.png")
    plot_residuals(df_aod["pm25"].values, oof_loco[best_name], f"{best_name} LOCO", FIGURES / "residuals_loco.png")
    plot_loco_by_city(folds_loco, FIGURES / "loco_by_city.png")

    # Quetta plot
    qp_best = np.clip(np.expm1(final_models[best_name].predict(ds_q[F14])), 0.0, None)
    fig, ax = plt.subplots(figsize=(10, 4), dpi=150)
    qdt = pd.to_datetime(ds_q["date"])
    ax.plot(qdt, ds_q["pa_pm25_corrected"], label="PurpleAir Quetta (EPA corrected)", color="#14202b", linewidth=1, alpha=0.8)
    ax.plot(qdt, qp_best, label=f"{best_name} prediction (out-of-domain!)", color="#d65a31", linewidth=1, alpha=0.75)
    ax.set_ylabel("PM2.5 (µg/m³)")
    ax.set_title(f"External Validation: Quetta PurpleAir (n={len(ds_q)}) — Out-of-Domain Altitude/Pressure Warning")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIGURES / "quetta_validation.png", bbox_inches="tight")
    plt.close(fig)

    # Save sample scatter points (actual vs predicted) for interactive frontend charts (max 400 evenly spaced)
    valid_idx = np.where(~np.isnan(oof_loco[best_name]))[0]
    step = max(1, len(valid_idx) // 350)
    scatter_sample = [
        {
            "date": str(df_aod.iloc[i]["date"]),
            "city": str(df_aod.iloc[i]["city"]),
            "actual": round(float(df_aod.iloc[i]["pm25"]), 1),
            "predicted": round(float(oof_loco[best_name][i]), 1),
            "residual": round(float(oof_loco[best_name][i] - df_aod.iloc[i]["pm25"]), 1),
        }
        for i in valid_idx[::step]
    ]

    # 11. Save full JSON report consumed by FastAPI backend & React Models page
    payload = {
        "best_model": best_name,
        "shap_model": tree_name,
        "model_version": "2.0.0",
        "features_f14": F14,
        "features_f20": F20,
        "n_train_aod": int(len(df_aod)),
        "n_train_all_valid": int(len(df_all_valid)),
        "existing_drive_xgb_check_insample": existing_check,
        "conformal_90_interval": {
            "half_width_log": round(q90, 4),
            "multiplier": round(float(np.exp(q90)), 3),
            "coverage_by_city": cov_by_city,
        },
        "train_range_p01_p99": p01_p99,
        "proposal_targets": {
            "random_10fold_r2": 0.80,
            "spatial_cv_r2": 0.65,
        },
        "results_f14": results_f14,
        "results_all_days_f20": results_all_f20,
        "loco_folds_by_model": folds_loco,
        "quetta_external_validation": quetta_eval,
        "shap_global": shap_summary,
        "scatter_loco_sample": scatter_sample,
        "expected_value_log": round(float(np.atleast_1d(explainer.expected_value)[0]), 5),
    }
    (REPORTS / "evaluation_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    # Save compact CSV summary table
    csv_rows = []
    for m in model_names:
        csv_rows.append({
            "model": m,
            "LOCO_R2": results_f14[m]["LOCO_Spatial"]["R2"],
            "LOCO_RMSE": results_f14[m]["LOCO_Spatial"]["RMSE"],
            "LOCO_MAE": results_f14[m]["LOCO_Spatial"]["MAE"],
            "LOCO_Bias": results_f14[m]["LOCO_Spatial"]["Bias"],
            "LOSO_R2": results_f14[m]["LOSO_Spatial"]["R2"],
            "LOSO_RMSE": results_f14[m]["LOSO_Spatial"]["RMSE"],
            "Val2023_R2": results_f14[m]["Proposal_Val2023"]["R2"],
            "Test2024_R2": results_f14[m]["Proposal_Test2024"]["R2"],
            "Test2024_RMSE": results_f14[m]["Proposal_Test2024"]["RMSE"],
            "FWD_R2": results_f14[m]["Forward_Time"]["R2"],
            "Rand10_R2": results_f14[m]["Random_10Fold"]["R2"],
            "Rand10_RMSE": results_f14[m]["Random_10Fold"]["RMSE"],
            "Quetta_RMSE": quetta_eval[m]["RMSE"] if m in quetta_eval else None,
            "Quetta_Spearman": quetta_eval[m]["Spearman"] if m in quetta_eval else None,
        })
    pd.DataFrame(csv_rows).to_csv(REPORTS / "model_comparison_f14.csv", index=False)
    print(f"\nSaved all models, SHAP artifacts, figures, and evaluation_results.json to {REPORTS}")


if __name__ == "__main__":
    main()
