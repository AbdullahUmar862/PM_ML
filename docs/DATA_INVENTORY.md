# Data Inventory — Satellite-Based PM2.5 Estimation for Pakistan

All original datasets remain preserved untouched in Google Drive (`abdullahumar202122@gmail.com`). Working copies were downloaded into `data/` inside this workspace without recollecting any existing data.

## 1. Ground Monitoring Datasets

| Filename | Format | Size | Rows | Cols | Date Range | Stations (Names / IDs) | Missing Values | Duplicates | Units | Source | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `openaq_pm25_daily.csv` | CSV | 954.6 KB | 9,162 | 9 | 2019-05-23 to 2024-12-31 (`date_local`) | 9 / 11 | `pm25`: 852 | 0 | µg/m³ | OpenAQ v3 (US Embassy/Consulates + monitors) | Downloaded & audited |
| `openaq_pm25_stations.csv` | CSV | 40.3 KB | 585 | 7 | Static | 490 / 585 | `locality`: 583 | 0 | µg/m³ | OpenAQ v3 | Downloaded & audited |

## 2. Clean Satellite & Meteorological Datasets (v2 — 2019–2024 Complete)

| Filename | Format | Size | Rows | Cols | Date Range | Stations (Names / IDs) | `-9999` Sentinels | Duplicates | Source | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| `v2_station_sat_2019.csv` | CSV | 666.4 KB | 4,015 | 9 | 2019-01-01 to 2019-12-31 | 9 / 11 | AOD: 1947, AI: 11, CO: 1878, NO2: 1099 | 0 | MODIS MAIAC MCD19A2 (1 km) & Sentinel-5P TROPOMI (~5.5×3.5 km) via GEE | Downloaded |
| `v2_station_sat_2020.csv` | CSV | 676.8 KB | 4,026 | 9 | 2020-01-01 to 2020-12-31 | 9 / 11 | AOD: 1938, AI: 3, CO: 1442, NO2: 837 | 0 | Same as above | Downloaded |
| `v2_station_sat_2021.csv` | CSV | 673.5 KB | 4,015 | 9 | 2021-01-01 to 2021-12-31 | 9 / 11 | AOD: 1948, AI: 3, CO: 1587, NO2: 768 | 0 | Same as above | Downloaded |
| `v2_station_sat_2022.csv` | CSV | 672.9 KB | 4,015 | 9 | 2022-01-01 to 2022-12-31 | 9 / 11 | AOD: 1494, CO: 1669, NO2: 897 | 0 | Same as above (fills 2022 gap!) | Downloaded |
| `v2_station_sat_2023.csv` | CSV | 668.8 KB | 4,015 | 9 | 2023-01-01 to 2023-12-31 | 9 / 11 | AOD: 1693, CO: 1743, NO2: 974 | 0 | Same as above | Downloaded |
| `v2_station_sat_2024.csv` | CSV | 671.0 KB | 4,026 | 9 | 2024-01-01 to 2024-12-31 | 9 / 11 | AOD: 1631, AI: 23, CO: 1655, NO2: 970 | 0 | Same as above | Downloaded |
| `v2_station_wx_2019..2024.csv` (6 files) | CSV | ~4.2 MB each | 24,112 total | 11 | 2019-01-01 to 2024-12-31 | 11 IDs | 0 | 0 | ERA5 / ERA5-Land via GEE | Downloaded |
| `v2_quetta_sat_2019..2024.csv` (6 files) | CSV | ~62 KB each | 2,192 total | 9 | 2019-01-01 to 2024-12-31 | 1 (PurpleAir_Quetta) | Present (cleaned in pipeline) | 0 | MODIS + Sentinel-5P via GEE | Downloaded |
| `v2_quetta_wx_2019..2024.csv` (6 files) | CSV | ~394 KB each | 2,192 total | 11 | 2019-01-01 to 2024-12-31 | 1 (40849) | 0 | 0 | ERA5 / ERA5-Land via GEE | Downloaded |

## 3. Existing Merged Master Datasets & Static Features

| Filename | Format | Size | Rows | Cols | Date Range | Stations | Notes | Status |
|---|---|---|---|---|---|---|---|---|
| `Master_Clean_v2.csv` | CSV | 2.2 MB | 9,162 | 19 | 2019-05-22 to 2024-12-30 (UTC) | 9 / 11 | Clean weather (0 missing), `-9999` cleaned, 2022 sat filled; missing `pm25` (852), `NDVI` (1653 in 2022), `AOD_055` (3832), `NO2` (2192), `CO` (3770), `AI` (17). Drops static cols. | Recommended baseline source |
| `Master_Clean_v1.csv` | CSV | 2.8 MB | 9,162 | 31 | 2019-05-22 to 2024-12-30 | 9 / 11 | Has `Elevation`, `Land_Cover`, `worldpop_cell_population`, `unit`, `sensor_id`, but older AOD/missing 2022 sat & weather gaps | Source of static `Elevation` & `Land_Cover` |
| `Pakistan_PM25_Master_Training_Dataset.csv` / `.parquet` | CSV / Parquet | 2.9 MB / 602.6 KB | 9,162 | 37 | 2019-05-22 to 2024-12-30 | 9 / 11 | Older merge with `-9999` sentinels and separate `_2022` weather columns | Superseded (preserved) |
| `WorldPop_station_features_2019_2024.csv` | CSV | 229.0 KB | 3,510 | 6 | 2019–2024 (annual) | 490 / 585 | `worldpop_cell_population` (90 missing) | Downloaded & merged |
| `Pakistan_MODIS_AOD_2019..2024.csv` (6 files) | CSV | ~328 KB each | 7,008 / yr | 5 | 2019–2024 (monthly) | 490 / 584 | Monthly MODIS AOD means across 584 stations | Downloaded (great for spatial context!) |

## 4. Supplementary & External Validation Data

| Filename | Format | Size | Rows | Cols | Date Range | Notes | Status |
|---|---|---|---|---|---|---|---|
| `PurpleAir_Quetta_Supplementary.csv` | CSV | 70.2 KB | 987 | 8 | 2019-11-07 to 2024-12-31 | BUITEMS Quetta sensor index `40849` (30.2717°N, 66.9390°E); raw `pm2.5_atm` & `humidity` | Downloaded; kept strictly out of training |
| `quetta_external_test_v1.csv` | CSV | 61.9 KB | 987 | 7 | 2019-11-07 to 2024-12-31 | Existing Quetta comparison with EPA Barkjohn humidity correction | Downloaded |

## 5. Large Raw Files Still in Google Drive (Preserved, Not Duplicated Locally)

| Filename | Format | Size | Location in Drive | Purpose / Notes |
|---|---|---|---|---|
| `Pakistan_Roads.gpkg` | GeoPackage | 450.4 MB | `Pakistan_PM25_Project/OSM/` | OpenStreetMap road network for Pakistan (road density / distance features — not yet extracted locally due to size) |
| `pakistan-latest.osm.pbf` | OSM PBF | 151.3 MB | `Pakistan_PM25_Project/OSM/` | Raw OSM extract (duplicate source of Roads.gpkg) |
| `satellite_weather_2019..2024.csv` (5 files) | CSV | ~70 MB each | `Pakistan_PM25_Project/` | Earlier 585-station daily exports (missing 2022; superseded for training stations by `v2_station_sat/wx`) |
| `Pakistan_ERA5_Weather_2022.csv` | CSV | 53.7 MB | `Pakistan_PM25_Project/` | Earlier 2022 ERA5 export |
| `satellite_weather_2021` | Google Sheet | 11.7 MB | `Pakistan_PM25_Project/` | Duplicate spreadsheet export of `satellite_weather_2021.csv` |
| `kaggle_data/` (Training + Testing) | CSV / XLSX | ~28 MB | `Pakistan_PM25_Project_Backup/kaggle_data/` | Historical city spreadsheets (Islamabad, Karachi, Lahore, Peshawar, Quetta) — kept as backup |
| `PurpleAir_Quetta_2019_2024.csv` | CSV | 70.2 KB | `Pakistan_PM25_Project/PurpleAir/` | Identical byte size (`71,853` bytes) to `PurpleAir_Quetta_Supplementary.csv` |

> **Data Integrity Note:** Per project rules, no original Google Drive files were deleted or overwritten. `satellite_weather_2021` (Sheet) and `PurpleAir_Quetta_2019_2024.csv` are documented as likely duplicates rather than deleted.
