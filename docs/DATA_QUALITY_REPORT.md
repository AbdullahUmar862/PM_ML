# Data Quality Report

Generated automatically by `machine_learning/preprocessing/build_datasets.py`.

## 1. Architecture Separation
- **Dataset A (`Pakistan_PM25_Station_Day_Features`)**: **24,112** rows × 49 columns (2019-01-01 to 2024-12-31), covering 11 OpenAQ station IDs across 4 major cities + Sialkot area. Includes days with and without measured PM2.5.
- **Dataset B (`Pakistan_PM25_Training_Dataset`)**: **8,310** rows with **valid measured ground-level PM2.5 only** (0 imputed targets). **8,307** rows after excluding 3 flagged suspect Peshawar days; **4,781** rows also have non-null `AOD_055`.
- **Supplementary (`PurpleAir_Quetta_Validation.csv`)**: **987** daily rows (2019-11-07 to 2024-12-31), humidity-corrected via EPA Barkjohn (2021). Strictly excluded from model training.

## 2. Integrity & Harmonization Checks
- Duplicate `(location_id, date)` keys in Dataset A: **0**
- Duplicate `(location_id, date)` keys in Dataset B: **0**
- Sentinel `-9999` values cleaned to `NaN`: **Yes (all v2 satellite files)**
- Max absolute PM2.5 discrepancy (`Master_Clean_v2` vs `openaq_pm25_daily`): **0.000000 µg/m³**
- UTC vs PKT date alignment: Reconciled explicitly by preserving both `date` (UTC, matching satellite/ERA5) and `date_local_pkt` (UTC+5 from OpenAQ).
- Target imputation: **None (strictly prohibited)**.
- 2022 weather gap: **Resolved** using `v2_station_wx_2022.csv` (0 missing meteorological values across 2019–2024).
- 2022 satellite gap: **Resolved** using `v2_station_sat_2022.csv` (`AOD_055`, `NO2`, `CO`, `Aerosol_Index` present; `NDVI` remains missing in 2022).

## 3. Target PM2.5 Distribution (Dataset B, µg/m³)
- Min: 0.0 | P25: 31.0 | Median: 51.2 | Mean: 75.93 | P75: 91.3 | P95: 230.0 | Max: 985.0 | Std: 73.61

### Rows by City (Dataset B)
| City | Valid Measured Days |
|---|---|
| Islamabad | 2,540 |
| Lahore | 2,112 |
| Karachi | 1,821 |
| Peshawar | 1,805 |
| Sialkot_area | 32 |

### Rows by Year (Dataset B)
| Year | Valid Measured Days |
|---|---|
| 2019 | 859 |
| 2020 | 1,406 |
| 2021 | 1,119 |
| 2022 | 1,336 |
| 2023 | 1,548 |
| 2024 | 2,042 |

## 4. Missing Values (Dataset B)
| Column | Missing Rows | Missing % | Reason |
|---|---|---|---|
| `AOD_055` | 3,526 | 42.4% | Cloud/QA masking (native missingness preserved) |
| `aod_rh_interaction` | 3,526 | 42.4% | Derived from missing input |
| `AOD_055_lag1` | 3,522 | 42.4% | Cloud/QA masking (native missingness preserved) |
| `CO` | 3,449 | 41.5% | Cloud/QA masking (native missingness preserved) |
| `NO2` | 2,041 | 24.6% | Cloud/QA masking (native missingness preserved) |
| `NDVI` | 1,336 | 16.1% | 2022 NDVI not in v2 export |
| `Aerosol_Index` | 16 | 0.2% | Cloud/QA masking (native missingness preserved) |

## 5. Known Scientific Limitations
- **Severe geographic sparsity:** Only 4 independent urban basins (plus 32 rows near Sialkot) out of 585 cataloged OpenAQ stations have usable daily training records.
- **Out-of-domain elevation/pressure:** Quetta surface pressure range is 80850–82745 Pa (~1,680 m altitude), far below the coastal/plains training stations (918–1016 hPa).
- **Mixed source spatial resolutions:** MODIS MAIAC AOD (~1 km), Sentinel-5P TROPOMI (~5.5×3.5 km), ERA5-Land (~9 km) / ERA5 (~28 km).
- **OSM road density:** `Pakistan_Roads.gpkg` (450.4 MB) exists in Google Drive but is not yet locally extracted into station-level features.
- **Suspect readings:** 3 Peshawar days (2023-09-30 to 2023-10-02) flagged via `is_suspect_pm25` and excluded from model training (preserved in Dataset B for auditability).
