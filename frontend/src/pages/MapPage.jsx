import { useEffect, useMemo, useState } from 'react';
import { Pause, Play, Search } from 'lucide-react';
import MapView from '../components/MapView.jsx';
import { CategoryTag, DataTable, Legend } from '../components/Common.jsx';
import { useSettings } from '../settings.jsx';
import { aqi, category } from '../data/aqi.js';
import { DISTRICTS } from '../data/api.js';
import { fill } from '../i18n/strings.js';

export default function MapPage({ data, selected, setSelected, day, setDay }) {
  const s = useSettings();
  const { t, reduceMotion, tableView } = s;
  const h = t.home;
  const [playing, setPlaying] = useState(false);
  const [query, setQuery] = useState('');

  const points = useMemo(() =>
    DISTRICTS.map((d) => {
      const pt = data.series[d.id]?.[day];
      return { ...d, pm: pt?.pm25 ?? null, source_type: pt?.source_type ?? 'no_monitor' };
    }).filter((p) => p.pm !== null && p.pm !== undefined),
    [data, day]);

  const d = points.find((p) => p.id === selected) || points[0];
  const q = query.trim().toLowerCase();
  const visiblePoints = points.filter((p) =>
    s.name(p).toLowerCase().includes(q) ||
    p.en.toLowerCase().includes(q) ||
    p.ur.includes(q)
  );
  const date = data.dates[day], last = data.dates.length - 1;

  useEffect(() => { if (reduceMotion || tableView) setPlaying(false); }, [reduceMotion, tableView]);
  useEffect(() => {
    if (!playing) return;
    const id = setTimeout(() => (day >= last ? setPlaying(false) : setDay(day + 1)), 900);
    return () => clearTimeout(id);
  }, [playing, day]);

  const choose = (id) => {
    setSelected(id);
    const p = points.find((x) => x.id === id);
    if (p) s.announce(fill(h.selected, { city: s.name(p), aqi: aqi(p.pm), cat: t.cat[category(p.pm).id] }));
  };

  return (
    <>
      <div className="filters">
        <label className="search"><Search aria-hidden="true" /><span className="sr-only">Search city</span>
          <input type="search" placeholder="Search city" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
        <label className="select-inline"><span>Date</span>
          <select value={day} onChange={(e) => setDay(+e.target.value)}>
            {data.dates.map((dt, i) => <option key={dt} value={i}>{s.date(dt)}</option>)}
          </select>
        </label>
      </div>
      <div className="map-shell">
        {tableView ? (
          <DataTable caption={fill(t.data.caption, { date: s.date(date) })}
            columns={[t.data.district, t.data.pm, t.data.aqi, t.data.category, 'Source']}
            rows={visiblePoints.map((p) => [p.id, s.name(p), p.pm, aqi(p.pm), <CategoryTag pm={p.pm} />, t.source[p.source_type] || p.source_type])} />
        ) : (
          <>
            <button type="button" className="skip-inline" onClick={() => document.getElementById('after-map').focus()}>{t.skipMap}</button>
            <MapView points={visiblePoints} selected={d?.id} onSelect={choose} showSurface={false} />
          </>
        )}
        <div className="timebar">
          {!tableView && (
            <button type="button" className="play" disabled={reduceMotion} aria-label={playing ? h.pause : h.play} title={reduceMotion ? h.motionOff : undefined}
              onClick={() => { if (!playing && day === last) setDay(0); setPlaying(!playing); }}>
              {playing ? <Pause aria-hidden="true" /> : <Play aria-hidden="true" />}
            </button>
          )}
          <div className="day">
            <label htmlFor="day">{s.date(date)}</label>
            <input id="day" type="range" min="0" max={last} value={day} aria-valuetext={s.date(date)}
              onChange={(e) => { setPlaying(false); setDay(+e.target.value); }} />
          </div>
        </div>
      </div>
      {reduceMotion && !tableView && <p className="note">{h.motionOff}</p>}

      {d && (
        <div id="after-map" tabIndex={-1} className="map-under">
          <div className="selected" data-speak={fill(h.selected, { city: s.name(d), aqi: aqi(d.pm), cat: t.cat[category(d.pm).id] })}>
            <label className="select-inline"><span className="sr-only">{h.location}</span>
              <select value={d.id} onChange={(e) => choose(e.target.value)}>
                {points.map((p) => <option key={p.id} value={p.id}>{s.name(p)}</option>)}
              </select>
            </label>
            <span className="list-val">AQI {aqi(d.pm)}</span>
            <CategoryTag pm={d.pm} />
            <span className={`badge ${d.source_type === 'measured' ? 'badge-measured' : 'badge-estimate'}`}>{t.source[d.source_type] || d.source_type}</span>
          </div>
          <Legend />
          <p className="note">Showing only cities with ground-monitor or supplementary-sensor coverage. Live atmospheric values and trained ML estimates are clearly separated from measured observations.</p>
        </div>
      )}
    </>
  );
}
