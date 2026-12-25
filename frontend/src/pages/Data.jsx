import { useState } from 'react';
import { ChevronRight, Download, Search } from 'lucide-react';
import { CategoryTag, DataTable } from '../components/Common.jsx';
import { useSettings } from '../settings.jsx';
import { aqi, category } from '../data/aqi.js';
import { DISTRICTS } from '../data/api.js';
import { fill, STRINGS } from '../i18n/strings.js';

export default function Data({ data, day, setDay, setSelected }) {
  const s = useSettings();
  const { t, tableView } = s;
  const x = t.data;
  const [query, setQuery] = useState('');
  const [sort, setSort] = useState('pm');
  const date = data.dates[day];
  const q = query.trim().toLowerCase();

  const rows = DISTRICTS.map((d) => {
    const pt = data.series[d.id]?.[day];
    return { ...d, pm: pt?.pm25 ?? null, source_type: pt?.source_type ?? 'no_monitor' };
  })
    .filter((d) => d.en.toLowerCase().includes(q) || d.ur.includes(q))
    .sort((a, b) => sort === 'pm' ? (b.pm ?? -1) - (a.pm ?? -1)
      : sort === 'province' ? t.province[a.province].localeCompare(t.province[b.province], s.lang)
      : s.name(a).localeCompare(s.name(b), s.lang));

  const download = () => {
    const lines = [['date', 'district', 'province', 'pm25_ugm3', 'aqi', 'category', 'source_type'],
      ...rows.map((d) => [date, d.en, STRINGS.en.province[d.province], d.pm ?? '', d.pm !== null ? aqi(d.pm) : '', d.pm !== null ? STRINGS.en.cat[category(d.pm).id] : 'No monitor', d.source_type])];
    const url = URL.createObjectURL(new Blob([lines.map((l) => l.join(',')).join('\n')], { type: 'text/csv' }));
    const a = Object.assign(document.createElement('a'), { href: url, download: `pm25_${date}.csv` });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  return (
    <section className="block" aria-label={x.title}>
      <label className="search"><Search aria-hidden="true" /><span className="sr-only">{x.search}</span>
        <input type="search" placeholder={x.search} value={query} onChange={(e) => setQuery(e.target.value)} />
      </label>
      <div className="filters">
        <label className="select-inline"><span>{x.date}</span>
          <select value={day} onChange={(e) => setDay(+e.target.value)}>
            {data.dates.map((d, i) => <option key={d} value={i}>{s.date(d)}</option>)}
          </select>
        </label>
        <label className="select-inline"><span>{x.sortBy}</span>
          <select value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="pm">{x.pm}</option><option value="district">{x.district}</option><option value="province">{x.province}</option>
          </select>
        </label>
        <button type="button" className="chip" onClick={download} disabled={!rows.length}><Download aria-hidden="true" /> {x.download}</button>
      </div>
      <p role="status" className="note">{rows.length ? fill(x.results, { n: rows.length }) : x.none}</p>
      {rows.length > 0 && (tableView
        ? <DataTable caption={fill(x.caption, { date: s.date(date) })}
            columns={[x.district, x.province, x.pm, x.aqi, x.category, 'Source']}
            rows={rows.map((d) => [d.id, s.name(d), t.province[d.province], d.pm ?? '—', d.pm !== null ? aqi(d.pm) : '—', d.pm !== null ? <CategoryTag pm={d.pm} /> : '—', t.source[d.source_type] || d.source_type])} />
        : <ul className="list wide">
            {rows.map((d) => (
              <li key={d.id}>
                <button type="button" onClick={() => { setSelected(d.id); location.hash = '#/home'; }}>
                  <span className="list-name"><strong>{s.name(d)}</strong><span className="sub">{t.province[d.province]} · {t.source[d.source_type] || d.source_type}</span></span>
                  {d.pm !== null ? <CategoryTag pm={d.pm} /> : <span className="badge badge-warn">{t.source.no_monitor}</span>}
                  <span className="list-val">{d.pm !== null ? <><span className="sr-only">AQI </span>{aqi(d.pm)}</> : '—'}</span>
                  <ChevronRight aria-hidden="true" className="chev" />
                </button>
              </li>
            ))}
          </ul>)}
    </section>
  );
}
