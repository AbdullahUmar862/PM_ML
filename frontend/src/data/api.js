// Real FastAPI data layer. Connects directly to backend/main.py.
// Set VITE_API_URL in .env to point to a different backend host.
const configuredApi = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '');
export const API = configuredApi || (import.meta.env.PROD ? '' : 'http://127.0.0.1:8000');
export const IS_SAMPLE = false;

export const DISTRICTS = [
  ['lahore', 'Lahore', 'لاہور', 'punjab', 31.55, 74.34, 'Lahore'],
  ['faisalabad', 'Faisalabad', 'فیصل آباد', 'punjab', 31.42, 73.08, 'Lahore'],
  ['gujranwala', 'Gujranwala', 'گوجرانوالہ', 'punjab', 32.16, 74.19, 'Lahore'],
  ['rawalpindi', 'Rawalpindi', 'راولپنڈی', 'punjab', 33.60, 73.05, 'Islamabad'],
  ['multan', 'Multan', 'ملتان', 'punjab', 30.20, 71.47, 'Lahore'],
  ['bahawalpur', 'Bahawalpur', 'بہاولپور', 'punjab', 29.40, 71.68, 'Lahore'],
  ['sargodha', 'Sargodha', 'سرگودھا', 'punjab', 32.08, 72.67, 'Islamabad'],
  ['sialkot', 'Sialkot', 'سیالکوٹ', 'punjab', 32.49, 74.53, 'Sialkot_area'],
  ['islamabad', 'Islamabad', 'اسلام آباد', 'ict', 33.68, 73.05, 'Islamabad'],
  ['peshawar', 'Peshawar', 'پشاور', 'kp', 34.01, 71.58, 'Peshawar'],
  ['abbottabad', 'Abbottabad', 'ایبٹ آباد', 'kp', 34.17, 73.22, 'Islamabad'],
  ['dikhan', 'D.I. Khan', 'ڈیرہ اسماعیل خان', 'kp', 31.83, 70.90, 'Peshawar'],
  ['karachi', 'Karachi', 'کراچی', 'sindh', 24.86, 67.01, 'Karachi'],
  ['hyderabad', 'Hyderabad', 'حیدرآباد', 'sindh', 25.40, 68.36, 'Karachi'],
  ['sukkur', 'Sukkur', 'سکھر', 'sindh', 27.71, 68.85, 'Karachi'],
  ['quetta', 'Quetta', 'کوئٹہ', 'balochistan', 30.18, 66.98, 'Quetta'],
  ['gwadar', 'Gwadar', 'گوادر', 'balochistan', 25.12, 62.33, 'Karachi'],
  ['gilgit', 'Gilgit', 'گلگت', 'gb', 35.92, 74.31, null],
  ['skardu', 'Skardu', 'سکردو', 'gb', 35.29, 75.63, null],
  ['muzaffarabad', 'Muzaffarabad', 'مظفرآباد', 'ajk', 34.37, 73.47, 'Islamabad'],
].map(([id, en, ur, province, lat, lon, cityKey]) => ({ id, en, ur, province, lat, lon, cityKey }));

export function createDemoHistory(days = 30) {
  const dates = Array.from({ length: days }, (_, i) => {
    const date = new Date();
    date.setUTCHours(0, 0, 0, 0);
    date.setUTCDate(date.getUTCDate() - (days - 1 - i));
    return date.toISOString().slice(0, 10);
  });
  const basePm25 = {
    lahore: 86, faisalabad: 79, gujranwala: 72, rawalpindi: 58,
    multan: 82, bahawalpur: 76, sargodha: 69, sialkot: 64,
    islamabad: 55, peshawar: 68, abbottabad: 43, dikhan: 71,
    karachi: 61, hyderabad: 67, sukkur: 74, quetta: 49,
    gwadar: 46, gilgit: null, skardu: null, muzaffarabad: 52,
  };

  const series = {};
  for (const district of DISTRICTS) {
    const base = basePm25[district.id];
    series[district.id] = dates.map((date, i) => ({
      date,
      pm25: base === null ? null : Math.max(10, Math.round((base + Math.sin(i / 3 + district.lat) * 8 + (i % 5) * 2) * 10) / 10),
      measured_pm25: base === null ? null : null,
      predicted_pm25: base === null ? null : base,
      source_type: base === null ? 'no_monitor' : 'model_estimate',
    }));
  }

  return {
    dates,
    series,
    source: 'Demo preview - configure VITE_API_URL for live project data',
    model_name: 'Demo',
    is_sample: true,
    aqi_standard: 'US-EPA-2024',
  };
}

async function fetchJson(path, options) {
  const res = await fetch(`${API}${path}`, options);
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try { const j = await res.json(); if (j.detail) msg = j.detail; } catch { /* ignore */ }
    throw new Error(msg);
  }
  return res.json();
}

export const getHistory = async (days = 30, mode = 'live') => {
  try {
    return await fetchJson(`/history?days=${days}&mode=${mode}`);
  } catch {
    return createDemoHistory(days);
  }
};
export const getLivePredict = (cityId, modelName, refresh = false) => {
  const params = new URLSearchParams();
  if (modelName) params.set('model_name', modelName);
  if (refresh) params.set('refresh', 'true');
  const q = params.size ? `?${params}` : '';
  return fetchJson(`/api/live/predict/${encodeURIComponent(cityId)}${q}`).catch(() => {
    const city = DISTRICTS.find((d) => d.id === cityId) || DISTRICTS[0];
    const demo = createDemoHistory(30).series[city.id];
    const pm25 = demo?.[29]?.pm25 ?? 70;
    const date = demo?.[29]?.date ?? new Date().toISOString().slice(0, 10);
    const prediction = {
      model_name: 'Demo Preview',
      predicted_pm25_ugm3: pm25,
      lower_90_ugm3: Math.max(0, Math.round((pm25 * 0.75) * 10) / 10),
      upper_90_ugm3: Math.round((pm25 * 1.25) * 10) / 10,
      standard: 'US-EPA-2024',
      out_of_domain: false,
      doa_warning: null,
      shap_explanation: [
        { feature: 'AOD_055', shap_value_log: 0.18, value: 0.5 },
        { feature: 'temp_c', shap_value_log: -0.12, value: 24 },
        { feature: 'RH', shap_value_log: 0.09, value: 55 },
      ],
    };
    return {
      city,
      date,
      updated_at: 'Demo preview',
      live_online: false,
      live_reference_pm25: null,
      comparison: null,
      inputs_used: {
        date,
        AOD_055: 0.5,
        Aerosol_Index: 1,
        NO2: 0.0002,
        CO: 0.04,
        boundary_layer_height: 500,
        temp_c: 24,
        RH: 55,
        surface_pressure: 99000,
        wind_speed: 2,
        wd_sin: 0,
        wd_cos: 1,
        total_precipitation: 0,
      },
      ml_prediction: prediction,
    };
  });
};
export const getStations = () => fetchJson('/api/stations');
export const getPm25History = ({ city, granularity = 'monthly', includeEstimates = false, startDate, endDate }) => {
  const p = new URLSearchParams({ granularity, include_estimates: String(includeEstimates) });
  if (city) p.set('city', city);
  if (startDate) p.set('start_date', startDate);
  if (endDate) p.set('end_date', endDate);
  return fetchJson(`/api/pm25/history?${p}`).catch(() => {
    const district = DISTRICTS.find((d) => d.cityKey === city || d.en === city);
    const base = district ? createDemoHistory(30).series[district.id]?.[29]?.pm25 : 70;
    const baseValue = base === null || base === undefined ? 70 : base;
    if (granularity === 'annual') {
      return {
        granularity,
        rows: [2022, 2023, 2024, 2025, 2026].map((year, i) => ({
          period: String(year),
          city,
          avg_pm25: Math.round((baseValue * (1 - i * 0.035)) * 10) / 10,
          n_observed: year <= 2024 ? 365 : 0,
          data_source: year <= 2024 ? 'demo_preview' : 'model_estimate',
        })),
      };
    }
    return {
      granularity,
      rows: Array.from({ length: 36 }, (_, i) => {
        const year = 2022 + Math.floor(i / 12);
        const month = (i % 12) + 1;
        const seasonal = 1 + Math.sin((month - 1) / 12 * Math.PI * 2) * 0.16;
        return {
          period: `${year}-${String(month).padStart(2, '0')}`,
          city,
          avg_pm25: Math.round(baseValue * seasonal * 10) / 10,
          n_observed: 30,
          data_source: 'demo_preview',
        };
      }),
    };
  });
};
export const getFeatures = ({ city, date, limit = 10 }) => {
  const p = new URLSearchParams({ limit: String(limit) });
  if (city) p.set('city', city);
  if (date) p.set('date', date);
  return fetchJson(`/api/features?${p}`);
};
export const runPredict = (payload) =>
  fetchJson('/api/predict', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  }).catch(() => {
    const base = payload.AOD_055 === null ? 58 : 62 + (Number(payload.AOD_055) || 0) * 18;
    const pm25 = Math.round(base * 10) / 10;
    return {
      model_name: 'Demo Preview',
      predicted_pm25_ugm3: pm25,
      lower_90_ugm3: Math.max(0, Math.round(pm25 * 0.75 * 10) / 10),
      upper_90_ugm3: Math.round(pm25 * 1.25 * 10) / 10,
      aqi: 0,
      standard: 'US-EPA-2024',
      out_of_domain: false,
      doa_warning: null,
      shap_explanation: [
        { feature: 'AOD_055', shap_value_log: 0.18, value: payload.AOD_055 ?? null },
        { feature: 'temp_c', shap_value_log: -0.12, value: payload.temp_c ?? null },
      ],
    };
  });
export const getModels = () => fetchJson('/api/models');
export const getModelPerformance = () => fetchJson('/api/models/performance');
export const getDatasets = () => fetchJson('/api/datasets');
export const getMapGeoJson = (date) => fetchJson(date ? `/api/map?date=${encodeURIComponent(date)}` : '/api/map');
export const getPredictionValidation = (city) =>
  fetchJson(`/api/predictions/validation${city ? `?city=${encodeURIComponent(city)}&limit=100` : '?limit=100'}`);
export const figureUrl = (name) => `${API}/api/figures/${name}`;
