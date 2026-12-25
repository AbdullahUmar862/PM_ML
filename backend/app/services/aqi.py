"""
US EPA 24-hour PM2.5 to AQI conversion (May 2024 revision).
Distinguishes raw PM2.5 concentration (µg/m³), numerical AQI, category,
averaging period, and official standard.
"""

from __future__ import annotations

import math

AQI_STANDARD = "US EPA 24-hour PM2.5 AQI (May 2024 revision)"
AVERAGING_PERIOD = "24-hour"
WHO_24H_GUIDELINE_UGM3 = 15.0

BREAKPOINTS = [
    {"id": "good",      "label": "Good",                             "c_lo": 0.0,   "c_hi": 9.0,   "i_lo": 0,   "i_hi": 50},
    {"id": "moderate",  "label": "Moderate",                         "c_lo": 9.1,   "c_hi": 35.4,  "i_lo": 51,  "i_hi": 100},
    {"id": "sensitive", "label": "Unhealthy for sensitive groups",   "c_lo": 35.5,  "c_hi": 55.4,  "i_lo": 101, "i_hi": 150},
    {"id": "unhealthy", "label": "Unhealthy",                        "c_lo": 55.5,  "c_hi": 125.4, "i_lo": 151, "i_hi": 200},
    {"id": "very",      "label": "Very unhealthy",                   "c_lo": 125.5, "c_hi": 225.4, "i_lo": 201, "i_hi": 300},
    {"id": "hazardous", "label": "Hazardous",                        "c_lo": 225.5, "c_hi": 325.4, "i_lo": 301, "i_hi": 500},
]


def _truncate_1dec(val: float) -> float:
    return math.floor(max(0.0, float(val)) * 10.0 + 1e-6) / 10.0


def pm25_to_aqi(pm25_ugm3: float) -> dict:
    v = _truncate_1dec(pm25_ugm3)
    bp = next((b for b in BREAKPOINTS if v <= b["c_hi"]), BREAKPOINTS[-1])
    raw_aqi = ((bp["i_hi"] - bp["i_lo"]) / (bp["c_hi"] - bp["c_lo"])) * (v - bp["c_lo"]) + bp["i_lo"]
    aqi_val = min(500, int(round(raw_aqi)))
    return {
        "pm25_ugm3": round(float(pm25_ugm3), 2),
        "aqi": aqi_val,
        "category_id": bp["id"],
        "category_label": bp["label"],
        "averaging_period": AVERAGING_PERIOD,
        "standard": AQI_STANDARD,
        "who_24h_ratio": round(float(pm25_ugm3) / WHO_24H_GUIDELINE_UGM3, 2),
    }
