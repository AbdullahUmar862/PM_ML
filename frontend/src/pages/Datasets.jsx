import { useEffect, useState } from 'react';
import { DataTable } from '../components/Common.jsx';
import { useSettings } from '../settings.jsx';
import { getDatasets } from '../data/api.js';

export default function Datasets() {
  const { t } = useSettings();
  const d = t.datasets;
  const [info, setInfo] = useState(null);
  const [err, setErr] = useState('');

  useEffect(() => {
    getDatasets().then(setInfo).catch((e) => setErr(String(e.message || e)));
  }, []);

  if (err) return <div role="alert" className="warn-box">{err}</div>;
  if (!info) return <p role="status">{t.loading}</p>;

  const a = info.summary.dataset_a;
  const b = info.summary.dataset_b;
  const q = info.summary.purpleair_quetta;

  return (
    <div className="prose">
      <section className="block" aria-labelledby="ds-h">
        <h2 id="ds-h">{d.title}</h2>
        <p className="note">{d.intro}</p>
        <dl className="stats">
          <div><dt>{d.dsA}</dt><dd><strong>{a.rows.toLocaleString()}</strong><span>{a.cols} cols · {a.stations} stations</span></dd></div>
          <div><dt>{d.dsB}</dt><dd><strong>{b.rows.toLocaleString()}</strong><span>{b.clean_rows_with_aod.toLocaleString()} clean w/ AOD</span></dd></div>
          <div><dt>{d.supp}</dt><dd><strong>{q.rows.toLocaleString()}</strong><span>EPA Barkjohn corrected</span></dd></div>
          <div><dt>OpenAQ Catalog</dt><dd><strong>{info.summary.openaq_all_stations_catalog}</strong><span>Pakistan stations cataloged</span></dd></div>
        </dl>
        <p className="note"><strong>PM2.5 Target Stats (Dataset B, µg/m³):</strong> Min {b.pm25_stats.min} · P25 {b.pm25_stats.p25} · Median {b.pm25_stats.median} · Mean {b.pm25_stats.mean} · P75 {b.pm25_stats.p75} · P95 {b.pm25_stats.p95} · Max {b.pm25_stats.max}</p>
      </section>

      <section className="block" aria-labelledby="src-h">
        <h2 id="src-h">{d.sourcesH}</h2>
        <div className="warn-box"><strong>Resolution Disclosure:</strong> {d.resNote}</div>
        <DataTable caption={d.sourcesH} columns={['Source', 'Type', 'Native Resolution', 'Coverage']}
          rows={info.sources.map((s) => [s.name, s.name, s.type, s.resolution, s.years])} />
      </section>

      <section className="block" aria-labelledby="city-h">
        <h2 id="city-h">Observations by City &amp; Year (Dataset B)</h2>
        <DataTable caption="Valid measured PM2.5 days by city" columns={['City', 'Valid Days']}
          rows={Object.entries(b.rows_by_city).map(([c, v]) => [c, c, v.toLocaleString()])} />
        <DataTable caption="Valid measured PM2.5 days by year" columns={['Year', 'Valid Days']}
          rows={Object.entries(b.rows_by_year).map(([y, v]) => [y, y, v.toLocaleString()])} />
      </section>

      <section className="block" aria-labelledby="miss-h">
        <h2 id="miss-h">{d.missingH}</h2>
        <DataTable caption={d.missingH} columns={['Column', 'Missing Rows', 'Missing %']}
          rows={Object.entries(b.missing).sort((x, y) => y[1] - x[1]).map(([col, cnt]) => [
            col, col, cnt.toLocaleString(), `${((100 * cnt) / b.rows).toFixed(1)}%`,
          ])} />
      </section>
    </div>
  );
}
