"""Pydantic v2 request/response schemas for the Pakistan PM2.5 FastAPI backend."""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    model_name: Optional[str] = Field(
        default=None,
        description="Optional model override: MLR, RandomForest, XGBoost, XGBoost_Tuned, LightGBM, FNN_MLP. Defaults to best validated model.",
    )
    station_id: Optional[int] = Field(default=None, description="Optional OpenAQ location_id for context metadata.")
    date: Optional[str] = Field(default=None, description="Optional YYYY-MM-DD date to derive doy_sin/doy_cos if omitted.")
    AOD_055: Optional[float] = Field(default=None, ge=-0.1, le=6.0, description="MODIS MAIAC 550nm AOD")
    Aerosol_Index: Optional[float] = Field(default=None, ge=-5.0, le=10.0, description="TROPOMI UV Aerosol Index")
    NO2: Optional[float] = Field(default=None, ge=-0.001, le=0.01, description="TROPOMI NO2 (mol/m²)")
    CO: Optional[float] = Field(default=None, ge=0.0, le=0.5, description="TROPOMI CO (mol/m²)")
    boundary_layer_height: float = Field(..., gt=0, le=6000, description="Planetary boundary layer height (m)")
    temp_c: float = Field(..., ge=-40, le=55, description="2m air temperature (°C)")
    RH: float = Field(..., ge=0, le=100, description="Relative humidity (%)")
    surface_pressure: float = Field(..., ge=50000, le=110000, description="Surface pressure (Pa)")
    wind_speed: float = Field(..., ge=0, le=50, description="10m wind speed (m/s)")
    wd_sin: float = Field(default=0.0, ge=-1.0, le=1.0)
    wd_cos: float = Field(default=1.0, ge=-1.0, le=1.0)
    total_precipitation: float = Field(default=0.0, ge=0.0, le=0.5, description="Daily total precipitation (m)")
    doy_sin: Optional[float] = Field(default=None, ge=-1.0, le=1.0)
    doy_cos: Optional[float] = Field(default=None, ge=-1.0, le=1.0)


class ShapItem(BaseModel):
    feature: str
    value: Optional[float]
    shap_value_log: float
    direction: str


class PredictResponse(BaseModel):
    model_name: str
    model_version: str
    predicted_pm25_ugm3: float
    lower_90_ugm3: float
    upper_90_ugm3: float
    aqi: int
    category_id: str
    category_label: str
    averaging_period: str
    standard: str
    who_24h_ratio: float
    used_all_days_fallback: bool
    out_of_domain: bool
    out_of_domain_features: list[str]
    doa_warning: Optional[str]
    shap_explanation: list[ShapItem]
    base_value_log: Optional[float]
    metadata: dict[str, Any]
