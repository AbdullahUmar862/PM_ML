import pandas as pd, numpy as np, os, warnings, json
warnings.filterwarnings("ignore")
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import KFold
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from xgboost import XGBRegressor

P = "/content/drive/MyDrive/Pakistan_PM25_Project"

# ---- Training data ----
M = pd.read_csv(f"{P}/MASTER_DATA/Master_Clean_v2.csv")
M["date"] = pd.to_datetime(M["date"])
city_map = {"Islamabad": "Islamabad", "US Diplomatic Post: Islamabad": "Islamabad", "Lahore": "Lahore",
            "US Diplomatic Post: Lahore": "Lahore", "Karachi": "Karachi", "Karachi, Pakistan": "Karachi",
            "Soomra Society, Scheme 33, Karachi": "Karachi", "Peshawar": "Peshawar", "Farhan Shah Labs": "Sialkot_area"}
M["city"] = M["station_name"].map(city_map)

def add_features(df):
    t = df["temperature_2m"] - 273.15; td = df["dewpoint_temperature_2m"] - 273.15
    df["temp_c"] = t
    df["RH"] = (100 * np.exp(17.625 * td / (243.04 + td)) / np.exp(17.625 * t / (243.04 + t))).clip(0, 100)
    df["wind_speed"] = np.hypot(df["u_component_of_wind_10m"], df["v_component_of_wind_10m"])
    wd = np.arctan2(df["u_component_of_wind_10m"], df["v_component_of_wind_10m"])
    df["wd_sin"], df["wd_cos"] = np.sin(wd), np.cos(wd)
    doy = df["date"].dt.dayofyear
    df["doy_sin"], df["doy_cos"] = np.sin(2 * np.pi * doy / 365), np.cos(2 * np.pi * doy / 365)
    df["month"] = df["date"].dt.month
    return df

M = add_features(M)
M["suspect"] = (M["station_name"] == "Peshawar") & M["date"].between("2023-09-30", "2023-10-02")

sat_cols = ["AOD_055", "Aerosol_Index", "NO2", "CO", "NDVI"]
F1 = sat_cols + ["boundary_layer_height", "temp_c", "RH", "surface_pressure", "wind_speed", "wd_sin",
                 "wd_cos", "total_precipitation", "doy_sin", "doy_cos"]
F = [f for f in F1 if f != "NDVI"]          # final feature set (no NDVI)

d_all = M[M["pm25"].notna() & M["AOD_055"].notna()].reset_index(drop=True)
d = d_all[~d_all["suspect"]].reset_index(drop=True)

# ---- Models and validation helpers ----
default = dict(n_estimators=400, learning_rate=0.05, max_depth=5, subsample=0.8, colsample_bytree=0.8, reg_lambda=5)
def get_model(n):
    if n == "MLR": return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LinearRegression())
    if n == "RandomForest": return make_pipeline(SimpleImputer(strategy="median"),
        RandomForestRegressor(n_estimators=300, min_samples_leaf=5, n_jobs=-1, random_state=42))
    return XGBRegressor(**default, random_state=42, n_jobs=-1)
rmse = lambda a, b: mean_squared_error(a, b) ** 0.5
main = ["Islamabad", "Lahore", "Karachi", "Peshawar"]

def make_splits(df):
    idx = np.arange(len(df)); c = df["city"].values; yr = df["year"].values
    loco = [(k, idx[c != k], idx[c == k]) for k in main]
    fwd = [(f"test {ty}", idx[yr < ty], idx[(yr == ty) & np.isin(c, main)]) for ty in (2022, 2023, 2024)]
    naive = [(f"fold{i+1}", a, b) for i, (a, b) in enumerate(KFold(10, shuffle=True, random_state=42).split(idx))]
    return loco, fwd, naive

def evaluate(df, cols, mname, splits):
    yl = np.log1p(df["pm25"].clip(lower=0)); ys, ps, folds = [], [], []
    for fname, tr, te in splits:
        if len(te) == 0 or len(tr) == 0: continue
        if mname == "Monthly mean":
            mm = df.iloc[tr].groupby("month")["pm25"].mean()
            p = df.iloc[te]["month"].map(mm).fillna(df.iloc[tr]["pm25"].mean()).values
        else:
            mdl = get_model(mname); mdl.fit(df.iloc[tr][cols], yl.iloc[tr])
            p = np.expm1(mdl.predict(df.iloc[te][cols]))
        p = np.clip(p, 0, None); yt = df.iloc[te]["pm25"].values
        ys.append(yt); ps.append(p); folds.append((fname, round(rmse(yt, p), 1), round(r2_score(yt, p), 2)))
    ys, ps = np.concatenate(ys), np.concatenate(ps)
    return (dict(RMSE=round(rmse(ys, ps), 1), MAE=round(mean_absolute_error(ys, ps), 1), R2=round(r2_score(ys, ps), 2),
                 R2_fold_mean=round(np.mean([f[2] for f in folds]), 2)), folds)

loco, fwd, naive = make_splits(d)

def ext(y, p):
    return dict(n=len(y), RMSE=round(rmse(y, p), 1), MAE=round(mean_absolute_error(y, p), 1),
                bias=round(float(np.mean(p - y)), 1), R2=round(r2_score(y, p), 2),
                Spearman=round(float(pd.Series(y).corr(pd.Series(p), method="spearman")), 2))

# ---- Quetta external data (PurpleAir) ----
qs = pd.concat([pd.read_csv(f"{P}/v2_quetta_sat_{y}.csv") for y in range(2019, 2025)])[["date", "AOD_055", "NO2", "CO", "Aerosol_Index"]].copy()
qw = pd.concat([pd.read_csv(f"{P}/v2_quetta_wx_{y}.csv") for y in range(2019, 2025)])[
     ["date", "temperature_2m", "dewpoint_temperature_2m", "u_component_of_wind_10m", "v_component_of_wind_10m",
      "surface_pressure", "total_precipitation", "boundary_layer_height"]].copy()
for t_ in (qs, qw):
    t_["date"] = pd.to_datetime(t_["date"]).dt.strftime("%Y-%m-%d")
    num = t_.select_dtypes("number").columns; t_[num] = t_[num].replace(-9999, np.nan)
pa = pd.read_csv(f"{P}/MASTER_DATA/PurpleAir_Quetta_Supplementary.csv")
pa["date"] = pd.to_datetime(pa["date_utc"]).dt.strftime("%Y-%m-%d")
pa = pa.groupby("date").agg(pa_raw=("pm2.5_atm", "mean"), pa_rh=("humidity", "mean")).reset_index()
pa["pa_corr"] = (0.524 * pa["pa_raw"] - 0.0862 * pa["pa_rh"] + 5.75).clip(lower=0)
Q = pa.merge(qs, on="date", how="left").merge(qw, on="date", how="left")
Q["date"] = pd.to_datetime(Q["date"]); Q = add_features(Q)
Q = Q[Q["temperature_2m"].notna()].reset_index(drop=True)
print(f"Setup ready: {len(d)} training rows, {len(Q)} Quetta days, {len(F)} features.")
