import { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, RefreshCw, Sparkles } from 'lucide-react';
import ChartBox from '../components/Chart.jsx';
import { CategoryTag, DataTable, Legend } from '../components/Common.jsx';
import { useSettings } from '../settings.jsx';
import { aqi, category } from '../data/aqi.js';
import { DISTRICTS, getLivePredict, runPredict } from '../data/api.js';

const FIELD_META = [
  ['AOD_055', 'AOD (550 nm)', '0.01'],
  ['Aerosol_Index', 'UV Aerosol Index', '0.01'],
  ['NO2', 'NO₂ (mol/m²)', '0.00001'],
  ['CO', 'CO (mol/m²)', '0.001'],
  ['boundary_layer_height', 'Boundary layer height (m)', '1'],
  ['temp_c', 'Temperature (°C)', '0.1'],
  ['RH', 'Relative humidity (%)', '0.5'],
  ['surface_pressure', 'Surface pressure (Pa)', '50'],
  ['wind_speed', 'Wind speed (m/s)', '0.1'],
  ['total_precipitation', 'Precipitation (m)', '0.0005'],
  ['wd_sin', 'Wind dir (sin)', '0.05'],
  ['wd_cos', 'Wind dir (cos)', '0.05'],
];

export default function Predict() {
  const s = useSettings();
  const { t, tableView, theme } = s;
  const p = t.predict;
  const [cityId, setCityId] = useState('lahore');
  const [liveData, setLiveData] = useState(null);
  const [customForm, setCustomForm] = useState(null);
  const [customResult, setCustomResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState('');

  const fetchCity = (id, refresh = false) => {
    setLoading(true);
    setErr('');
    setCustomResult(null);
    getLivePredict(id, null, refresh)
      .then((res) => {
        setLiveData(res);
        const inp = res.inputs_used || {};
        const f = { date: res.date };
        for (const [k] of FIELD_META) {
          f[k] = inp[k] === null || inp[k] === undefined ? '' : String(Number(Number(inp[k]).toFixed(6)));
        }
        setCustomForm(f);
        const showPm = res.live_reference_pm25 ?? res.ml_prediction.predicted_pm25_ugm3;
        s.announce(`${s.name(res.city)}: PM2.5 ${showPm} µg/m³, AQI ${aqi(showPm)}`);
      })
      .catch((e) => setErr(String(e.message || e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchCity(cityId); }, [cityId]);

  const runCustom = async (e) => {
    e.preventDefault();
    if (!customForm) return;
    setLoading(true);
    setErr('');
    try {
      const payload = { date: customForm.date };
      for (const [k] of FIELD_META) {
        payload[k] = customForm[k] === '' ? null : Number(customForm[k]);
      }
      const res = await runPredict(payload);
      setCustomResult(res);
      s.announce(`${p.resultH}: ${res.predicted_pm25_ugm3} µg/m³, AQI ${res.aqi}`);
    } catch (e2) { setErr(String(e2.message || e2)); }
    finally { setLoading(false); }
  };

  const activeMl = customResult || liveData?.ml_prediction;
  const activeCity = DISTRICTS.find((d) => d.id === cityId) || DISTRICTS[0];
  const liveRef = !customResult ? liveData?.live_reference_pm25 : null;
  const headlinePm = liveRef ?? activeMl?.predicted_pm25_ugm3;

  const shapChart = useMemo(() => {
    if (!activeMl?.shap_explanation?.length) return null;
    const top = activeMl.shap_explanation.slice(0, 8);
    const pos = { light: '#b45309', dark: '#fb923c', contrast: '#ffff00' }[theme];
    const neg = { light: '#0a58c2', dark: '#60a5fa', contrast: '#00ffff' }[theme];
    return {
      labels: top.map((x) => x.feature),
      datasets: [{
        label: 'Impact on PM2.5',
        data: top.map((x) => x.shap_value_log),
        backgroundColor: top.map((x) => x.shap_value_log >= 0 ? pos : neg),
        borderColor: theme === 'light' ? '#14202b' : '#fff',
        borderWidth: 1,
        borderRadius: 4,
      }],
    };
  }, [activeMl, theme]);

  return (
    <section className="block" aria-labelledby="pred-h">
      <div className="block-head">
        <h2 id="pred-h">{p.title}</h2>
        <button type="button" className="btn btn-secondary" onClick={() => fetchCity(cityId, true)} disabled={loading}>
          <RefreshCw aria-hidden="true" /> Refresh live
        </button>
      </div>
      <p className="note">Live current-date PM2.5 for monitored Pakistani cities using real atmospheric conditions and the trained ML model. Locations are shown only when a ground monitor or supplementary sensor is available.</p>

      <div className="filters">
        <label className="select-inline"><span>{t.home.location}</span>
          <select value={cityId} onChange={(e) => setCityId(e.target.value)}>
            {DISTRICTS.map((d) => <option key={d.id} value={d.id}>{s.name(d)} ({t.province[d.province]})</option>)}
          </select>
        </label>
        {liveData && <span className="note">{liveData.updated_at}</span>}
      </div>

      {err && <div role="alert" className="warn-box">{err}</div>}
      {loading && !activeMl && <p role="status">{t.loading}</p>}

      {activeMl && headlinePm !== undefined && (
        <div className="pred-result" data-speak={`${s.name(activeCity)}: PM2.5 ${headlinePm} µg/m³, AQI ${aqi(headlinePm)}, ${t.cat[category(headlinePm).id]}`}>
          <div className="block-head">
            <h3>{s.name(activeCity)} — {customResult ? 'Custom estimate' : s.date(liveData.date)}</h3>
            <span className={`badge ${liveRef !== null ? 'badge-measured' : 'badge-estimate'}`}>
              {liveRef !== null ? t.source.live_atmosphere : t.source.live_ml_estimate}
            </span>
          </div>

          <dl className="pred-kpis">
            <div><dt>Current PM2.5</dt><dd><bdi dir="ltr">{headlinePm} µg/m³</bdi></dd></div>
            <div><dt>US AQI (24-hr)</dt><dd><bdi dir="ltr">{aqi(headlinePm)}</bdi></dd></div>
            <div><dt>{t.data.category}</dt><dd><CategoryTag pm={headlinePm} /></dd></div>
            <div><dt>Trained ML Prediction</dt><dd><bdi dir="ltr">{activeMl.predicted_pm25_ugm3} µg/m³</bdi></dd></div>
          </dl>

          {!customResult && liveData?.comparison && (
            <div className="warn-box">
              <strong>Model vs external reference (24-hour PM2.5)</strong>
              <dl className="pred-kpis">
                <div><dt>Reference PM2.5</dt><dd><bdi dir="ltr">{liveData.comparison.reference_pm25} µg/m³</bdi></dd></div>
                <div><dt>Absolute error</dt><dd><bdi dir="ltr">{liveData.comparison.absolute_error} µg/m³</bdi></dd></div>
                <div><dt>Percentage error</dt><dd><bdi dir="ltr">{liveData.comparison.percentage_error != null ? `${liveData.comparison.percentage_error}%` : 'Unavailable'}</bdi></dd></div>
              </dl>
              <p className="note">Reference: {liveData.comparison.reference_source}. This is a same-place, same-day comparison; it is not an independent holdout score.</p>
            </div>
          )}

          <p className="note">
            90% ML uncertainty interval: <bdi dir="ltr">{activeMl.lower_90_ugm3}–{activeMl.upper_90_ugm3} µg/m³</bdi> · {activeMl.standard} · {t.advice[s.persona][category(headlinePm).id]}
          </p>

          {activeMl.out_of_domain && (
            <div role="alert" className="warn-box">
              <strong><AlertTriangle aria-hidden="true" /> Altitude / Climate Note:</strong> {activeMl.doa_warning}
            </div>
          )}

          <h3 style={{ marginTop: '1.1rem' }}>Key Factors Affecting Today’s Reading</h3>
          {tableView ? (
            <DataTable caption={p.shapH} columns={['Factor', 'Value', 'Impact']}
              rows={activeMl.shap_explanation.slice(0, 8).map((x) => [x.feature, x.feature, x.value ?? '—', x.shap_value_log])} />
          ) : (
            shapChart && <ChartBox type="bar" data={shapChart} label="Key factors affecting today's PM2.5 estimate" height="19rem" horizontal />
          )}
        </div>
      )}

      {customForm && (
        <details style={{ marginTop: '1.25rem' }}>
          <summary>Advanced: Adjust weather &amp; satellite inputs manually</summary>
          <form onSubmit={runCustom}>
            <div className="form-grid">
              {FIELD_META.map(([key, label, step]) => (
                <div className="field" key={key}>
                  <label htmlFor={`f-${key}`}>{label}</label>
                  <input id={`f-${key}`} type="number" step={step} value={customForm[key]}
                    onChange={(e) => setCustomForm({ ...customForm, [key]: e.target.value })} />
                </div>
              ))}
            </div>
            <button type="submit" className="btn" disabled={loading}>
              <Sparkles aria-hidden="true" /> Run custom estimate
            </button>
          </form>
        </details>
      )}

      <Legend />
    </section>
  );
}
