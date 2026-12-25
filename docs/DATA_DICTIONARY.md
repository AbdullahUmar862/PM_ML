# Data Dictionary

Applies to `Pakistan_PM25_Station_Day_Features` (Dataset A) and `Pakistan_PM25_Training_Dataset` (Dataset B).

| Column | Type | Unit | Description |
|---|---|---|---|
| `location_id` | int | ID | OpenAQ station location identifier |
| `station_name` | string | — | Official OpenAQ monitoring station name |
| `city` | string | — | Harmonized city/basin grouping (Islamabad, Lahore, Karachi, Peshawar, Sialkot_area) |
| `province` | string | — | Province or territory in Pakistan |
| `latitude` | float | degrees N | Station latitude (WGS84) |
| `longitude` | float | degrees E | Station longitude (WGS84) |
| `sensor_id` | int | ID | OpenAQ PM2.5 sensor identifier |
| `date` | date | YYYY-MM-DD | UTC calendar date (aligned with MODIS/TROPOMI/ERA5 daily exports) |
| `date_local_pkt` | date | YYYY-MM-DD | Local Pakistan Standard Time (UTC+5) calendar date from OpenAQ |
| `year` | int | year | Calendar year (2019–2024) |
| `month` | int | 1–12 | Calendar month |
| `day` | int | 1–31 | Day of month |
| `day_of_year` | int | 1–366 | Ordinal day of year |
| `season` | string | categorical | Pakistan season: winter (DJF), spring (MAM), monsoon (JJAS), post_monsoon (ON) |
| `pm25` | float | µg/m³ | Target: daily measured ground-level PM2.5 (never imputed) |
| `unit` | string | — | Measurement unit (µg/m³) |
| `is_suspect_pm25` | bool | flag | True for 3 flagged anomalous Peshawar days (2023-09-30 to 2023-10-02) |
| `has_valid_pm25` | bool | flag | True when measured PM2.5 is present and not flagged suspect |
| `has_aod` | bool | flag | True when MODIS MAIAC AOD_055 is present |
| `AOD_055` | float | unitless | MODIS MAIAC MCD19A2 550 nm Aerosol Optical Depth (native ~1 km) |
| `NO2` | float | mol/m² | Sentinel-5P TROPOMI tropospheric NO2 column density (~5.5×3.5 km) |
| `CO` | float | mol/m² | Sentinel-5P TROPOMI CO column density (~5.5×3.5 km) |
| `Aerosol_Index` | float | unitless | Sentinel-5P TROPOMI UV Absorbing Aerosol Index (~5.5×3.5 km) |
| `NDVI` | float | -1 to 1 | MODIS Normalized Difference Vegetation Index (missing in 2022) |
| `temperature_2m` | float | K | ERA5 / ERA5-Land 2 m air temperature |
| `temp_c` | float | °C | Derived 2 m air temperature (temperature_2m − 273.15) |
| `dewpoint_temperature_2m` | float | K | ERA5 / ERA5-Land 2 m dewpoint temperature |
| `dewpoint_c` | float | °C | Derived 2 m dewpoint temperature |
| `RH` | float | % | Derived relative humidity via Magnus-Tetens formula, clipped [0, 100] |
| `boundary_layer_height` | float | m | ERA5 planetary boundary layer height |
| `surface_pressure` | float | Pa | ERA5 surface atmospheric pressure |
| `u_component_of_wind_10m` | float | m/s | ERA5 eastward 10 m wind component |
| `v_component_of_wind_10m` | float | m/s | ERA5 northward 10 m wind component |
| `wind_speed` | float | m/s | Derived 10 m wind speed sqrt(u² + v²) |
| `wind_direction_deg` | float | deg | Derived wind direction [0, 360) |
| `wd_sin` | float | -1 to 1 | Sine of wind direction |
| `wd_cos` | float | -1 to 1 | Cosine of wind direction |
| `total_precipitation` | float | m | ERA5 daily total precipitation |
| `Elevation` | float | m | SRTM ground elevation (static per station, from Master_Clean_v1) |
| `Land_Cover` | float | class | MODIS MCD12Q1 IGBP land-cover class (static per station) |
| `worldpop_cell_population` | float | persons/cell | WorldPop annual grid-cell population (2019–2024) |
| `doy_sin` | float | -1 to 1 | Cyclical sine encoding of day_of_year |
| `doy_cos` | float | -1 to 1 | Cyclical cosine encoding of day_of_year |
| `ventilation_index` | float | m²/s | Derived dispersion proxy: BLH × wind_speed |
| `aod_rh_interaction` | float | unitless | Derived hygroscopicity proxy: AOD_055 × (1 + RH/100) |
| `AOD_055_lag1` | float | unitless | Previous day MODIS AOD_055 at same station (predictor-only lag) |
| `BLH_lag1` | float | m | Previous day boundary layer height at same station |
| `wind_speed_lag1` | float | m/s | Previous day wind speed at same station |
| `RH_lag1` | float | % | Previous day relative humidity at same station |
