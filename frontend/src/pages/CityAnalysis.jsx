import { useEffect, useMemo, useState } from 'react';
import ChartBox from '../components/Chart.jsx';
import { CategoryTag, DataTable } from '../components/Common.jsx';
import { useSettings } from '../settings.jsx';
import { DISTRICTS, getPm25History } from '../data/api.js';
import { aqi, category } from '../data/aqi.js';
import { fill } from '../i18n/strings.js';

export default function CityAnalysis({ data, selected, setSelected, day }) {
  const s = useSettings();
  const { t, tableView, theme, palette } = s;
  const [range, setRange] = useState('30d');
  const [rows, setRows] = useState([]);
  const cityObj = DISTRICTS.find((d) => d.id === selected) || DISTRICTS[0];

  useEffect(() => {
    if (range === '30d') return;
    if (!cityObj.cityKey) {
      setRows([]);
      return;
    }
    getPm25History({ city: cityObj.cityKey, granularity: range, includeEstimates: false, startDate: '2022-01-01', endDate: '2026-12-31' })
      .then((r) => setRows(r.rows || []))
      .catch(() => setRows([]));
  }, [range, cityObj.cityKey]);

  const current = DISTRICTS
    .map((d) => {
      const p = data.series[d.id]?.[day];
      return p?.pm25 != null ? { ...d, pm25: p.pm25, source_type: p.source_type } : null;
    })
    .filter(Boolean)
    .sort((a, b) => b.pm25 - a.pm25);

  const active = useMemo(() => {
    if (range === '30d') {
      return (data.series[selected] || [])
        .filter((p) => p.pm25 != null)
        .map((p) => ({ period: p.date, avg_pm25: p.pm25 }));
    }
    if (range !== 'annual') return rows;
    return rows;
  }, [range, rows, data, selected]);

  const chart = useMemo(() => ({
    labels: active.map((r) => r.period),
    datasets: [{
      label: `PM2.5 (${s.name(cityObj)})`,
      data: active.map((r) => r.avg_pm25),
      backgroundColor: active.map((r) => category(r.avg_pm25)[palette]),
      borderColor: theme === 'light' ? '#14202b' : '#fff',
      borderWidth: 1,
      borderRadius: 4,
    }],
  }), [active, cityObj, palette, theme, s]);

  const date = data.dates[day];
  const most = current[0];
  const least = current[current.length - 1];

  return (
    <section className="block" aria-label="City-wise Pollution Analysis">
      <div className="block-head">
        <h2>City-wise Pollution Analysis</h2>
        <span className="badge badge-estimate">Available data only</span>
      </div>
      <p className="note">Rankings use the value source for {s.date(date)}. Nearby-basin or out-of-domain values are not presented as measured observations.</p>
      {most && least && (
        <dl className="stats">
          <div><dt>Most polluted in this view</dt><dd><strong>{s.name(most)}</strong><span>{most.pm25} µg/m³ · AQI {aqi(most.pm25)}</span></dd></div>
          <div><dt>Least polluted in this view</dt><dd><strong>{s.name(least)}</strong><span>{least.pm25} µg/m³ · AQI {aqi(least.pm25)}</span></dd></div>
        </dl>
      )}
      <div className="filters">
        <label className="select-inline"><span>City</span>
          <select value={selected} onChange={(e) => setSelected(e.target.value)}>
            {DISTRICTS.map((d) => <option key={d.id} value={d.id}>{s.name(d)}</option>)}
          </select>
        </label>
        <div className="tabs" role="group" aria-label="Date range">
          {[['30d', 'Last 30 days'], ['monthly', 'Monthly'], ['annual', 'Annual']].map(([k, l]) => (
            <button key={k} type="button" aria-pressed={range === k} onClick={() => setRange(k)}>{l}</button>
          ))}
        </div>
      </div>
      {tableView ? (
        <DataTable caption={`PM2.5 for ${s.name(cityObj)}`}
          columns={['Period', 'PM2.5 (µg/m³)', 'AQI', 'Category', 'Source']}
          rows={active.map((r) => [
            r.period,
            r.avg_pm25,
            r.avg_pm25 != null ? aqi(r.avg_pm25) : '—',
            r.avg_pm25 != null ? <CategoryTag pm={r.avg_pm25} /> : '—',
            r.data_source === 'model_estimate' ? 'Model estimate (2022–24 trend)' : 'Measured archive',
          ])} />
      ) : (
        active.length > 0 && <ChartBox type="bar" data={chart} label={`PM2.5 trend for ${s.name(cityObj)}`} height="22rem" />
      )}
      <h3 style={{ marginTop: '1.25rem' }}>City comparison</h3>
      {tableView ? (
        <DataTable caption={`City comparison on ${s.date(date)}`}
          columns={['City', 'PM2.5', 'AQI', 'Category', 'Source']}
          rows={current.map((d) => [d.id, s.name(d), d.pm25, aqi(d.pm25), <CategoryTag pm={d.pm25} />, t.source[d.source_type] || d.source_type])} />
      ) : (
        <ul className="list wide">
          {current.map((d) => (
            <li key={d.id}>
              <button type="button" onClick={() => setSelected(d.id)}>
                <span className="list-name"><strong>{s.name(d)}</strong><span className="sub">{t.source[d.source_type] || d.source_type}</span></span>
                <CategoryTag pm={d.pm25} />
                <span className="list-val">AQI {aqi(d.pm25)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
