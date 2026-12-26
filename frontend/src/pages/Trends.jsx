import { useEffect, useMemo, useState } from 'react';
import ChartBox from '../components/Chart.jsx';
import { CategoryTag, DataTable, Legend } from '../components/Common.jsx';
import { useSettings } from '../settings.jsx';
import { category, WHO_24H } from '../data/aqi.js';
import { DISTRICTS, getPm25History } from '../data/api.js';
import { fill } from '../i18n/strings.js';

export default function Trends({ data, selected, setSelected }) {
  const s = useSettings();
  const { t, tableView, theme, palette } = s;
  const [gran, setGran] = useState('30d');
  const [dbRows, setDbRows] = useState([]);
  const [dbCity, setDbCity] = useState('Lahore');
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState('');

  const cityObj = DISTRICTS.find((d) => d.id === selected) || DISTRICTS[0];
  useEffect(() => {
    if (cityObj.cityKey && cityObj.cityKey !== 'Quetta') setDbCity(cityObj.cityKey);
  }, [selected]);

  useEffect(() => {
    if (gran === '30d') return;
    setHistoryLoading(true);
    setHistoryError('');
    getPm25History({ city: dbCity, granularity: gran, includeEstimates: false, startDate: '2022-01-01', endDate: '2026-12-31' })
      .then((r) => setDbRows((r.rows || []).filter((row) => row.avg_pm25 !== null && row.avg_pm25 !== undefined)))
      .catch((e) => {
        setDbRows([]);
        setHistoryError(String(e.message || e));
      })
      .finally(() => setHistoryLoading(false));
  }, [gran, dbCity]);

  const series30 = (data.series[selected] || []).filter((p) => p.pm25 !== null && p.pm25 !== undefined);
  const active = gran === '30d'
    ? series30.map((p) => ({ label: s.date(p.date).replace(/,?\s*\d{4}$/, ''), rawDate: p.date, val: p.pm25 }))
    : dbRows.map((r) => ({ label: r.period, rawDate: r.period, val: r.avg_pm25 }));

  const values = active.map((a) => a.val);
  const max = values.length ? Math.max(...values) : 0;
  const min = values.length ? Math.min(...values) : 0;
  const avg = values.length ? (values.reduce((a, b) => a + b, 0) / values.length).toFixed(1) : '—';
  const over = values.filter((v) => v > WHO_24H).length;
  const maxDate = values.length ? active[values.indexOf(max)].label : '—';
  const minDate = values.length ? active[values.indexOf(min)].label : '—';
  const summary = values.length ? fill(t.trends.summary, { avg, max, maxDate, min, minDate, n: over, total: values.length }) : 'No data available';
  const stats = [[t.trends.avg, avg, t.home.unit], [t.trends.high, max || '—', maxDate], [t.trends.low, min || '—', minDate], [t.trends.over, over, fill(t.trends.ofDays, { total: values.length })]];

  const whoColor = { light: '#9a3412', dark: '#ffb088', contrast: '#00ffff' }[theme];
  const chartData = useMemo(() => ({
    labels: active.map((a) => a.label),
    datasets: [
      { type: 'line', label: t.trends.whoLine, data: values.map(() => WHO_24H), borderColor: whoColor, backgroundColor: whoColor, borderDash: [8, 6], borderWidth: 2, pointRadius: 0 },
      { label: `PM2.5 (${gran === '30d' ? s.name(cityObj) : dbCity})`, data: values, backgroundColor: values.map((v) => category(v)[palette]), borderColor: theme === 'light' ? '#14202b' : '#fff', borderWidth: 1, borderRadius: 4 },
    ],
  }), [active, theme, palette, t, gran, dbCity]);

  const title = gran === '30d'
    ? fill(t.trends.line, { city: s.name(cityObj) })
    : gran === 'annual'
      ? `ANNUAL PM2.5 — ${dbCity} (2022–24 measured; 2025–26 estimated)`
      : `MONTHLY PM2.5 — ${dbCity} (2022–24 archived)`;
  const table = <DataTable caption={title} columns={[t.data.date, t.data.pm, t.data.category]}
    rows={active.map((a) => [a.rawDate, a.rawDate, a.val, <CategoryTag pm={a.val} />])} />;

  return (
    <section aria-labelledby="line-h" className="block">
      <div className="block-head">
        <h2 id="line-h">{title}</h2>
        <div className="tabs" role="group" aria-label="Time granularity">
          {[['30d', 'Last 30 days'], ['monthly', 'Monthly (2022–24 archived)'], ['annual', 'Annual (2022–24 archived)']].map(([k, l]) => (
            <button key={k} type="button" aria-pressed={gran === k} onClick={() => setGran(k)}>{l}</button>
          ))}
        </div>
      </div>
      <div className="filters">
        {gran === '30d' ? (
          <label className="select-inline"><span className="sr-only">{t.home.location}</span>
            <select value={selected} onChange={(e) => setSelected(e.target.value)}>
              {DISTRICTS.map((d) => <option key={d.id} value={d.id}>{s.name(d)}</option>)}
            </select>
          </label>
        ) : (
          <label className="select-inline"><span>Monitored city</span>
            <select value={dbCity} onChange={(e) => setDbCity(e.target.value)}>
              {['Lahore', 'Islamabad', 'Karachi', 'Peshawar', 'Sialkot_area'].map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
        )}
      </div>
      {historyLoading && gran !== '30d' && <p role="status">{t.loading}</p>}
      {historyError && <div role="alert" className="warn-box">{historyError}</div>}
      {!historyLoading && gran !== '30d' && !active.length && (
        <div role="status" className="warn-box">No monthly or annual data is available for this city.</div>
      )}
      <p className="sr-only" data-speak="">{summary}</p>
      <dl className="stats">
        {stats.map(([k, v, sub]) => <div key={k}><dt>{k}</dt><dd><strong><bdi>{v}</bdi></strong><span>{sub}</span></dd></div>)}
      </dl>
      {tableView ? table : (
        <>
          <ChartBox type="bar" data={chartData} label={`${title}. ${summary}`} height="22rem" />
          <details><summary>{t.trends.showTable}</summary>{table}</details>
        </>
      )}
      <Legend />
    </section>
  );
}
