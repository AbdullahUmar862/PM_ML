# Data Processing Methodology

## 1. Guiding Principles
- **Zero recollection:** Reuses already-collected datasets from Google Drive (`Pakistan_PM25_Project`).
- **Source preservation:** Raw files remain untouched; pipeline operates inside `data/processed/`.
- **No target fabrication:** Missing ground-level PM2.5 observations are never replaced with zero or imputed.
- **No fake spatial detail:** Native dataset resolutions are documented explicitly.

## 2. Pipeline Steps (`machine_learning/preprocessing/build_datasets.py`)

1. **Load v2 2019–2024 station satellite & ERA5 stacks:**
   - `v2_station_sat_2019..2024.csv` → 24,112 rows (11 `location_id`s × 2,192 days, including leap years 2020 and 2024).
   - `v2_station_wx_2019..2024.csv` → 24,112 rows (complete ERA5/ERA5-Land weather across 2019–2024, resolving the earlier 2022 weather gap).
   - Replace `-9999` sentinel values with `NaN` across all numeric satellite columns.
2. **Merge static terrain & population covariates:**
   - `Elevation` (SRTM) and `Land_Cover` (MODIS IGBP) recovered from `Master_Clean_v1.csv` per `location_id`.
   - `worldpop_cell_population` merged by `(location_id, year)` from `WorldPop_station_features_2019_2024.csv`.
3. **Reconcile ground PM2.5 & calendar dates:**
   - Verified `0.000000 µg/m³` max absolute difference between `Master_Clean_v2.csv` and `openaq_pm25_daily.csv`.
   - Kept both `date` (UTC, aligned with satellite/ERA5 composites) and `date_local_pkt` (UTC+5 from OpenAQ).
4. **Feature engineering:**
   - `temp_c`, `dewpoint_c` (K → °C)
   - `RH` (Magnus-Tetens formula, clipped `[0, 100]`)
   - `wind_speed`, `wind_direction_deg`, `wd_sin`, `wd_cos`
   - `year`, `month`, `day`, `day_of_year`, `season` (`winter`, `spring`, `monsoon`, `post_monsoon`), `doy_sin`, `doy_cos`
   - Physical interaction terms: `ventilation_index = BLH × wind_speed`, `aod_rh_interaction = AOD_055 × (1 + RH/100)`
   - Predictor-only chronological lags per station: `AOD_055_lag1`, `BLH_lag1`, `wind_speed_lag1`, `RH_lag1` (no target PM2.5 lags to prevent target leakage!)
5. **Quality flagging:**
   - Flag 3 known anomalous Peshawar readings (`2023-09-30` to `2023-10-02`) as `is_suspect_pm25 = True` (retained in Dataset B for auditability, excluded from training).
6. **Separate outputs:**
   - **Dataset A:** `Pakistan_PM25_Station_Day_Features.{csv,parquet}` (24,112 rows × 49 cols)
   - **Dataset B:** `Pakistan_PM25_Training_Dataset.{csv,parquet}` (8,310 rows × 49 cols; 8,307 clean; 4,781 with non-null `AOD_055`)
   - **Supplementary:** `PurpleAir_Quetta_Validation.csv` (987 rows, EPA Barkjohn 2021 humidity correction: `PM2.5_corr = 0.524 × pm2.5_atm − 0.0862 × RH + 5.75`, clipped ≥ 0)

## 3. Native Spatial Resolutions (Disclosure)
| Source | Native Resolution |
|---|---|
| MODIS MAIAC AOD (MCD19A2) | ~1 km daily |
| Sentinel-5P TROPOMI (NO₂, CO, UV AI) | ~5.5 × 3.5 km daily |
| ERA5-Land / ERA5 Meteorology | ~9 km to ~28 km daily |
| SRTM Elevation | 30 m (aggregated to station point) |
| WorldPop | ~100 m to 1 km annual |
| OpenAQ Ground PM2.5 | Point stations (11 IDs, 4 main cities + Sialkot area) |
